# -*- coding: utf-8 -*-
"""
matcher.py – Verknüpft geplante Einheiten automatisch mit absolvierten Aktivitäten.

Regel: eine geplante Trainingseinheit gilt als erledigt, wenn am selben Tag eine
Aktivität passender Sportart existiert. Setzt matched_activity_id + status='done'.
Wird nach dem Import aufgerufen (import_all.py) und ist auch per Endpoint auslösbar.
"""

from datetime import date, timedelta
from database import get_connection

# Welche Aktivitäts-Sportarten erfüllen eine geplante Sportart
SPORT_EQUIV = {
    "Run":      {"Run"},
    "Ride":     {"Ride"},
    "Swim":     {"Swim"},
    "Strength": {"Strength", "Hyrox"},
    "Hyrox":    {"Hyrox", "Strength"},
    "Mobility": {"Strength", "Mobility", "Yoga"},
}


def auto_match(days: int = 21) -> dict:
    """Geplante, noch nicht erledigte Einheiten der letzten N Tage mit Aktivitäten
    desselben Tages + passender Sportart verknüpfen."""
    conn = get_connection()
    today = date.today()
    start = (today - timedelta(days=days)).isoformat()
    end = today.isoformat()

    planned = conn.execute("""
        SELECT * FROM planned_workouts
        WHERE date BETWEEN ? AND ? AND event_type='training'
          AND (status IS NULL OR status != 'done') AND matched_activity_id IS NULL
        ORDER BY date""", (start, end)).fetchall()

    used = set(r[0] for r in conn.execute(
        "SELECT matched_activity_id FROM planned_workouts WHERE matched_activity_id IS NOT NULL").fetchall())

    matched = 0
    for p in planned:
        p = dict(p)
        equiv = SPORT_EQUIV.get(p["sport_type"], {p["sport_type"]})
        acts = conn.execute("""
            SELECT id, sport_type FROM activities
            WHERE substr(replace(start_date,'T',' '),1,10) = ?
            ORDER BY start_date""", (p["date"],)).fetchall()
        cand = next((a["id"] for a in acts
                     if a["sport_type"] in equiv and a["id"] not in used), None)
        if cand:
            conn.execute("UPDATE planned_workouts SET matched_activity_id=?, status='done' WHERE id=?",
                         (cand, p["id"]))
            used.add(cand)
            matched += 1

    conn.commit()
    conn.close()
    return {"matched": matched}


if __name__ == "__main__":
    print(auto_match())
