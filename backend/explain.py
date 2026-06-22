# -*- coding: utf-8 -*-
"""
explain.py – Kontextuelle Erklärungen für jedes Dashboard-Element.

Erzeugt aus den AKTUELLEN Werten des Athleten verständliche Deutungen,
die die Werte zueinander in Beziehung setzen (z.B. TSB im Licht von HRV).
Wird vom Endpunkt /api/explain ausgegeben; das Dashboard zeigt sie per ⓘ.
"""

from datetime import date, datetime, timedelta
from database import get_connection, get_setting
from metrics import current_form, readiness, compute_fitness


def _hrv_baseline():
    conn = get_connection()
    base = conn.execute(
        "SELECT AVG(hrv_rmssd) FROM daily_metrics WHERE hrv_rmssd IS NOT NULL AND date >= date('now','-30 days')"
    ).fetchone()[0]
    last = conn.execute(
        "SELECT hrv_rmssd, resting_hr, sleep_hours, body_battery, hrv_status FROM daily_metrics ORDER BY date DESC LIMIT 1"
    ).fetchone()
    conn.close()
    return (round(base) if base else None), (dict(last) if last else {})


def _ctl_change(series, days=7):
    if len(series) <= days:
        return None
    return round(series[-1]["ctl"] - series[-1-days]["ctl"], 1)


def build_explanations() -> dict:
    form = current_form()
    r = readiness()
    series = compute_fitness()
    base, last = _hrv_baseline()
    ctl = form.get("ctl"); atl = form.get("atl"); tsb = form.get("tsb")
    ramp = _ctl_change(series, 7)

    E = {}

    # ── TSB / Form ──
    if tsb is None:
        tsb_txt = "Noch keine Formdaten."
    else:
        if tsb < -25: band = "stark ermüdet – Übertrainingsgefahr, wenn das anhält"
        elif tsb < -10: band = "produktiv belastet – du baust Form auf, bist aber müde"
        elif tsb <= 5: band = "neutral/renntauglich"
        elif tsb <= 15: band = "frisch – gut für Wettkämpfe"
        else: band = "sehr frisch – bei Dauerzustand drohst du Form zu verlieren (Detraining)"
        tsb_txt = (f"Dein TSB liegt bei {tsb} ({band}). "
                   f"TSB = Fitness (CTL {ctl}) minus Ermüdung (ATL {atl}). "
                   f"Negativ heißt: du trainierst härter als dein Schnitt – das ist gewollt im Aufbau, "
                   f"aber vor Wettkämpfen willst du TSB Richtung +5 bis +15 bringen.")
        if base and last.get("hrv_rmssd"):
            if tsb < -10 and last["hrv_rmssd"] < 0.9 * base:
                tsb_txt += (f" ⚠ Achtung: TSB zeigt Ermüdung UND deine HRV ({last['hrv_rmssd']}ms) liegt unter "
                            f"Baseline ({base}ms) – das bestätigt echten Erholungsbedarf, nicht nur Trainingsmüdigkeit.")
            elif tsb < -10 and last["hrv_rmssd"] >= base:
                tsb_txt += (f" Gute Nachricht: Trotz negativem TSB ist deine HRV ({last['hrv_rmssd']}ms) auf/über "
                            f"Baseline ({base}ms) – dein Körper verkraftet die Last gut, du kannst weiter aufbauen.")
    E["tsb"] = {"title": "TSB · Form", "text": tsb_txt}

    # ── CTL / Fitness ──
    ctl_txt = (f"CTL {ctl} ist dein 42-Tage-Schnitt der Trainingslast – deine 'Fitness'. "
               f"Je höher, desto mehr Belastung verträgst du.")
    if ramp is not None:
        if ramp > 8: ctl_txt += f" Sie ist in 7 Tagen um {ramp} gestiegen – das ist ein schneller Aufbau (>8/Woche erhöht das Verletzungsrisiko)."
        elif ramp > 0: ctl_txt += f" +{ramp} in 7 Tagen – gesunder, nachhaltiger Aufbau."
        elif ramp < 0: ctl_txt += f" {ramp} in 7 Tagen – du verlierst gerade Fitness (Taper, Pause oder Datenlücke)."
    E["ctl"] = {"title": "CTL · Fitness", "text": ctl_txt}

    # ── ATL / Ermüdung ──
    E["atl"] = {"title": "ATL · Ermüdung", "text":
        f"ATL {atl} ist dein 7-Tage-Schnitt der Last – die akute Ermüdung. "
        f"Liegt ATL deutlich über CTL ({ctl}), häufst du schneller Müdigkeit an, als deine Fitness wächst. "
        f"Kurzfristig okay (Belastungsblock), über Wochen riskant."}

    # ── Readiness ──
    rdy_txt = {"green": "Voll belastbar – Qualitätseinheit möglich.",
               "yellow": "Eingeschränkt – Intensität reduzieren.",
               "red": "Erholung priorisieren."}.get(r["level"], "")
    rdy_txt = (f"Readiness ist {r['level'].upper()}: {rdy_txt} "
               f"Sie kombiniert TSB mit deiner letzten Nacht (HRV, Schlaf, Body Battery, Ruhepuls). "
               + (("Auslöser: " + "; ".join(r["flags"])) if r.get("flags") else "Aktuell keine Warnsignale."))
    E["readiness"] = {"title": "Readiness", "text": rdy_txt}

    # ── HRV ──
    if last.get("hrv_rmssd") and base:
        pct = round(100 * last["hrv_rmssd"] / base)
        if pct < 85: hrv_band = "deutlich unter Baseline – Zeichen für Stress/unvollständige Erholung"
        elif pct < 95: hrv_band = "leicht unter Baseline"
        elif pct <= 110: hrv_band = "im Normbereich"
        else: hrv_band = "über Baseline – gut erholt"
        hrv_txt = (f"HRV letzte Nacht: {last['hrv_rmssd']}ms = {pct}% deiner 30-Tage-Baseline ({base}ms) → {hrv_band}. "
                   f"HRV misst die Aktivität deines Erholungsnervensystems. Einzelwerte schwanken – der Trend über "
                   f"3-7 Tage zählt mehr als ein Tag. Niedrige HRV + hoher Ruhepuls ({last.get('resting_hr','?')}) "
                   f"zusammen sind ein klares Stoppsignal.")
    else:
        hrv_txt = "Noch keine HRV-Baseline (mind. einige Garmin-Nächte nötig)."
    E["hrv"] = {"title": "HRV", "text": hrv_txt}

    # ── Schlaf ──
    sl = last.get("sleep_hours")
    E["sleep"] = {"title": "Schlaf", "text":
        (f"Letzte Nacht {sl}h. " if sl else "") +
        "Schlaf ist dein stärkster Erholungshebel – unter ~6h sinkt die Anpassung an Training messbar und "
        "die HRV folgt meist am nächsten Tag nach unten. Vor harten Einheiten oder Wettkämpfen sind 7-9h ideal."}

    # ── Body Battery ──
    bb = last.get("body_battery")
    E["body_battery"] = {"title": "Body Battery", "text":
        (f"Aktuell {bb}/100. " if bb is not None else "") +
        "Garmins Schätzung deiner Energiereserve aus HRV, Stress und Aktivität. Startest du den Tag unter ~40, "
        "ist dein Akku nicht aufgeladen – Indiz, eine harte Einheit zu verschieben."}

    # ── Ruhepuls ──
    E["resting_hr"] = {"title": "Ruhepuls", "text":
        (f"Aktuell {last.get('resting_hr')} bpm. " if last.get("resting_hr") else "") +
        "Ein über mehrere Tage erhöhter Ruhepuls (>5-7 bpm über deinem Normalwert) deutet auf Ermüdung, "
        "beginnende Erkältung oder Stress – oft bevor du dich subjektiv schlecht fühlst."}

    # ── Wochenreport ──
    E["weekly"] = {"title": "Wochenreport", "text":
        "Vergleicht Umfang und Last dieser Woche mit der Vorwoche. Sprünge >30% bei der Last sind ein Risiko – "
        "Faustregel ist ein Aufbau um max. ~10%/Woche, dann eine Entlastungswoche. Die Aufschlüsselung nach Sportart "
        "zeigt, ob deine parallelen Spuren (Lauf/Kraft/Hyrox) im gewünschten Verhältnis stehen."}

    # ── Fitness-Chart ──
    E["fitness"] = {"title": "Fitness-Verlauf", "text":
        "Die blaue CTL-Linie ist deine Fitness (steigt langsam), Lila ATL die Ermüdung (reagiert schnell), "
        "Grün TSB die Form. Im Idealfall steigt CTL über Monate stetig, ATL pendelt darum, und vor A-Wettkämpfen "
        "lässt du ATL fallen, damit TSB ins Positive steigt (Taper). Die Balken sind die Tageslast."}

    # ── Ziele ──
    E["goals"] = {"title": "Ziele & Prioritäten", "text":
        "A/B/C zeigt die Priorität: A-Wettkämpfe bestimmen die Periodisierung, B/C werden untergeordnet trainiert. "
        "'Einheiten diese Woche' zählt, wie viel du aktiv auf jedes Ziel hin tust – auch wenn eine Einheit (z.B. "
        "schwere Kraft) mehreren Zielen gleichzeitig dient."}

    return E


if __name__ == "__main__":
    import json
    print(json.dumps(build_explanations(), indent=2, ensure_ascii=False))
