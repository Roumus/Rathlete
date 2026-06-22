"""
metrics.py – Trainingslast & Form-Berechnung

Last pro Aktivität (Priorität):
  1. TSS aus Garmin (falls vorhanden)
  2. Power-TSS (Rad, falls avg_power + FTP):  h * (P/FTP)^2 * 100
  3. hrTSS (falls avg_hr):                    h * (HR/LTHR)^2 * 100
  4. Fallback ohne HR:                        40 Punkte/Stunde

Form (TrainingPeaks-Modell):
  CTL (Fitness)  = exp. gleitender Schnitt der Tageslast, Zeitkonstante 42 Tage
  ATL (Ermüdung) = dito, 7 Tage
  TSB (Form)     = CTL(gestern) - ATL(gestern)
"""

from datetime import date, timedelta, datetime
from database import get_connection, get_setting, set_setting

# Defaults – werden von athlete_settings überschrieben
DEFAULTS = {
    "max_hr":     200,    # [geschätzt aus Strava-Zonen, Z5 ab 191]
    "lthr":       175,    # Laktatschwelle ≈ Z4-Untergrenze (Strava)
    "resting_hr": 50,     # bis Garmin-RHR-Daten vorliegen
    "ftp":        234,    # aus Strava (manuell gesetzt)
    "weight_kg":  84,
}


def setting(key):
    return get_setting(key, DEFAULTS.get(key))


# HF-Zonen: 4 Obergrenzen (Z1/Z2, Z2/Z3, Z3/Z4, Z4/Z5) in Prozent. Z1-Untergrenze = 0
# (damit sehr niedrige HF immer in Z1 fällt), Z5 nach oben offen.
HR_ZONE_PCTS_DEFAULT = [60, 70, 80, 90]


def compute_hr_zones(method, max_hr, rhr, pcts=None):
    """5 HF-Zonen [lo,hi] aus max_hr ableiten.
    method='max' → Prozent der maximalen HF (HFmax).
    method='hrr' → Karvonen: rhr + p·(HFmax−rhr) – bezieht den Ruhepuls ein,
                   schiebt die Zonen-Grenzen realistisch nach oben.
    pcts = 4 Grenzwerte (in %). Gibt None zurück, wenn HFmax fehlt."""
    pcts = pcts or HR_ZONE_PCTS_DEFAULT
    try:
        max_hr = int(max_hr or 0); rhr = int(rhr or 0)
    except (TypeError, ValueError):
        return None
    if max_hr <= 0 or len(pcts) < 4:
        return None

    def edge(p):
        frac = float(p) / 100.0
        if method == "hrr" and rhr > 0:
            return round(rhr + frac * (max_hr - rhr))
        return round(frac * max_hr)

    b = [edge(p) for p in pcts[:4]]
    return [[0, b[0] - 1], [b[0], b[1] - 1], [b[1], b[2] - 1], [b[2], b[3] - 1], [b[3], None]]


def apply_hr_zone_mode():
    """Modus 'percent': hr_zones aus max_hr/Ruhepuls/Methode/Prozenten NEU berechnen
    und speichern. Modus 'fixed': manuell gesetzte hr_zones unverändert lassen.
    Gibt die aktuell gültigen Zonen zurück."""
    mode = get_setting("hr_zone_mode", "fixed")
    if mode != "percent":
        return get_setting("hr_zones")
    method = get_setting("hr_zone_method", "max")
    pcts = get_setting("hr_zone_pcts", HR_ZONE_PCTS_DEFAULT)
    z = compute_hr_zones(method, setting("max_hr"), setting("resting_hr"), pcts)
    if z:
        set_setting("hr_zones", z)
    return z or get_setting("hr_zones")


def seed_settings():
    """Einmalig: Strava-Zonen & Athleten-Werte in die DB schreiben."""
    for k, v in DEFAULTS.items():
        if get_setting(k) is None:
            set_setting(k, v)
    if get_setting("hr_zones") is None:
        set_setting("hr_zones", [[0, 127], [128, 159], [160, 174], [175, 190], [191, None]])
    # Zonen-Methodik (Default: bestehende Fixwerte beibehalten, bis bewusst umgestellt)
    if get_setting("hr_zone_mode") is None:
        set_setting("hr_zone_mode", "fixed")
    if get_setting("hr_zone_method") is None:
        set_setting("hr_zone_method", "max")
    if get_setting("hr_zone_pcts") is None:
        set_setting("hr_zone_pcts", HR_ZONE_PCTS_DEFAULT)
    if get_setting("auto_plan_mode") is None:
        set_setting("auto_plan_mode", "on")
    print("✓ Athleten-Einstellungen initialisiert")


def activity_load(a: dict) -> float:
    """Trainingslast (TSS-Äquivalent) einer Aktivität."""
    hours = (a.get("duration_sec") or 0) / 3600.0
    if hours <= 0:
        return 0.0

    if a.get("tss"):
        return float(a["tss"])

    ftp = setting("ftp")
    if a.get("avg_power_w") and ftp and a.get("sport_type") in ("Ride", "Virtual Ride"):
        intensity = a["avg_power_w"] / ftp
        return round(hours * intensity ** 2 * 100, 1)

    lthr = setting("lthr")
    if a.get("avg_hr") and lthr:
        intensity = a["avg_hr"] / lthr
        return round(hours * intensity ** 2 * 100, 1)

    return round(hours * 40, 1)  # konservativer Fallback (z.B. Kraft ohne HR)


def daily_loads() -> dict:
    """Summierte Last pro Tag: {date: load}."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT sport_type, start_date, duration_sec, avg_hr, avg_power_w, tss FROM activities"
    ).fetchall()
    conn.close()

    loads = {}
    for r in rows:
        d = (r["start_date"] or "")[:10]
        if not d:
            continue
        loads[d] = loads.get(d, 0.0) + activity_load(dict(r))
    return loads


def compute_fitness() -> list:
    """Tägliche CTL/ATL/TSB-Zeitreihe vom ersten Training bis heute."""
    loads = daily_loads()
    if not loads:
        return []

    start = datetime.strptime(min(loads), "%Y-%m-%d").date()
    today = date.today()

    series, ctl, atl = [], 0.0, 0.0
    d = start
    while d <= today:
        load = loads.get(d.isoformat(), 0.0)
        tsb  = round(ctl - atl, 1)          # Form basiert auf gestern
        ctl += (load - ctl) / 42.0
        atl += (load - atl) / 7.0
        series.append({
            "date": d.isoformat(),
            "load": round(load, 1),
            "ctl":  round(ctl, 1),
            "atl":  round(atl, 1),
            "tsb":  tsb,
        })
        d += timedelta(days=1)
    return series


def current_form() -> dict:
    series = compute_fitness()
    return series[-1] if series else {}


def acwr() -> dict:
    """Acute:Chronic Workload Ratio – akute 7-Tage- zur chronischen 28-Tage-Last
    (auf Wochenbasis normiert). >1,3 erhöht, >1,5 deutliches Verletzungsrisiko."""
    loads = daily_loads()
    today = date.today()

    def wsum(days):
        return sum(loads.get((today - timedelta(days=i)).isoformat(), 0.0) for i in range(days))

    acute = wsum(7)
    chronic_weekly = wsum(28) / 4.0
    ratio = round(acute / chronic_weekly, 2) if chronic_weekly > 0 else None
    return {"acute": round(acute), "chronic_weekly": round(chronic_weekly), "acwr": ratio}


def readiness() -> dict:
    """
    Einfache Trainingsbereitschaft aus TSB + Wellness der letzten Nacht.
    Ampel: green / yellow / red mit Begründungen.
    """
    form = current_form()
    conn = get_connection()
    w = conn.execute(
        "SELECT * FROM daily_metrics ORDER BY date DESC LIMIT 1"
    ).fetchone()
    hrv_base = conn.execute(
        "SELECT AVG(hrv_rmssd) FROM daily_metrics WHERE hrv_rmssd IS NOT NULL AND date >= date('now','-30 days')"
    ).fetchone()[0]
    conn.close()

    flags, score = [], 0
    tsb = form.get("tsb")
    if tsb is not None:
        if tsb < -25:
            flags.append(f"TSB {tsb}: deutliche Ermüdung"); score += 2
        elif tsb < -10:
            flags.append(f"TSB {tsb}: produktives Training, aber müde"); score += 1
        elif tsb > 15:
            flags.append(f"TSB {tsb}: sehr frisch (Detraining-Risiko bei Dauerzustand)")

    if w:
        w = dict(w)
        if w.get("hrv_rmssd") and hrv_base and w["hrv_rmssd"] < 0.85 * hrv_base:
            flags.append(f"HRV {w['hrv_rmssd']}ms deutlich unter Baseline ({round(hrv_base)}ms)"); score += 2
        if w.get("hrv_status") in ("UNBALANCED", "LOW"):
            flags.append(f"HRV-Status: {w['hrv_status']}"); score += 1
        if w.get("sleep_hours") and w["sleep_hours"] < 6:
            flags.append(f"Nur {w['sleep_hours']}h Schlaf"); score += 1
        if w.get("body_battery") and w["body_battery"] < 40:
            flags.append(f"Body Battery {w['body_battery']}"); score += 1
        # Garmin Training Readiness (validierter Tages-Score)
        tr = w.get("training_readiness")
        if tr is not None:
            if tr < 40:
                flags.append(f"Garmin Training Readiness {tr}/100 (niedrig)"); score += 2
            elif tr < 60:
                flags.append(f"Garmin Training Readiness {tr}/100 (mäßig)"); score += 1
        rec = w.get("recovery_min")
        if rec and rec >= 720:  # >= 12 h Resterholung
            flags.append(f"Garmin Recovery: noch {round(rec/60)} h"); score += 1
        if w.get("training_status"):
            flags.append(f"Garmin Status: {w['training_status']}")

    # Morgen-Check (subjektiv) einbeziehen
    mc = None
    try:
        from database import get_morning
        from datetime import date as _date
        mc = get_morning(_date.today().isoformat())
        if mc:
            if (mc.get("soreness_legs") or 0) >= 4:
                flags.append(f"Beine wund ({mc['soreness_legs']}/5)"); score += 2
            if (mc.get("soreness_upper") or 0) >= 4:
                flags.append(f"Oberkörper wund ({mc['soreness_upper']}/5)"); score += 1
            if mc.get("sleep_quality") and mc["sleep_quality"] <= 2:
                flags.append(f"Schlafqualität {mc['sleep_quality']}/5"); score += 1
            if mc.get("motivation") and mc["motivation"] <= 2:
                flags.append(f"Motivation niedrig ({mc['motivation']}/5)"); score += 1
            if (mc.get("stress") or 0) >= 4:
                flags.append(f"Hoher Stress ({mc['stress']}/5)"); score += 1
    except Exception:
        pass

    level = "green" if score == 0 else ("yellow" if score <= 2 else "red")
    advice = {
        "green":  "Voll belastbar – Qualitätseinheit möglich.",
        "yellow": "Moderat trainieren, Intensität reduzieren.",
        "red":    "Regeneration priorisieren – lockere Einheit oder Pause.",
    }[level]

    return {"level": level, "score": score, "flags": flags, "advice": advice,
            "form": form, "wellness": dict(w) if w else {}, "morning": mc}


if __name__ == "__main__":
    seed_settings()
    f = current_form()
    print(f"CTL {f.get('ctl')} | ATL {f.get('atl')} | TSB {f.get('tsb')}")
    r = readiness()
    print(f"Readiness: {r['level']} – {r['advice']}")
    for fl in r["flags"]:
        print("  •", fl)
