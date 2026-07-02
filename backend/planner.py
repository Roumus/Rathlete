# -*- coding: utf-8 -*-
"""
planner.py – Regelbasierte Tagesplanung & Re-Planung.

KEINE KI: deterministische Regeln aus Phase, Readiness, Form (CTL/ATL/TSB),
echten Paces (aus Tests/Prognose), Wochenkontext, Zielen und Equipment.
Vorschläge werden NICHT automatisch gespeichert – die API gibt sie zurück,
der Nutzer bestätigt.

Konfigurierbar über das Setting `planner_prefs` (siehe PLANNER_DEFAULTS).
"""

import json
from datetime import date, datetime, timedelta

from database import (get_connection, get_current_phase, get_planned_range,
                      get_locations, get_goals, get_setting, set_setting, get_injuries,
                      add_planned, delete_planned)
from metrics import readiness, acwr

INTENSITY_ORDER = {"race": 4, "hard": 3, "moderate": 2, "easy": 1, "rest": 0}

# Welche Übungen brauchen welches Equipment (Schlagwort-Match)
EQUIP_NEEDS = {
    "sled":        ["sled"],
    "wall ball":   ["wall ball"],
    "sandbag":     ["sandbag"],
    "kniebeuge":   ["langhantel", "rack"],
    "kreuzheben":  ["langhantel", "hantelscheiben"],
    "rudergerät":  ["rudergerät"],
    "skierg":      ["skierg"],
    "laufband":    ["laufband", "laufstrecke", "tartanbahn"],
}

# Standard-Voreinstellungen – via Setting `planner_prefs` überschreibbar (siehe B).
PLANNER_DEFAULTS = {
    "readiness_mode":   "suggest",   # 'suggest' = Vorschlag zeigt Anpassung | 'auto' (für Batch)
    "max_shift_days":   5,           # wie weit Re-Planung verschieben darf
    "freeze_next_hours": 24,         # nächste X h nicht automatisch ändern (Batch)
    "max_hard_per_week": 2,
    "long_run_day":     6,           # 0=Mo … 6=So
    "quality_days":     [1, 3],      # Di, Do
    "recovery_week_every": 4,        # jede n-te Woche Deload
    "weekly_ramp_pct":  8,           # Volumen-Steigerung pro Aufbauwoche (%)
    "paces_from_tests": True,        # Paces aus Prognose/Tests statt fix
    "default_easy_min": 50,          # Basis-Easy-Dauer (Aufbauwoche 1)
    "long_run_min":     85,          # Basis-Long-Run-Dauer (Aufbauwoche 1)
    "taper_days":       14,          # Tage vor A-Wettkampf: Volumen zurückfahren (Taper)
    "post_race_days":   5,           # Tage nach A-Wettkampf: Erholung, keine harten Reize
}


def prefs() -> dict:
    """planner_prefs aus den Settings, über die Defaults gelegt."""
    p = dict(PLANNER_DEFAULTS)
    raw = get_setting("planner_prefs")
    if raw:
        try:
            user = json.loads(raw) if isinstance(raw, str) else raw
            if isinstance(user, dict):
                p.update({k: v for k, v in user.items() if v is not None})
        except Exception:
            pass
    return p


# ── Paces aus echten Daten ──────────────────────────────────────────────────────

def _fmt_pace(sec_per_km) -> str:
    if not sec_per_km:
        return "?"
    s = int(round(sec_per_km))
    return f"{s // 60}:{s % 60:02d}"


def _goal_marathon_sec():
    """MP-Sekunden aus einem Marathon-Ziel (z.B. 'sub 4:00') ableiten."""
    import re
    for g in get_goals("active"):
        txt = ((g.get("target_value") or "") + " " + (g.get("title") or "")).lower()
        if "marathon" not in txt:
            continue
        m = re.search(r"(\d{1,2}):(\d{2})(?::(\d{2}))?", txt)
        if m:
            h, mm, ss = int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)
            total = h * 3600 + mm * 60 + ss if h <= 6 else mm * 60 + ss
            return round(total / 42.195)
        m2 = re.search(r"(?:sub|unter)\s*(\d)\b", txt)
        if m2:
            return round(int(m2.group(1)) * 3600 / 42.195)
    return None


def athlete_paces(persist: bool = True) -> dict:
    """Schlüssel-Paces (Sek/km) aus Renn-Prognose, sonst Ziel, sonst Default.
    Persistiert nebenbei `pace_markers` für den .fit-/Garmin-Export."""
    mp = t = i = None
    try:
        from predict import predict_races, DIST
        pr = predict_races()
        if pr.get("have_data"):
            def pace_of(metric):
                p = pr["predictions"].get(metric)
                return round(p["sec"] / (DIST[metric] / 1000.0)) if p else None
            mp = pace_of("race_marathon")
            t  = pace_of("race_hm")    # Halbmarathon ≈ Schwelle (Amateur)
            i  = pace_of("race_5k")    # 5 km ≈ VO2max/Intervall
    except Exception:
        pass

    if mp is None:
        mp = _goal_marathon_sec() or 341      # 341 s/km = 5:41 (sub-4 Default)
    if t is None:
        t = mp - 20                            # Schwelle ~20 s schneller als MP
    if i is None:
        i = t - 18                             # Intervall ~18 s schneller als Schwelle
    e = mp + 75                                # Easy ~75 s langsamer als MP
    r = i - 12                                 # Repetition

    paces = {"E": e, "M": mp, "T": t, "I": i, "R": r}
    if persist:
        try:
            set_setting("pace_markers", {"MP": mp, "HMP": t, "E": e, "I": i, "T": t})
        except Exception:
            pass
    return paces


# ── Equipment ────────────────────────────────────────────────────────────────

def _equipment_at(location_name: str) -> set:
    for l in get_locations():
        if l["name"].lower() == (location_name or "").lower():
            return {e["name"].lower() for e in l["equipment"]}
    return set()


def equipment_check(description: str, location_name: str) -> dict:
    have = _equipment_at(location_name)
    desc = (description or "").lower()
    missing = []
    for key, needs in EQUIP_NEEDS.items():
        if key in desc:
            if not any(any(n in h for h in have) for n in needs):
                missing.append(key)
    return {"feasible": not missing, "missing": missing, "location": location_name}


# ── Renntag-Kopplung: Kontext aus den Zielen ────────────────────────────────────

def race_context(ref_date=None) -> dict:
    """Leitet aus den aktiven Zielen den Renn-Bezug ab (Rückwärts-Periodisierung):
    nächster (A-)Wettkampf + Tage bis dahin, sowie ein kürzlich absolvierter Wettkampf
    (für die Erholung danach). Grundlage für automatischen Taper/Recovery."""
    ref = ref_date or date.today()
    if isinstance(ref, str):
        ref = datetime.strptime(ref, "%Y-%m-%d").date()
    races = []
    for g in (get_goals("active") or []):
        td = g.get("target_date")
        if not td:
            continue
        try:
            d = datetime.strptime(td, "%Y-%m-%d").date()
        except Exception:
            continue
        races.append({"title": g.get("title"), "date": d, "days": (d - ref).days,
                      "priority": (g.get("priority") or "A").upper(),
                      "sport": (g.get("sport_type") or "")})
    future = sorted([r for r in races if r["days"] >= 0], key=lambda r: r["days"])
    a_future = [r for r in future if r["priority"] == "A"] or future
    nxt = a_future[0] if a_future else None
    recent = sorted([r for r in races if -14 <= r["days"] < 0], key=lambda r: r["days"], reverse=True)
    return {"next": nxt, "last": (recent[0] if recent else None), "future": future}


def _phase_from_days(days_left) -> str:
    """Fallback-Phase aus 'Tage bis Wettkampf' (Rückwärts-Periodisierung)."""
    if days_left is None:
        return "base"
    wks = days_left / 7.0
    if wks <= 2:   return "taper"
    if wks <= 6:   return "peak"
    if wks <= 12:  return "build"
    return "base"


# ── Phase → Qualitätstyp ──────────────────────────────────────────────────────

def _phase_kind(phase: dict) -> str:
    """Grobklasse der Phase aus Name/Fokus: base | build | peak | taper.
    Fällt auf die Renntag-Ableitung zurück, wenn keine benannte Phase greift."""
    txt = ((phase or {}).get("name", "") + " " + (phase or {}).get("focus", "")).lower()
    if any(k in txt for k in ("taper", "tapering")):
        return "taper"
    if any(k in txt for k in ("peak", "schärf", "wettkampf", "race")):
        return "peak"
    if any(k in txt for k in ("aufbau", "build", "spezif")):
        return "build"
    if txt.strip() in ("", "base"):
        # keine aussagekräftige Phase → aus Tagen bis zum nächsten A-Ziel ableiten
        nxt = race_context().get("next")
        if nxt:
            return _phase_from_days(nxt["days"])
    return "base"


def _quality_session(phase_kind: str, p: dict, paces: dict) -> dict:
    """Qualitätseinheit passend zur Phase, mit echten Paces."""
    I, T, M = _fmt_pace(paces["I"]), _fmt_pace(paces["T"]), _fmt_pace(paces["M"])
    if phase_kind == "base":
        return dict(sport_type="Run", title="Tempo / Schwelle", intensity="hard",
                    duration_min=50, focus="Schwelle", goal_codes="MARA",
                    description=f"3–4×8min @ {T}/km (Schwelle) / 2min Trab. Aerobe Schwelle anheben.")
    if phase_kind == "build":
        return dict(sport_type="Run", title="VO2max-Intervalle", intensity="hard",
                    duration_min=55, focus="VO2max", goal_codes="MARA,CAMPUS",
                    description=f"5×1000m @ {I}/km / 2–3min Trab. Oder 6×3min hart. Aerobes Dach.")
    if phase_kind == "peak":
        return dict(sport_type="Run", title="Renntempo-Schärfung", intensity="hard",
                    duration_min=45, focus="Spezifik", goal_codes="MARA",
                    description=f"2–3×2km @ {M}/km (Marathontempo) / 3min Trab. Renntempo festigen.")
    # taper
    return dict(sport_type="Run", title="Aktivierung (kurz, scharf)", intensity="moderate",
                duration_min=35, focus="Taper", goal_codes="MARA",
                description=f"3×3min @ {T}/km / 3min Trab + 4 Steigerungen. Spritzig bleiben, kaum Last.")


def _blocks_for_session(sug: dict, paces: dict) -> list:
    """Leitet aus einer fertigen Vorschlags-Einheit strukturierte Blöcke ab
    (Aufwärmen/Hauptteil/Auslaufen, Wiederholungen, echte Paces). EINE Stelle,
    damit Tagesvorschlag + Wochenvorschlag dieselbe Qualität wie der Generator haben.
    Gibt None zurück für Rest/Mobility/0-Minuten."""
    st = (sug.get("sport_type") or "").lower()
    inten = (sug.get("intensity") or "").lower()
    title = (sug.get("title") or "").lower()
    focus = (sug.get("focus") or "").lower()
    desc = (sug.get("description") or "").lower()
    dur = int(sug.get("duration_min") or 0)
    if st in ("rest", "mobility") or inten == "rest" or dur <= 0:
        return None
    E, M, T, I = (_fmt_pace(paces["E"]), _fmt_pace(paces["M"]),
                  _fmt_pace(paces["T"]), _fmt_pace(paces["I"]))
    if st in ("strength", "hyrox"):
        return [{"rounds": 1, "rest": "", "items": ["10min Mobilität + Aktivierung"]},
                {"rounds": 3, "rest": "2–3min", "items": ["Kniebeuge 5 Wdh @ schwer", "Kreuzheben 5 Wdh @ schwer"]},
                {"rounds": 3, "rest": "90s", "items": ["20 Wall Balls", "40m Farmers Carry"]}]
    WU = {"rounds": 1, "rest": "", "items": [f"15min einlaufen @ {E}/km (Z1–Z2)"]}
    CD = {"rounds": 1, "rest": "", "items": [f"10min auslaufen @ {E}/km (Z1)"]}
    # Long Run (ggf. mit Marathontempo-Block)
    if "long" in title or "long" in focus:
        main_min = max(30, dur - 20); main_km = round(main_min * 60 / max(1, paces["E"]))
        if "mp" in title or "marathontempo" in desc or "spezif" in focus:
            mp_km = max(6, round(main_km * 0.45))
            return [WU,
                    {"rounds": 1, "rest": "", "items": [f"{max(2, main_km - mp_km)}km @ {E}/km (Z2)"]},
                    {"rounds": 1, "rest": "", "items": [f"{mp_km}km @ {M}/km (Marathontempo)"]}]
        return [WU,
                {"rounds": 1, "rest": "", "items": [f"{main_km}km Hauptteil @ {E}/km (Z2, gleichmäßig)"]},
                {"rounds": 4, "rest": "100m Trab", "items": ["100m Steigerung"]}]
    # VO2max-Intervalle
    if "vo2" in title or "intervall" in title or "vo2max" in focus:
        reps = 5 if dur >= 50 else 4
        return [WU, {"rounds": reps, "rest": "2:30 Trab", "items": [f"1000m @ {I}/km (VO2max, Z5)"]}, CD]
    # Renntempo / Schärfung
    if "renntempo" in title or "schärf" in title or "spezif" in focus:
        reps = 3 if dur >= 45 else 2
        return [WU, {"rounds": reps, "rest": "3min Trab", "items": [f"2km @ {M}/km (Marathontempo)"]}, CD]
    # Aktivierung / Taper
    if "aktivier" in title or "taper" in focus or "taper" in title:
        return [{"rounds": 1, "rest": "", "items": [f"10min einlaufen @ {E}/km"]},
                {"rounds": 3, "rest": "3min Trab", "items": [f"3min @ {T}/km (zügig)"]},
                {"rounds": 4, "rest": "100m Trab", "items": ["100m Steigerung"]}]
    # Schwelle / Tempo
    if "schwelle" in title or "tempo" in title or "schwelle" in focus:
        reps = 4 if dur >= 50 else (3 if dur >= 42 else 2)
        return [WU, {"rounds": reps, "rest": "2min Trab", "items": [f"8min @ {T}/km (Schwelle, Z4)"]}, CD]
    # Easy / Recovery / Entlastung
    if inten == "easy" or any(k in title for k in ("easy", "recovery", "entlastung", "erholung", "regen", "ruhe")):
        z = "Z1" if ("recovery" in title or "erholung" in title or "z1" in desc) else "Z2"
        return [{"rounds": 1, "rest": "", "items": [f"{dur}min @ {E}/km ({z}, locker)"]}]
    # moderater Lauf als Fallback
    if inten in ("moderate", "hard"):
        return [WU, {"rounds": 1, "rest": "", "items": [f"{max(10, dur - 25)}min @ {T}/km (zügig)"]}, CD]
    return [{"rounds": 1, "rest": "", "items": [f"{dur}min @ {E}/km (Z2)"]}]


# ── Tagesvorschlag ──────────────────────────────────────────────────────────────

def suggest_workout(target_date: str, location: str = None) -> dict:
    """Datenbasierter Tagesvorschlag: Phase, Readiness (fein), Form/TSB,
    echte Paces, Hart-Locker-Abstand, Equipment."""
    d = datetime.strptime(target_date, "%Y-%m-%d").date()
    p = prefs()
    _cons = get_setting("day_constraints") or {}
    dc = _cons.get(target_date) if isinstance(_cons, dict) else None
    phase = get_current_phase() or {}
    pk = _phase_kind(phase)
    r = readiness()
    form = r.get("form", {})
    level = r.get("level", "green")
    tsb = form.get("tsb")
    paces = athlete_paces() if p.get("paces_from_tests", True) else \
        {"E": 380, "M": 341, "T": 321, "I": 303, "R": 291}
    E, M = _fmt_pace(paces["E"]), _fmt_pace(paces["M"])

    if not location:
        locs = get_locations()
        location = next((l["name"] for l in locs if l["is_default"]),
                        locs[0]["name"] if locs else "Zuhause")

    around = get_planned_range((d - timedelta(days=2)).isoformat(), (d + timedelta(days=2)).isoformat())
    existing = [w for w in around if w["date"] == target_date and w.get("event_type") == "training"]
    blocked = any(w["date"] == target_date and w.get("event_type") == "blocked" for w in around)
    prev_hard = any(w["date"] == (d - timedelta(days=1)).isoformat()
                    and INTENSITY_ORDER.get(w.get("intensity"), 0) >= 3 for w in around)
    next_hard = any(w["date"] == (d + timedelta(days=1)).isoformat()
                    and INTENSITY_ORDER.get(w.get("intensity"), 0) >= 3 for w in around)

    reasons = []
    if blocked:
        return {"date": target_date, "location": location, "blocked": True,
                "suggestion": None, "reasons": ["Tag ist blockiert – kein Training vorgesehen."]}

    weekday = d.weekday()
    long_day = int(p.get("long_run_day", 6))
    quality_days = set(p.get("quality_days", [1, 3]))

    # ── Grundauswahl nach Wochenstruktur ──
    if weekday == long_day:
        km = 14 + (2 if (form.get("ctl", 0) > 55) else 0)
        if pk == "build":
            sug = dict(sport_type="Run", title="Long Run + MP-Block", intensity="moderate",
                       duration_min=p.get("long_run_min", 85), focus="Spezifik", goal_codes="MARA",
                       description=f"~{km}km Z2 @ {E}/km, letzte 8–12km @ {M}/km (Marathontempo).")
        else:
            sug = dict(sport_type="Run", title="Long Run", intensity="moderate",
                       duration_min=p.get("long_run_min", 85), focus="Grundlage", goal_codes="MARA",
                       description=f"~{km}km Z2 @ {E}/km, letzte 10–15min oberes Z2. Marathonaufbau.")
        reasons.append(f"{['Mo','Di','Mi','Do','Fr','Sa','So'][long_day]} = Long-Run-Tag (Marathon-A-Ziel).")
    elif weekday in quality_days:
        sug = _quality_session(pk, p, paces)
        reasons.append(f"Qualitätstag (Phase: {phase.get('name','–')} → {sug['title']}).")
    else:
        sug = dict(sport_type="Run", title="Easy Run", intensity="easy",
                   duration_min=p.get("default_easy_min", 50), focus="Grundlage", goal_codes="MARA",
                   description=f"{p.get('default_easy_min',50)}min Z2 @ {E}/km locker. Grundlagenumfang.")
        reasons.append("Standard-Grundlageneinheit.")

    # ── Hart-Locker-Abstand (Polarisierung) ──
    if INTENSITY_ORDER.get(sug["intensity"], 0) >= 3 and (prev_hard or next_hard):
        reasons.append(("Gestern hart" if prev_hard else "Morgen hart") +
                       " → Qualität auf locker reduziert (Polarisierung 80/20).")
        sug = dict(sport_type="Run", title="Easy Run", intensity="easy",
                   duration_min=p.get("default_easy_min", 50), focus="Grundlage", goal_codes="MARA",
                   description=f"{p.get('default_easy_min',50)}min Z2 @ {E}/km. Schützt die harten Tage.")

    # ── Readiness/Form-Leitplanke ──
    hard = INTENSITY_ORDER.get(sug["intensity"], 0) >= 3
    if level == "red":
        sug = dict(sport_type="Run", title="Recovery / Ruhe", intensity="easy", duration_min=30,
                   focus="Erholung", description="30min Z1 ODER Ruhetag. Readiness ROT.")
        reasons = ["Readiness ROT – nur Regeneration."] + r.get("flags", [])
    elif level == "yellow" and hard:
        sug["title"] = "Tempo (reduziert)"; sug["intensity"] = "moderate"
        sug["duration_min"] = max(35, int(sug.get("duration_min", 50) * 0.7))
        sug["description"] = f"Verkürzt/leichter: 2×6min @ {_fmt_pace(paces['T'])}/km / 3min Trab. " \
                             "Readiness gelb → Intensität raus."
        reasons.append("Readiness GELB → Qualität abgeschwächt (Tempo statt Intervalle).")
    elif tsb is not None and tsb < -25 and hard:
        sug["title"] = "Easy statt Qualität"; sug["intensity"] = "easy"
        sug["description"] = f"45min Z2 @ {E}/km. TSB {tsb}: zu ermüdet für harte Reize."
        reasons.append(f"TSB {tsb} (deutliche Ermüdung) → harte Einheit verschoben.")

    # ── ACWR-Leitplanke (Lastspitze = Verletzungsrisiko) ──
    ac = acwr()
    acr = ac.get("acwr")
    deload = False
    if acr is not None and acr > 1.5:
        deload = True
        if INTENSITY_ORDER.get(sug["intensity"], 0) >= 2:
            sug = dict(sport_type="Run", title="Entlastung (ACWR hoch)", intensity="easy",
                       duration_min=min(40, p.get("default_easy_min", 50)), focus="Entlastung", goal_codes="MARA",
                       description=f"30–40min Z1–Z2 @ {E}/km ODER Ruhe. Akutlast deutlich über Schnitt.")
        reasons.append(f"ACWR {acr} (>1,5: akute Lastspitze) → Entlastung, Verletzungsrisiko senken.")
    elif acr is not None and acr > 1.3 and INTENSITY_ORDER.get(sug["intensity"], 0) >= 3:
        sug["intensity"] = "moderate"
        reasons.append(f"ACWR {acr} (erhöht) → Qualität gedämpft, keine zweite Lastspitze.")

    # ── Verletzungs-Awareness ──
    open_inj = get_injuries("open") or []
    if open_inj:
        worst = max(open_inj, key=lambda x: (x.get("severity") or 0))
        sev = worst.get("severity") or 0
        area = worst.get("area") or "?"
        if sev >= 4:
            sug = dict(sport_type="Mobility", title="Mobilität / Ruhe (Verletzung)", intensity="rest",
                       duration_min=20, focus="Schutz",
                       description=f"Akute Verletzung: {area} ({sev}/5). Heute Mobilität/Ruhe, nicht belasten.")
            reasons = [f"⚠ Offene Verletzung {area} ({sev}/5) → Schonung hat Vorrang."] + reasons
        elif sev >= 3 and INTENSITY_ORDER.get(sug["intensity"], 0) >= 3:
            sug["title"] = "Easy statt Qualität (Niggle)"; sug["intensity"] = "easy"
            sug["description"] = f"Lockere Einheit @ {E}/km – {area} ({sev}/5) schonen, keine harten Reize."
            reasons.append(f"Offene Verletzung {area} ({sev}/5) → keine harte Einheit.")
        else:
            reasons.append(f"Niggle beachten: {area} ({sev}/5).")

    # ── Tages-Constraint (Verfügbarkeit/Ort/Zeit) ──
    if dc:
        mode = dc.get("mode")
        if mode == "rest":
            sug = dict(sport_type="Rest", title="Ruhetag (Verfügbarkeit)", intensity="rest",
                       duration_min=0, focus="Erholung", description="Heute bewusst frei (keine Zeit/Ruhe eingetragen).")
            reasons.append("Constraint: heute frei/keine Zeit.")
        elif mode == "gym_only" and sug.get("sport_type") == "Run":
            sug = dict(sport_type="Strength", title="Kraft/Hyrox (Studio)", intensity="moderate",
                       focus="Kraft", goal_codes="HYROX",
                       duration_min=min(50, int(dc.get("minutes") or 50)),
                       description="Nur Studio möglich: Kraft + Hyrox-Stationen statt Lauf.")
            reasons.append("Constraint: nur Studio → Kraft/Hyrox statt Lauf.")
        elif mode == "run_only" and sug.get("sport_type") in ("Strength", "Hyrox", "Mobility"):
            sug = dict(sport_type="Run", title="Easy Run", intensity="easy",
                       focus="Grundlage", goal_codes="MARA",
                       duration_min=min(int(p.get("default_easy_min", 50)), int(dc.get("minutes") or 50)),
                       description=f"Nur Laufen möglich: {E}/km locker statt Studio.")
            reasons.append("Constraint: nur Laufen → Lauf statt Studio.")
        if dc.get("location"):
            location = dc["location"]
        if dc.get("minutes") and sug.get("duration_min"):
            try:
                sug["duration_min"] = min(int(sug["duration_min"]), int(dc["minutes"]))
                reasons.append(f"Zeitbudget {dc['minutes']} min berücksichtigt.")
            except Exception:
                pass

    sug["date"] = target_date
    sug["location"] = location
    sug["event_type"] = "training"

    # Strukturierte Segmente anhängen – gleiche Qualität wie der Wochen-Generator.
    try:
        _blocks = _blocks_for_session(sug, paces)
        if _blocks:
            sug["steps_json"] = json.dumps(_blocks)
            sug["description"] = _blocks_summary(_blocks)
    except Exception:
        pass

    check = equipment_check(sug.get("description", ""), location)
    if not check["feasible"]:
        reasons.append(f"⚠ Am Ort '{location}' fehlt: {', '.join(check['missing'])}.")
    if existing:
        reasons.append(f"Hinweis: Für diesen Tag ist bereits geplant: {existing[0]['title']}.")

    return {"date": target_date, "location": location, "blocked": False,
            "phase": phase.get("name"), "phase_kind": pk, "readiness": level,
            "tsb": tsb, "acwr": acr, "deload": deload,
            "injuries": [{"area": i.get("area"), "severity": i.get("severity")} for i in open_inj],
            "paces": {k: _fmt_pace(v) for k, v in paces.items()},
            "suggestion": sug, "equipment": check, "reasons": reasons,
            "already_planned": existing}


def propose_replan(blocked_date: str) -> dict:
    """Verschiebevorschläge für einen zu blockierenden Tag. Schlüsseleinheiten
    (hard/race) auf den nächsten freien geeigneten Tag; lockere ggf. streichen.
    Reichweite über prefs['max_shift_days'] steuerbar."""
    p = prefs()
    max_shift = int(p.get("max_shift_days", 5))
    d = datetime.strptime(blocked_date, "%Y-%m-%d").date()
    window = get_planned_range(blocked_date, (d + timedelta(days=max_shift + 2)).isoformat())
    affected = [w for w in window if w["date"] == blocked_date and w.get("event_type") == "training"
                and w.get("status") != "done"]
    if not affected:
        return {"blocked_date": blocked_date, "proposals": [],
                "note": "Keine zu verschiebenden Einheiten an diesem Tag."}

    by_day = {}
    for w in window:
        if w.get("event_type") == "training":
            by_day.setdefault(w["date"], []).append(w)

    proposals = []
    for w in affected:
        target = None
        for off in range(1, max_shift + 1):
            cand = (d + timedelta(days=off)).isoformat()
            cand_items = by_day.get(cand, [])
            cand_blocked = any(x.get("event_type") == "blocked" for x in window if x["date"] == cand)
            if cand_blocked:
                continue
            cand_max = max([INTENSITY_ORDER.get(x.get("intensity"), 0) for x in cand_items], default=0)
            this_int = INTENSITY_ORDER.get(w.get("intensity"), 0)
            # Spacing: harte Einheit nicht auf einen Tag direkt neben einem harten Tag
            adj_hard = False
            cdt = d + timedelta(days=off)
            for o in (-1, 1):
                xx = (cdt + timedelta(days=o)).isoformat()
                if max([INTENSITY_ORDER.get(z.get("intensity"), 0) for z in by_day.get(xx, [])], default=0) >= 3:
                    adj_hard = True; break
            if this_int >= 3 and (cand_max >= 3 or adj_hard):
                continue
            if not cand_items or (this_int <= 1):
                target = cand; break
            if this_int >= 3 and cand_max <= 1:
                target = cand; break
        if target:
            proposals.append({"workout_id": w["id"], "title": w["title"],
                              "from": blocked_date, "to": target, "action": "move",
                              "reason": f"{'Schlüsseleinheit' if INTENSITY_ORDER.get(w.get('intensity'),0)>=3 else 'Lockere Einheit'} auf nächsten geeigneten Tag."})
        else:
            proposals.append({"workout_id": w["id"], "title": w["title"],
                              "from": blocked_date, "to": None, "action": "drop",
                              "reason": f"Kein konfliktfreier Tag in {max_shift} Tagen – streichen empfohlen."})
    return {"blocked_date": blocked_date, "proposals": proposals}


def realign_from(start_date: str) -> dict:
    """Richtet die KOMMENDEN geplanten Einheiten ab `start_date` an der tatsächlichen
    Last aus: harte Einheiten direkt nach einem (real absolvierten oder geplanten) harten
    Tag bzw. bei hohem ACWR werden zum Abschwächen vorgeschlagen. 🔒-Einheiten bleiben."""
    from metrics import acwr as _acwr, activity_load
    d0 = datetime.strptime(start_date, "%Y-%m-%d").date()
    end = (d0 + timedelta(days=10)).isoformat()
    window = get_planned_range(start_date, end)

    # Tatsächlich harte Tage der letzten 3 Tage (Last-Proxy aus Aktivitäten)
    conn = get_connection()
    rows = conn.execute("""
        SELECT substr(replace(start_date,'T',' '),1,10) AS d, sport_type, duration_sec,
               distance_m, avg_hr, avg_power_w, tss
        FROM activities
        WHERE substr(replace(start_date,'T',' '),1,10) BETWEEN ? AND ?""",
        ((d0 - timedelta(days=3)).isoformat(), end)).fetchall()
    conn.close()
    hard_days = set()
    for r in rows:
        try:
            if activity_load(dict(r)) >= 65:   # harte/lange Einheit
                hard_days.add(r["d"])
        except Exception:
            pass

    ac = _acwr().get("acwr")
    inj = get_injuries("open") or []
    inj_sev = max([(i.get("severity") or 0) for i in inj], default=0)
    p = prefs()
    max_shift = int(p.get("max_shift_days", 5))

    # Geplante Intensität & Blockaden je Tag (für „move statt downgrade")
    plan_by_day, blocked_days = {}, set()
    for w in window:
        if w.get("event_type") == "blocked":
            blocked_days.add(w["date"])
        elif w.get("event_type") == "training":
            plan_by_day.setdefault(w["date"], []).append(INTENSITY_ORDER.get(w.get("intensity"), 0))

    def _free_or_easy(ds):
        ints = plan_by_day.get(ds, [])
        return ds not in blocked_days and (not ints or max(ints) <= 1)

    def _adj_hard(ds):
        dd = datetime.strptime(ds, "%Y-%m-%d").date()
        for o in (-1, 1):
            x = (dd + timedelta(days=o)).isoformat()
            if x in hard_days or max(plan_by_day.get(x, [0])) >= 3:
                return True
        return False

    def _find_move(from_ds):
        dd = datetime.strptime(from_ds, "%Y-%m-%d").date()
        for off in range(1, max_shift + 1):
            for sgn in (1, -1):
                cand = (dd + timedelta(days=sgn * off)).isoformat()
                if cand <= start_date or cand in blocked_days:
                    continue
                if _free_or_easy(cand) and not _adj_hard(cand):
                    return cand
        return None

    proposals = []

    # Verpasste Schlüsseleinheiten (letzte Tage, hart, nicht erledigt) → nachholen/streichen
    missed = get_planned_range((d0 - timedelta(days=4)).isoformat(),
                               (d0 - timedelta(days=1)).isoformat())
    for w in missed:
        if (w.get("event_type") == "training" and w.get("status") == "planned"
                and INTENSITY_ORDER.get(w.get("intensity"), 0) >= 3 and not w.get("locked")):
            mv = _find_move(start_date)
            if mv:
                plan_by_day.setdefault(mv, []).append(3); hard_days.add(mv)
                proposals.append({"workout_id": w["id"], "title": w["title"], "from": w["date"],
                                  "action": "move", "to": mv,
                                  "reason": f"Verpasste Schlüsseleinheit ({w['date']}) → nachholen am {mv}."})
            else:
                proposals.append({"workout_id": w["id"], "title": w["title"], "from": w["date"],
                                  "action": "drop", "reason": f"Verpasst ({w['date']}), kein freier Tag → streichen."})

    up = sorted([w for w in window if w.get("event_type") == "training" and w.get("status") != "done"],
                key=lambda x: x["date"])
    for w in up:
        wd = w["date"]
        intn = INTENSITY_ORDER.get(w.get("intensity"), 0)
        if w.get("locked"):
            if intn >= 3:
                hard_days.add(wd)
            continue
        if inj_sev >= 4 and intn >= 2:
            proposals.append({"workout_id": w["id"], "title": w["title"], "from": wd,
                              "action": "downgrade", "reason": f"Akute Verletzung ({inj_sev}/5) → nur locker/Ruhe."})
            continue
        if inj_sev >= 3 and intn >= 3:
            proposals.append({"workout_id": w["id"], "title": w["title"], "from": wd,
                              "action": "downgrade", "reason": f"Offene Verletzung ({inj_sev}/5) → harte Einheit abschwächen."})
            continue
        if intn >= 3:
            prev = (datetime.strptime(wd, "%Y-%m-%d").date() - timedelta(days=1)).isoformat()
            if ac is not None and ac > 1.5:
                # systemische Lastspitze → Verschieben hilft nicht, abschwächen
                proposals.append({"workout_id": w["id"], "title": w["title"], "from": wd,
                                  "action": "downgrade", "reason": f"ACWR {ac} (Lastspitze) → harte Einheit abschwächen."})
            elif prev in hard_days or wd in hard_days:
                # Spacing-Problem → ZUERST verschieben, nur wenn kein Platz: abschwächen
                mv = _find_move(wd)
                if mv:
                    plan_by_day.setdefault(mv, []).append(3); hard_days.add(mv)
                    proposals.append({"workout_id": w["id"], "title": w["title"], "from": wd,
                                      "action": "move", "to": mv,
                                      "reason": f"Hart nach hartem Tag → auf {mv} verschieben (Entzerrung)."})
                else:
                    proposals.append({"workout_id": w["id"], "title": w["title"], "from": wd,
                                      "action": "downgrade", "reason": "Hart nach hartem Tag, kein freier Tag → auf locker."})
            else:
                hard_days.add(wd)   # bleibt hart → zählt als harter Tag für Folgetage
    note = "Plan ist bereits gut ausbalanciert." if not proposals else None
    return {"start": start_date, "acwr": ac, "injury_sev": inj_sev, "proposals": proposals, "note": note}


# ── Defizit-/Gewichtungs-Engine + Wochen-Generator ──────────────────────────────

def recent_profile(weeks: int = 4) -> dict:
    """Grobe Ist-Lage der letzten Wochen: mittleres HF-Decoupling (aerobe Basis) und
    häufigste Limiter-Tags (Schwächen). Best effort."""
    conn = get_connection()
    decs = []
    for x in conn.execute("SELECT metrics_json FROM activity_analysis").fetchall():
        try:
            mm = json.loads(x[0])
            if mm.get("decoupling_pct") is not None:
                decs.append(mm["decoupling_pct"])
        except Exception:
            pass
    lim_cut = (date.today() - timedelta(weeks=8)).isoformat()
    tags = {}
    for r in conn.execute("SELECT limiters FROM session_feedback WHERE date >= ?", (lim_cut,)).fetchall():
        for t in (r[0] or "").split(","):
            t = t.strip()
            if t:
                tags[t] = tags.get(t, 0) + 1
    conn.close()
    avg_dec = round(sum(decs) / len(decs), 1) if decs else None
    return {"avg_decoupling": avg_dec, "limiter_tags": tags,
            "aerobic_weak": (avg_dec is not None and avg_dec > 6)}


def _season_anchor():
    """Frühester Trainingstag (Plan oder Aktivität) als Saison-Anker für den Deload-Rhythmus."""
    conn = get_connection()
    try:
        a = conn.execute("SELECT MIN(substr(replace(start_date,'T',' '),1,10)) FROM activities").fetchone()[0]
        b = conn.execute("SELECT MIN(date) FROM planned_workouts").fetchone()[0]
    finally:
        conn.close()
    cands = [x for x in (a, b) if x]
    if not cands:
        return None
    try:
        return min(datetime.strptime(x, "%Y-%m-%d").date() for x in cands)
    except Exception:
        return None


def _avg_weekly_load(weeks: int = 3) -> float:
    """Mittlere Wochenlast der letzten `weeks` vollen Wochen (Mo–So), als chronischer Anker."""
    from metrics import daily_loads
    loads = daily_loads()
    if not loads:
        return 0.0
    today = date.today()
    this_mon = today - timedelta(days=today.weekday())
    tot = 0.0
    for w in range(1, weeks + 1):
        ws = this_mon - timedelta(weeks=w)
        tot += sum(loads.get((ws + timedelta(days=i)).isoformat(), 0.0) for i in range(7))
    return tot / weeks


def weekly_progression(start_date: str) -> dict:
    """Volumen-Faktor für die Woche: Aufbau rampt ~ramp%/Woche (ACWR-gedeckelt),
    jede n-te Woche Deload (−40%). Saison-verankert; ACWR-Sicherung greift zusätzlich."""
    p = prefs()
    ramp = float(p.get("weekly_ramp_pct", 8)) / 100.0
    every = int(p.get("recovery_week_every", 4) or 0)
    anchor = _season_anchor()
    d0 = datetime.strptime(start_date, "%Y-%m-%d").date()
    week_idx = max(0, (d0 - anchor).days // 7) if anchor else 0
    deload = bool(every) and ((week_idx + 1) % every == 0)
    ac = acwr().get("acwr")
    if ac is not None and ac > 1.4:
        deload = True
    # Position innerhalb des Aufbau-Zyklus (0..every-2) → progressive Rampe bis zum Deload
    pos = (week_idx % every) if every else (week_idx % 4)
    factor = 0.6 if deload else min(1.0 + ramp * pos, 1.25)
    return {"week_idx": week_idx + 1, "deload": deload, "factor": round(factor, 2),
            "ramp_pct": round(ramp * 100), "chronic_weekly": round(_avg_weekly_load(3)) or None,
            "cycle_pos": pos + 1, "cycle_len": every or 4}


def pick_focuses(phase_kind: str, n: int, prof: dict) -> list:
    """Geordnete Qualitäts-Reize für n Slots aus {threshold, vo2max, compromised}."""
    if n <= 0:
        return []
    base = {"base": {"threshold": 3, "vo2max": 1, "compromised": 2},
            "build": {"threshold": 2, "vo2max": 3, "compromised": 3},
            "peak": {"threshold": 3, "vo2max": 1, "compromised": 3},
            "taper": {"threshold": 2, "vo2max": 1, "compromised": 1}}.get(phase_kind,
            {"threshold": 2, "vo2max": 2, "compromised": 2})
    score = dict(base)
    tags = prof.get("limiter_tags", {})
    if (tags.get("legs", 0) + tags.get("prefatigue", 0)) >= 2:
        score["compromised"] += 3
    if tags.get("lactate", 0) >= 2:
        score["threshold"] += 2
    order = sorted(score, key=score.get, reverse=True)
    # n Slots füllen: erst nach Rang, dann rotierend
    out = []
    i = 0
    while len(out) < n:
        out.append(order[i % len(order)])
        i += 1
    return out


def _session_for_focus(focus: str, paces: dict, p: dict) -> dict:
    """Baut eine Einheit MIT strukturierten Segmenten (steps_json): Aufwärmen, Hauptteil
    (Wiederholungen mit klaren Zielen je Schritt), Auslaufen. items[] in einem Block mit
    rounds>1 = eine Runde mit mehreren Schritten; rest = Erholung zwischen den Runden."""
    E, M, T, I = (_fmt_pace(paces["E"]), _fmt_pace(paces["M"]),
                  _fmt_pace(paces["T"]), _fmt_pace(paces["I"]))
    em = int(p.get("default_easy_min", 50)); lm = int(p.get("long_run_min", 85))
    WU = {"rounds": 1, "rest": "", "items": [f"15min einlaufen @ {E}/km (Z1–Z2)"]}
    CD = {"rounds": 1, "rest": "", "items": [f"10min auslaufen @ {E}/km (Z1)"]}

    def build(sport, title, intensity, focus_lbl, codes, blocks, dur):
        return dict(sport_type=sport, title=title, intensity=intensity, duration_min=dur,
                    focus=focus_lbl, goal_codes=codes, steps_json=json.dumps(blocks),
                    description=_blocks_summary(blocks))

    if focus == "threshold":
        return build("Run", "Tempo / Schwelle", "hard", "Schwelle", "MARA",
                     [WU, {"rounds": 4, "rest": "2min Trab", "items": [f"8min @ {T}/km (Schwelle, Z4)"]}, CD], 55)
    if focus == "vo2max":
        return build("Run", "VO2max-Intervalle", "hard", "VO2max", "MARA,CAMPUS",
                     [WU, {"rounds": 5, "rest": "2:30 Trab", "items": [f"1000m @ {I}/km (VO2max, Z5)"]}, CD], 58)
    if focus == "compromised":
        return build("Hyrox", "Compromised Running (Brick)", "hard", "Spezifik", "HYROX",
                     [WU, {"rounds": 4, "rest": "60s Übergang",
                           "items": [f"1000m @ {M}/km (Renntempo)", "15 Wall Balls (9kg)", "50m Sled Push"]}, CD], 60)
    if focus == "strength":
        return build("Strength", "Kraft / Hyrox-Stationen", "moderate", "Kraft", "HYROX",
                     [{"rounds": 1, "rest": "", "items": ["10min Mobilität + Aktivierung"]},
                      {"rounds": 3, "rest": "2–3min", "items": ["Kniebeuge 5 Wdh @ schwer", "Kreuzheben 5 Wdh @ schwer"]},
                      {"rounds": 3, "rest": "90s", "items": ["20 Wall Balls", "40m Farmers Carry"]}], 50)
    if focus == "long":
        main_min = max(30, lm - 20)
        main_km = round(main_min * 60 / max(1, paces["E"]) / 1000 * 1000)  # km ≈ min*60/sec_per_km
        main_km = round(main_min * 60 / max(1, paces["E"]))
        return build("Run", "Long Run", "moderate", "Grundlage", "MARA",
                     [WU,
                      {"rounds": 1, "rest": "", "items": [f"{main_km}km Hauptteil @ {E}/km (Z2, gleichmäßig locker)"]},
                      {"rounds": 4, "rest": "100m Trab", "items": ["100m Steigerung (zügig, nicht sprinten)"]}], lm)
    return build("Run", "Easy Run", "easy", "Grundlage", "MARA",
                 [{"rounds": 1, "rest": "", "items": [f"{em}min @ {E}/km (Z2, locker, nasal atembar)"]}], em)


def _blocks_summary(blocks: list) -> str:
    """Kurze, lesbare Einzeilen-Zusammenfassung der Blöcke (für Listen/Landing)."""
    parts = []
    for b in blocks:
        body = " + ".join(b.get("items", []))
        if b.get("rounds", 1) > 1:
            body = f"{b['rounds']}× ({body})"
        if b.get("rest"):
            body += f" / {b['rest']}"
        parts.append(body)
    return " · ".join(parts)


def _adjacent(ds: str, dates: list) -> bool:
    d = datetime.strptime(ds, "%Y-%m-%d").date()
    return any(abs((d - datetime.strptime(x, "%Y-%m-%d").date()).days) <= 1 for x in dates)


def generate_week(start_date: str, days: int = 7) -> dict:
    """Balancierter Wochen-Vorschlag: Lastziel/harte Tage/Verfügbarkeit + Defizit-Gewichtung.
    Schlägt nur für FREIE Tage vor (vorhandene manuelle/🔒/erledigte Einheiten bleiben);
    bereits auto-generierte Einheiten gelten als ersetzbar."""
    d0 = datetime.strptime(start_date, "%Y-%m-%d").date()
    p = prefs()
    phase = get_current_phase() or {}
    pk = _phase_kind(phase)
    paces = athlete_paces()
    prof = recent_profile()
    ac = acwr().get("acwr")
    inj = get_injuries("open") or []
    inj_sev = max([(i.get("severity") or 0) for i in inj], default=0)
    cons = get_setting("day_constraints") or {}
    if not isinstance(cons, dict):
        cons = {}

    window = get_planned_range(start_date, (d0 + timedelta(days=days - 1)).isoformat())
    by_day = {}
    for w in window:
        by_day.setdefault(w["date"], []).append(w)
    replaceable = [w["id"] for w in window
                   if w.get("auto") and w.get("status") != "done" and not w.get("locked")]

    # Wochen-Progression: Volumen-Rampe + Deload-Rhythmus
    prog = weekly_progression(start_date)
    deload = prog["deload"]
    factor = prog["factor"]
    max_hard = int(p.get("max_hard_per_week", 2))
    if deload:
        max_hard = max(1, max_hard - 1)
    elif ac is not None and ac > 1.5:
        max_hard = max(0, max_hard - 1); deload = True
    if prof.get("aerobic_weak"):
        max_hard = max(1, max_hard - 1)   # schwache Basis → weniger hart, mehr Z2
    if inj_sev >= 4:
        max_hard = 0                       # akute Verletzung → keine Qualität
    elif inj_sev >= 3:
        max_hard = min(max_hard, 1)        # Niggle → höchstens eine harte Einheit

    # Renntag-Kopplung: Taper vor A-Wettkampf / Erholung danach (Rückwärts-Periodisierung)
    rc = race_context(d0)
    _nxt, _last = rc.get("next"), rc.get("last")
    taper_days = int(p.get("taper_days", 14)); post_days = int(p.get("post_race_days", 5))
    race_mode, race_date = None, None
    if _nxt and 0 <= _nxt["days"] <= taper_days:
        race_mode = "taper"; race_date = _nxt["date"]
        # Volumen progressiv zurückfahren (näher am Rennen → weniger), Intensität schlank halten
        factor = min(factor, max(0.45, min(1.0, _nxt["days"] / max(1, taper_days))))
        max_hard = min(max_hard, 1)
    elif _last and (-_last["days"]) <= post_days:
        race_mode = "recovery"; race_date = _last["date"]
        factor = min(factor, 0.6); max_hard = 0

    # skalierte Dauern (Volumen-Rampe) für diese Woche
    pp = dict(p)
    pp["default_easy_min"] = max(30, min(90, round(int(p.get("default_easy_min", 50)) * factor)))
    pp["long_run_min"] = max(50, min(180, round(int(p.get("long_run_min", 85)) * factor)))

    long_day = int(p.get("long_run_day", 6))
    quality_days = set(p.get("quality_days", [1, 3]))
    focuses = pick_focuses(pk, max_hard, prof)

    def occupied(ds):
        for e in by_day.get(ds, []):
            if e.get("event_type") == "blocked":
                return "blocked"
            if e.get("event_type") == "training" and (
                    e.get("status") == "done" or e.get("locked") or not e.get("auto")):
                return "occupied"
        dc = cons.get(ds) or {}
        if dc.get("mode") == "rest":
            return "rest"
        return None

    proposals, placed_hard, fi = [], [], 0
    for off in range(days):
        dt = d0 + timedelta(days=off); ds = dt.isoformat(); wd = dt.weekday()
        if race_date and ds == race_date.isoformat():
            continue   # Wettkampftag selbst nicht überplanen
        st = occupied(ds)
        if st:
            continue   # belegt/blockiert/Ruhe → freilassen
        dc = cons.get(ds) or {}
        gym_only = dc.get("mode") == "gym_only"
        run_only = dc.get("mode") == "run_only"

        if wd == long_day and not gym_only:
            if inj_sev >= 4:
                sug = _session_for_focus("easy", paces, pp); reason = "Long ausgesetzt (Verletzung)"
            elif race_mode == "taper":
                sug = _session_for_focus("easy", paces, pp); reason = "verkürzter lockerer Lauf statt Long"
            elif race_mode == "recovery":
                sug = _session_for_focus("easy", paces, pp); reason = "lockerer Lauf (Erholung)"
            else:
                sug = _session_for_focus("long", paces, pp); reason = "Long-Run-Tag"
        elif wd in quality_days and len(placed_hard) < max_hard and not _adjacent(ds, placed_hard):
            focus = focuses[fi % len(focuses)] if focuses else "threshold"; fi += 1
            if gym_only:
                sug = _session_for_focus("strength", paces, pp); reason = "Qualität (Studio): Kraft"
            else:
                if run_only and focus == "compromised":
                    focus = "threshold"
                sug = _session_for_focus(focus, paces, pp); reason = f"Qualität: {focus}"
            if inj_sev >= 3 and INTENSITY_ORDER.get(sug["intensity"], 0) >= 3:
                sug = _session_for_focus("easy", paces, pp); reason += " → locker (Verletzung)"
            if INTENSITY_ORDER.get(sug["intensity"], 0) >= 3:
                placed_hard.append(ds)
        else:
            sug = _session_for_focus("strength" if gym_only else "easy", paces, pp)
            reason = "Grundlage" if not gym_only else "Studio-Grundlage"

        # Erholung nach Wettkampf: nichts Moderates+ zulassen
        if race_mode == "recovery" and INTENSITY_ORDER.get(sug.get("intensity"), 0) >= 2:
            sug = _session_for_focus("easy", paces, pp); reason = "lockerer Lauf (Erholung)"
        # Renn-Bezug in der Begründung sichtbar machen
        if race_mode == "taper" and _nxt:
            reason = f"Taper ({_nxt['days']} T bis {_nxt['title']}) · " + reason
        elif race_mode == "recovery" and _last:
            reason = f"Erholung nach {_last['title']} · " + reason

        if dc.get("location"):
            sug["location"] = dc["location"]
        if dc.get("minutes") and sug.get("duration_min"):
            try:
                sug["duration_min"] = min(int(sug["duration_min"]), int(dc["minutes"]))
            except Exception:
                pass
        sug["auto"] = 1
        proposals.append({"date": ds, "suggestion": sug, "reason": reason})

    return {"start": start_date, "days": days, "phase": phase.get("name"), "deload": deload,
            "acwr": ac, "injury_sev": inj_sev, "aerobic_weak": prof.get("aerobic_weak"),
            "avg_decoupling": prof.get("avg_decoupling"), "focuses": focuses,
            "max_hard": max_hard, "proposals": proposals, "replaceable": replaceable,
            "week_idx": prog["week_idx"], "factor": factor, "ramp_pct": prog["ramp_pct"],
            "cycle_pos": prog["cycle_pos"], "cycle_len": prog["cycle_len"],
            "chronic_weekly": prog["chronic_weekly"], "easy_min": pp["default_easy_min"],
            "long_min": pp["long_run_min"], "race_mode": race_mode,
            "race": ({"title": _nxt["title"], "days": _nxt["days"]} if _nxt else
                     ({"title": _last["title"], "days": _last["days"]} if _last else None))}


def auto_plan(force: bool = False) -> dict:
    """Selbst-aktualisierender Plan (Auto-Regelkreis). Einmal pro ISO-Woche:
    generiert die kommenden 7 Tage und wendet sie auf FREIE Tage an – NICHT-destruktiv:
    manuelle, 🔒- und erledigte Einheiten bleiben unangetastet (ersetzt nur eigene
    auto-Einheiten). Realign-Vorschläge werden nur GEZÄHLT (opinionierter Eingriff →
    Nutzer bestätigt über ♻). Steuerbar über Setting `auto_plan_mode` (on/off)."""
    if get_setting("auto_plan_mode", "on") == "off":
        return {"ran": False, "reason": "auto_plan ist aus"}
    today = date.today()
    iso = today.isocalendar()
    wk = f"{iso[0]}-W{iso[1]:02d}"
    if not force and get_setting("last_auto_plan_week") == wk:
        return {"ran": False, "reason": "diese Woche bereits geplant", "week": wk}

    gen = generate_week(today.isoformat(), 7)
    for rid in (gen.get("replaceable") or []):
        try:
            delete_planned(rid)
        except Exception:
            pass
    added = 0; created_ids = []
    for it in gen.get("proposals", []):
        s = dict(it.get("suggestion") or {})
        if not s:
            continue
        s["date"] = it["date"]; s["auto"] = 1
        if it.get("reason"):
            s["plan_reason"] = it["reason"]
        try:
            pid = add_planned(s); created_ids.append(pid); added += 1
        except Exception:
            pass

    ra = realign_from(today.isoformat())
    set_setting("last_auto_plan_week", wk)
    set_setting("auto_plan_pending",
                {"generated": added, "created_ids": created_ids,
                 "realign": len(ra.get("proposals", [])),
                 "deload": bool(gen.get("deload")), "ts": today.isoformat()})
    return {"ran": True, "week": wk, "generated": added,
            "realign": len(ra.get("proposals", [])), "deload": bool(gen.get("deload")),
            "factor": gen.get("factor"), "phase": gen.get("phase")}


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        print(json.dumps(suggest_workout(sys.argv[1]), indent=2, ensure_ascii=False))
    else:
        t = (date.today() + timedelta(days=1)).isoformat()
        print(json.dumps(suggest_workout(t), indent=2, ensure_ascii=False))
