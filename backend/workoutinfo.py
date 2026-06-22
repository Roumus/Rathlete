# -*- coding: utf-8 -*-
"""
workoutinfo.py – Reichhaltige Aufbereitung einer geplanten Einheit für die
Detailansicht: strukturierte Segmente (Dauer/Pace/Wiederholungen/Pause),
Ziel, Nutzen, „worauf achten" – plus eine vereinfachte Strava-Notiz.

KEINE KI: deterministische Ableitung aus Fokus, Intensität, Sportart und der
strukturierten `steps_json`. Nutzt den Parser aus fitexport.py.
"""

import json
import re

# Nutzen je Fokus/Trainingstyp (Schlagwort-Match auf focus/title)
FOCUS_BENEFIT = {
    "schwelle":   ("Laktatschwelle anheben", "Mehr Tempo bei gleicher Ermüdung – dein Marathon-Tempo fühlt sich leichter an."),
    "vo2max":     ("Maximale Sauerstoffaufnahme", "Hebt das aerobe Dach – die Basis für schnelle Dauerläufe."),
    "grundlage":  ("Aerobe Basis & Fettstoffwechsel", "Baut Kapillaren/Mitochondrien – das Fundament für alles andere."),
    "spezifik":   ("Renntempo-Spezifik", "Koppelt Tempo an Renndauer – Wettkampfhärte."),
    "schärfe":    ("Schärfung", "Hält die Spritzigkeit bei reduziertem Umfang."),
    "taper":      ("Taper/Aktivierung", "Form herstellen ohne neue Ermüdung."),
    "erholung":   ("Regeneration", "Aktive Erholung fördert die Anpassung – heute kein Reiz nötig."),
    "kraft":      ("Kraft/Hyrox-Spezifik", "Stärkt die Stationen-Ökonomie und schützt vor Verletzung."),
}

INTENSITY_WATCH = {
    "easy":     "Wirklich locker laufen (Z1–Z2, ganze Sätze sprechbar). Zu schnell = verschenkte Erholung.",
    "moderate": "Kontrolliert bleiben, nicht in den roten Bereich rutschen.",
    "hard":     "Erste Wiederholung nicht zu schnell angehen – gleichmäßig bis zur letzten durchhalten.",
    "race":     "Renntempo-Disziplin: lieber leicht zurückhaltend starten und hinten steigern.",
    "rest":     "Ruhe ernst nehmen – Fitness entsteht in der Erholung.",
}


def _focus_key(row):
    txt = ((row.get("focus") or "") + " " + (row.get("title") or "")).lower()
    for k in FOCUS_BENEFIT:
        if k in txt:
            return k
    # Heuristik nach Sportart
    if (row.get("sport_type") or "").lower() in ("strength", "hyrox"):
        return "kraft"
    return "grundlage"


# Tokens, die einen Schritt als "strukturell" (Dauer/Distanz/Pace/Runden) ausweisen.
_STRUCT = re.compile(
    r"@|\d+\s*:\s*\d{2}|\d+\s*(?:min|sek|sec|s|h|km|m)\b|\d+\s*[x×]|[x×]\s*\d|\brunden?\b|\brounds?\b",
    re.I)


def _extract_note(desc):
    """Trennt Coaching-/Begründungs-Prosa (z. B. 'deine Schwäche', 'Aerobes Dach')
    als Notiz vom strukturellen Teil ab. Reine Prosa-Sätze am Ende -> Notiz."""
    desc = str(desc).strip()
    parts = re.split(r"(?<=[.!])\s+", desc)
    note = []
    while parts and not _STRUCT.search(parts[-1]):
        note.insert(0, parts.pop().strip().rstrip(".!"))
    struct = " ".join(parts).strip()
    return struct, " ".join(n for n in note if n).strip()


def parse_description(desc):
    """Freitext -> strukturierte Blöcke (Fallback, wenn keine steps_json vorhanden).
    Regeln:
    - Coaching-Prosa am Satzende ('… deine Schwäche.') wird als `note` abgetrennt,
      NICHT in einen Schritt geschrieben.
    - Führendes 'N Runden:' / 'N rounds' = EINE Runde, die ALLE '+'-Schritte umfasst
      (Stationen gehören in die Runde), letztes ' / X' = Rundenpause.
    - sonst: '+' trennt Blöcke, ' / ' trennt Arbeit/Pause, führendes 'Nx' = Wiederholung."""
    if not desc:
        return []
    struct, note = _extract_note(desc)
    struct = struct.rstrip(". ").strip()
    if not struct:
        return []
    # (1) Gruppierende Runde: "4 Runden: A + B + C / Pause"
    mlead = re.match(r"^\s*(\d+)\s*(?:runden?|rounds?)\b[:\.\s\-]*", struct, re.I)
    if mlead:
        rounds = int(mlead.group(1))
        body = struct[mlead.end():].strip()
        rest = ""
        if " / " in body:
            body, rest = body.rsplit(" / ", 1)
            body, rest = body.strip(), rest.strip()
        items = [s.strip() for s in body.split("+") if s.strip()]
        blk = {"rounds": rounds, "items": items, "rest": rest}
        if note:
            blk["note"] = note
        return [blk]
    # (2) Klassisch: ein Block je '+'-Segment
    blocks = []
    for seg in struct.split("+"):
        seg = seg.strip()
        if not seg:
            continue
        rest = ""
        if " / " in seg:
            work, rest = seg.split(" / ", 1)
            work, rest = work.strip(), rest.strip()
        else:
            work = seg
        m = re.match(r"(\d+)\s*[x×]\s*(.+)", work)
        if m:
            rounds, item = int(m.group(1)), m.group(2).strip()
        else:
            rounds, item = 1, work
        blocks.append({"rounds": rounds, "items": [item], "rest": rest})
    if note and blocks:
        blocks[-1]["note"] = note
    return blocks


def blocks_for(row):
    """Strukturierte Blöcke einer Einheit: steps_json bevorzugt, sonst aus der
    Beschreibung geparst. -> (blocks, from_description)."""
    raw = row.get("steps_json")
    if raw:
        try:
            b = json.loads(raw) if isinstance(raw, str) else raw
            if b:
                return b, False
        except Exception:
            pass
    return parse_description(row.get("description")), True


def segments(steps_json):
    """steps_json (oder Block-Liste) -> strukturierte Segmente mit lesbaren Labels."""
    try:
        from fitexport import parse_duration, parse_pace_target, parse_hr_target
        from fit_tool.profile.profile_type import WorkoutStepDuration as DUR
    except Exception:
        parse_duration = parse_pace_target = parse_hr_target = None
        DUR = None
    try:
        blocks = json.loads(steps_json) if isinstance(steps_json, str) else (steps_json or [])
    except Exception:
        blocks = []

    def label_for(text):
        dur_label = target_label = None
        if parse_duration:
            d = parse_duration(text)
            if d is not None and DUR is not None:
                if d[0] == DUR.TIME:
                    sec = d[1] // 1000
                    dur_label = f"{sec // 60}:{sec % 60:02d} min" if sec >= 60 else f"{sec}s"
                elif d[0] == DUR.DISTANCE:
                    m = d[1] / 100.0
                    dur_label = f"{m / 1000:.1f} km" if m >= 1000 else f"{int(m)} m"
            pace = parse_pace_target(text)
            if pace:
                # pace[0]=langsam (kleine m/s), pace[1]=schnell -> als schnell–langsam zeigen
                target_label = f"{_mps_to_pace(pace[1])}–{_mps_to_pace(pace[0])}/km"
            else:
                hr = parse_hr_target(text)
                if hr:
                    target_label = f"Z{hr[1]}" if hr[0] == "zone" else f"{hr[1]}–{hr[2]} bpm"
        return {"text": text, "duration": dur_label, "target": target_label}

    out = []
    for b in blocks:
        out.append({
            "rounds": int(b.get("rounds", 1) or 1),
            "rest": b.get("rest") or "",
            "note": b.get("note") or "",
            "items": [label_for(it) for it in (b.get("items") or [])],
        })
    return out


def _mps_to_pace(mmps):
    """mm/s (m/s*1000) -> 'm:ss' Pace pro km."""
    if not mmps:
        return "?"
    sec = round(1000.0 / (mmps / 1000.0))
    return f"{sec // 60}:{sec % 60:02d}"


def brief(row):
    """Ziel/Nutzen/worauf-achten + Strukturzusammenfassung."""
    fk = _focus_key(row)
    purpose, benefit = FOCUS_BENEFIT.get(fk, FOCUS_BENEFIT["grundlage"])
    watch = INTENSITY_WATCH.get((row.get("intensity") or "easy").lower(), "")
    blocks, from_desc = blocks_for(row)
    segs = segments(blocks)
    n_steps = sum(len(s["items"]) * s["rounds"] for s in segs)
    return {
        "purpose": purpose,
        "benefit": benefit,
        "watch": watch,
        "focus": row.get("focus"),
        "segments": segs,
        "n_segments": n_steps,
        "from_description": from_desc,
    }


def strava_note(row):
    """Kompakte, kopierbare Beschreibung für die Strava-Aktivität."""
    parts = [row.get("title") or "Training"]
    if row.get("duration_min"):
        parts[0] += f" · {row['duration_min']}min"
    segs = segments(blocks_for(row)[0])
    lines = []
    for s in segs:
        items = []
        for it in s["items"]:
            seg = it["text"]
            items.append(seg)
        body = " + ".join(items)
        if s["rounds"] > 1:
            body = f"{s['rounds']}× ({body})"
        if s["rest"]:
            body += f" / P {s['rest']}"
        lines.append(body)
    note = parts[0]
    if lines:
        note += "\n" + "\n".join(lines)
    fk = _focus_key(row)
    purpose = FOCUS_BENEFIT.get(fk, (None,))[0]
    if purpose:
        note += f"\nZiel: {purpose}"
    note += "\n— geplant mit Athlete.AI"
    return note
