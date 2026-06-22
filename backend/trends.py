# -*- coding: utf-8 -*-
"""
trends.py – Aerobe-Effizienz-Trend (Pace bei Herzfrequenz über Zeit).

Kernkennzahl für Ausdauer-Entwicklung: Läufst du bei GLEICHEM Puls schneller?
Effizienz-Faktor (EF) = Geschwindigkeit (m/s) / Ø-HF, skaliert ×100.
Steigt der EF über Wochen, verbessert sich deine aerobe Fitness – unabhängig
davon, ob du an einem Tag müde warst. Ergänzt das Einzel-Decoupling um einen
Langzeit-Trend.
"""

from datetime import date, datetime, timedelta
from database import get_connection


def aerobic_efficiency(days: int = 120, aerobic_only: bool = True) -> dict:
    """EF je Lauf + wöchentlicher Schnitt + Trend (erste vs. letzte 4 Wochen)."""
    conn = get_connection()
    rows = conn.execute("""
        SELECT substr(replace(start_date,'T',' '),1,10) AS d, distance_m, duration_sec, avg_hr, name
        FROM activities
        WHERE sport_type='Run' AND avg_hr > 0 AND distance_m > 2000 AND duration_sec > 0
          AND substr(replace(start_date,'T',' '),1,10) >= date('now', ?)
        ORDER BY d
    """, (f"-{days} days",)).fetchall()
    conn.close()

    pts = []
    for r in rows:
        speed = r["distance_m"] / r["duration_sec"]      # m/s
        hr = r["avg_hr"]
        if not hr:
            continue
        # aerobe Läufe: Ø-HF im unteren/mittleren Bereich (grob < 165) bevorzugen
        if aerobic_only and hr > 168:
            continue
        ef = round(speed / hr * 100, 2)
        pace = round(r["duration_sec"] / (r["distance_m"] / 1000))
        pts.append({"date": r["d"], "ef": ef, "pace_sec": pace, "hr": hr,
                    "km": round(r["distance_m"] / 1000, 1)})

    # Wochenmittel
    weekly = {}
    for p in pts:
        wk = _week_key(p["date"])
        weekly.setdefault(wk, []).append(p["ef"])
    weekly_series = [{"week": k, "ef": round(sum(v) / len(v), 2), "n": len(v)}
                     for k, v in sorted(weekly.items())]

    trend = None
    if len(pts) >= 6:
        first = [p["ef"] for p in pts[:max(3, len(pts)//4)]]
        last = [p["ef"] for p in pts[-max(3, len(pts)//4):]]
        a, b = sum(first)/len(first), sum(last)/len(last)
        trend = {"first": round(a, 2), "last": round(b, 2),
                 "change_pct": round((b/a - 1) * 100, 1) if a else None}

    return {"points": pts, "weekly": weekly_series, "trend": trend, "n": len(pts)}


def _week_key(d: str) -> str:
    dt = datetime.strptime(d, "%Y-%m-%d").date()
    monday = dt - timedelta(days=dt.weekday())
    return monday.isoformat()


if __name__ == "__main__":
    import json
    print(json.dumps(aerobic_efficiency(), indent=2, ensure_ascii=False)[:800])
