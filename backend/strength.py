# -*- coding: utf-8 -*-
"""
strength.py – Krafttraining auf Übungsebene: e1RM, Progression, Volumen.

e1RM (geschätztes 1-RM) nach Epley:  1RM ≈ Gewicht * (1 + Wdh/30)
Damit lassen sich auch Mehrwiederholungssätze vergleichbar machen.
"""

from database import get_strength_sets, get_exercises


def e1rm(weight, reps) -> float:
    if not weight or not reps:
        return 0.0
    return round(weight * (1 + reps / 30.0), 1)


def seed_default_exercises():
    """Legt gängige Übungen an, falls die Tabelle leer ist."""
    from database import get_connection
    conn = get_connection()
    n = conn.execute("SELECT COUNT(*) FROM exercises").fetchone()[0]
    if n == 0:
        defaults = [
            ("Kniebeuge", "squat", "kg"), ("Frontkniebeuge", "squat", "kg"),
            ("Kreuzheben", "hinge", "kg"), ("Rumänisches Kreuzheben", "hinge", "kg"),
            ("Bankdrücken", "push", "kg"), ("Schulterdrücken", "push", "kg"),
            ("Klimmzug", "pull", "bw"), ("Langhantelrudern", "pull", "kg"),
            ("Ausfallschritte", "squat", "kg"), ("Hip Thrust", "hinge", "kg"),
            ("Wall Balls", "hyrox", "kg"), ("Sled Push", "hyrox", "kg"),
            ("Sled Pull", "hyrox", "kg"), ("Farmers Carry", "hyrox", "kg"),
            ("Sandbag Lunges", "hyrox", "kg"), ("Burpee Broad Jumps", "hyrox", "bw"),
            ("Plank", "core", "bw"),
        ]
        conn.executemany("INSERT INTO exercises (name,category,unit) VALUES (?,?,?)", defaults)
        conn.commit()
    conn.close()


def summary(days: int = 120) -> list:
    """Pro Übung: bester e1RM, letzter Top-Satz, Volumen, Trend."""
    sets = get_strength_sets(days=days)
    by_ex = {}
    for s in sets:
        if s.get("is_warmup"):
            continue
        by_ex.setdefault(s["exercise"], []).append(s)

    out = []
    for ex, rows in by_ex.items():
        rows.sort(key=lambda r: (r["date"] or "", r["id"]))
        best = max(rows, key=lambda r: e1rm(r["weight_kg"], r["reps"]))
        last_date = rows[-1]["date"]
        last_sets = [r for r in rows if r["date"] == last_date]
        last_top = max(last_sets, key=lambda r: e1rm(r["weight_kg"], r["reps"]))
        # Trend: bester e1RM letzte 30 Tage vs. davor
        from datetime import date, datetime, timedelta
        cutoff = (date.today() - timedelta(days=30)).isoformat()
        recent = [e1rm(r["weight_kg"], r["reps"]) for r in rows if (r["date"] or "") >= cutoff]
        older  = [e1rm(r["weight_kg"], r["reps"]) for r in rows if (r["date"] or "") < cutoff]
        trend = None
        if recent and older:
            trend = round(max(recent) - max(older), 1)
        vol = sum((r["weight_kg"] or 0) * (r["reps"] or 0) for r in last_sets)
        # Mini-Verlauf (bester e1RM je Trainingstag, letzte 12) für die Sparkline
        by_day = {}
        for r in rows:
            v = e1rm(r["weight_kg"], r["reps"]); dd = r["date"]
            if dd and v > by_day.get(dd, 0):
                by_day[dd] = v
        spark = [round(by_day[d], 1) for d in sorted(by_day)][-12:]
        out.append({
            "exercise": ex, "category": rows[0].get("category"), "unit": rows[0].get("unit"),
            "best_e1rm": e1rm(best["weight_kg"], best["reps"]),
            "best_text": f"{best['weight_kg']}kg × {best['reps']} ({(best['date'] or '')[:10]})",
            "last_date": last_date,
            "last_top": f"{last_top['weight_kg']}kg × {last_top['reps']}",
            "last_volume": round(vol),
            "trend_e1rm": trend, "n_sets": len(rows), "spark": spark,
        })
    out.sort(key=lambda x: x["best_e1rm"], reverse=True)
    return out


def progression(exercise_id: int, days: int = 365) -> list:
    """e1RM je Trainingstag für eine Übung (für den Verlaufschart)."""
    sets = get_strength_sets(days=days, exercise_id=exercise_id)
    by_day = {}
    for s in sets:
        if s.get("is_warmup"):
            continue
        v = e1rm(s["weight_kg"], s["reps"])
        d = s["date"]
        if d and v > by_day.get(d, 0):
            by_day[d] = v
    return [{"date": d, "e1rm": by_day[d]} for d in sorted(by_day)]


if __name__ == "__main__":
    seed_default_exercises()
    for r in summary():
        print(f"{r['exercise']:<22} best e1RM {r['best_e1rm']}kg | zuletzt {r['last_top']} | Trend {r['trend_e1rm']}")
