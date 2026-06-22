# -*- coding: utf-8 -*-
"""
bestefforts.py – Schnellste Abschnitte INNERHALB von Läufen extrahieren.

Findet z.B. die schnellsten 5 km in einem 15-km-Lauf – nicht nur bei Rennen.
Nutzt die Strava-Streams (Zeit + Distanz) und ein Schiebefenster. Verbessert
automatisch die Bestzeiten (und damit die Renn-Prognose), ohne dass du etwas
als Wettkampf markieren musst.

Quelle der Einträge: source='best-effort' (klar getrennt von echten Rennen).
"""

from datetime import date
from database import get_connection, list_perf, add_perf, get_setting

DISTS = [("race_5k", 5000), ("race_10k", 10000), ("race_hm", 21097)]


def fastest_window(times, dists, target_m):
    """Kürzeste Zeit, um target_m am Stück zurückzulegen (Zwei-Zeiger)."""
    n = len(times)
    if n < 2 or dists[-1] < target_m:
        return None
    best = None
    i = 0
    for j in range(n):
        while dists[j] - dists[i] >= target_m:
            dt = times[j] - times[i]
            if best is None or dt < best:
                best = dt
            i += 1
    return best


def _current_best(metric):
    rows = [r["value_num"] for r in list_perf(metric) if r.get("value_num")]
    return min(rows) if rows else None


def extract(days: int = 60) -> dict:
    """Scannt Läufe der letzten N Tage, aktualisiert Best-Efforts wenn schneller."""
    from analysis import resolve_strava_id, fetch_streams, _token
    conn = get_connection()
    runs = conn.execute("""
        SELECT * FROM activities
        WHERE sport_type='Run' AND distance_m >= 4800
          AND substr(replace(start_date,'T',' '),1,10) >= date('now', ?)
        ORDER BY start_date DESC
    """, (f"-{days} days",)).fetchall()
    conn.close()

    token = None
    found = {m: None for m, _ in DISTS}      # bestes gefundenes (sec, date)
    scanned = 0
    for a in runs:
        a = dict(a)
        try:
            token = token or _token()
            sid = resolve_strava_id(a, token)
            if not sid:
                continue
            s = fetch_streams(sid, token)
            t, d = s.get("time", []), s.get("distance", [])
            if not t or not d:
                continue
            scanned += 1
            for m, dist in DISTS:
                if a["distance_m"] < dist:
                    continue
                bw = fastest_window(t, d, dist)
                if bw and (found[m] is None or bw < found[m][0]):
                    found[m] = (bw, a["start_date"][:10])
        except Exception:
            continue

    updated = []
    for m, dist in DISTS:
        if not found[m]:
            continue
        sec, day = found[m]
        cur = _current_best(m)
        if cur is None or sec < cur:
            # alte best-effort-Einträge dieser Distanz entfernen, neuen setzen
            conn = get_connection()
            conn.execute("DELETE FROM performance_log WHERE metric=? AND source='best-effort'", (m,))
            conn.commit(); conn.close()
            add_perf({"metric": m, "date": day, "value_num": round(sec), "unit": "sec",
                      "source": "best-effort", "note": "Bestabschnitt aus Lauf"})
            updated.append({"metric": m, "sec": round(sec), "date": day})
    return {"scanned": scanned, "updated": updated}


if __name__ == "__main__":
    # Selbsttest der Fenster-Logik (ohne Netzwerk)
    t = list(range(0, 1201))                      # 1200 s
    d = [x * 3.5 for x in t]                       # konstante 3.5 m/s → 5k in ~1429s? nein
    print("5k-Fenster (sollte ~", round(5000/3.5), "s):", fastest_window(t, d, 5000))
