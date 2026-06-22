# -*- coding: utf-8 -*-
"""
performance.py – Leistungskennwerte: VO2max, Wettkampfzeiten, Gewicht.

- Auto-Erfassung von Wettkämpfen aus den importierten Aktivitäten
  (Strava-Rennen via workout_type==1, Hyrox/CrossFit nach Sportart).
- VO2max kommt aus dem Garmin-Import (garmin_import schreibt direkt in performance_log).
- Alles manuell editierbar/löschbar; Soft-Delete erlaubt 'zurücksetzen auf vorherigen Wert'.

Werte:
  vo2max        ml/kg/min   (Zahl)
  weight        kg          (Zahl)
  race_5k/10k/race_hm/race_marathon   Sekunden (Zeit)
  hyrox         Sekunden + Division im value_text
"""

import json
from database import get_connection, add_perf, perf_exists, list_perf

# Distanz-Fenster (Meter) → Renn-Metrik
RACE_BUCKETS = [
    ("race_5k",       4600, 5400),
    ("race_10k",      9200, 10800),
    ("race_hm",      20000, 22000),
    ("race_marathon",41000, 43500),
]

METRIC_LABEL = {
    "vo2max": "VO2max", "weight": "Gewicht",
    "race_5k": "5 km", "race_10k": "10 km", "race_hm": "Halbmarathon",
    "race_marathon": "Marathon", "hyrox": "Hyrox",
}
TIME_METRICS = {"race_5k", "race_10k", "race_hm", "race_marathon", "hyrox"}


def fmt_time(sec) -> str:
    if sec is None: return "–"
    sec = int(sec); h = sec // 3600; m = (sec % 3600) // 60; s = sec % 60
    return (f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}")


def parse_time(txt: str):
    """'1:50:00' oder '21:30' → Sekunden."""
    parts = [int(x) for x in str(txt).strip().split(":")]
    if len(parts) == 3: return parts[0]*3600 + parts[1]*60 + parts[2]
    if len(parts) == 2: return parts[0]*60 + parts[1]
    return int(parts[0])


def autocapture() -> dict:
    """Scannt Aktivitäten und legt fehlende Wettkampf-Ergebnisse an. Idempotent."""
    conn = get_connection()
    acts = conn.execute("SELECT * FROM activities ORDER BY start_date").fetchall()
    conn.close()

    new = 0
    for a in acts:
        a = dict(a)
        aid = a["id"]; sport = a.get("sport_type"); dur = a.get("duration_sec") or 0
        dist = a.get("distance_m") or 0
        is_race = False
        try:
            raw = json.loads(a.get("raw_json") or "{}")
            is_race = raw.get("workout_type") == 1  # Strava: 1 = Race (Run)
        except Exception:
            raw = {}

        # 1) Lauf-Rennen nach Distanz einordnen
        if sport == "Run" and is_race and dur > 0:
            for metric, lo, hi in RACE_BUCKETS:
                if lo <= dist <= hi and not perf_exists(metric, aid):
                    add_perf({"metric": metric, "date": (a.get("start_date") or "")[:10],
                              "value_num": dur, "unit": "sec", "source": "auto",
                              "activity_id": aid, "note": a.get("name")})
                    new += 1
                    break

        # 2) Hyrox-WETTKAMPF (nur echte Wettkämpfe, kein Training!):
        #    Renn-Tag (workout_type==1) ODER eindeutiges Wettkampf-Stichwort.
        #    "hyrox" allein zählt NICHT (steht auch in Trainingsnamen wie "Hyrox Metcon").
        name_l = (a.get("name") or "").lower()
        kw = ("deadly dozen", "wettkampf", "competition", "rennen", "championship", " race")
        is_comp = is_race or any(k in name_l for k in kw) or name_l.strip().endswith("race")
        if (sport == "Hyrox" and dur > 1500 and not perf_exists("hyrox", aid) and is_comp):
            add_perf({"metric": "hyrox", "date": (a.get("start_date") or "")[:10],
                      "value_num": dur, "unit": "sec", "source": "auto",
                      "activity_id": aid, "value_text": "?",  # Division manuell ergänzen
                      "note": a.get("name")})
            new += 1
    return {"new_race_results": new}


def summary() -> dict:
    """Pro Metrik: aktueller Wert, Bestwert (bei Zeiten = schnellste), Verlauf."""
    from database import get_hyrox_sims
    # Hyrox-Wettkämpfe mit Stationen-Splits in denselben Verlauf einspeisen
    sim_rows = [{"id": "sim%s" % s["id"], "date": s.get("date"), "value_num": s.get("total_sec"),
                 "value_text": s.get("division"), "unit": "sec", "source": "hyrox-sim",
                 "deleted": 0, "note": s.get("note")} for s in get_hyrox_sims() if s.get("total_sec")]

    out = {}
    for metric in ["vo2max", "weight", "race_5k", "race_10k", "race_hm", "race_marathon", "hyrox"]:
        rows = list_perf(metric)
        if metric == "hyrox":
            rows = sorted(rows + sim_rows, key=lambda r: (r.get("date") or ""), reverse=True)
        if not rows:
            continue
        current = rows[0]  # neueste
        if metric in TIME_METRICS:
            best = min(rows, key=lambda r: r["value_num"] or 9e9)
        elif metric == "vo2max":
            best = max(rows, key=lambda r: r["value_num"] or 0)
        else:
            best = current
        out[metric] = {
            "label": METRIC_LABEL[metric], "is_time": metric in TIME_METRICS,
            "current": current, "best": best, "history": rows,
        }
    return out


if __name__ == "__main__":
    print(autocapture())
    s = summary()
    for m, v in s.items():
        cur = v["current"]; val = fmt_time(cur["value_num"]) if v["is_time"] else cur["value_num"]
        print(f"{v['label']:<14} aktuell {val} ({cur.get('date')}) | Einträge: {len(v['history'])}")
