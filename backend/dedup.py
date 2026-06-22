"""
dedup.py – Einmalige Bereinigung von Strava/Garmin-Duplikaten.

Regel: Garmin ist Primärquelle. Strava-Aktivitäten, deren Zeitintervall
sich zu >50% mit einer Garmin-Aktivität überlappt, werden gelöscht.
(Deckt auch Garmin-MultiSport vs. mehrere Strava-Teilaktivitäten ab.)

VERWENDUNG:
    python dedup.py --dry-run   # Nur anzeigen, nichts löschen
    python dedup.py             # Löschen
"""

import argparse
from database import get_connection, _epoch, init_db


def find_strava_duplicates(conn):
    garmin = conn.execute(
        "SELECT id, start_date, duration_sec FROM activities WHERE source='garmin'"
    ).fetchall()
    strava = conn.execute(
        "SELECT id, name, sport_type, start_date, duration_sec FROM activities WHERE source='strava'"
    ).fetchall()

    g_intervals = []
    for g in garmin:
        try:
            s = _epoch(g["start_date"])
        except (ValueError, TypeError):
            continue
        g_intervals.append((s, s + int(g["duration_sec"] or 0), g["id"]))

    dups = []
    for a in strava:
        try:
            a_start = _epoch(a["start_date"])
        except (ValueError, TypeError):
            continue
        a_end = a_start + int(a["duration_sec"] or 0)
        for g_start, g_end, g_id in g_intervals:
            overlap = min(a_end, g_end) - max(a_start, g_start)
            shorter = max(1, min(a_end - a_start, g_end - g_start))
            if overlap > 0.5 * shorter:
                dups.append((a, g_id))
                break
    return dups


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    init_db()
    conn = get_connection()
    dups = find_strava_duplicates(conn)

    print(f"\n{len(dups)} Strava-Duplikate gefunden:\n")
    for a, g_id in dups:
        print(f"  {a['start_date'][:16]} | {a['sport_type']:<12} | "
              f"{(a['duration_sec'] or 0)//60:>4} min | {a['id']} ↔ {g_id}")

    if args.dry_run:
        print("\n(Dry-Run – nichts gelöscht)")
    elif dups:
        conn.executemany("DELETE FROM activities WHERE id = ?",
                         [(a["id"],) for a, _ in dups])
        conn.commit()
        print(f"\n✓ {len(dups)} Duplikate gelöscht")

    total = conn.execute("SELECT source, COUNT(*) FROM activities GROUP BY source").fetchall()
    print("Bestand:", [tuple(r) for r in total])
    conn.close()


if __name__ == "__main__":
    main()
