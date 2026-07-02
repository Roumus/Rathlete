"""
analysis.py – Tiefenanalyse einzelner Einheiten + Wochenreport

Pro Lauf (aus Strava-Streams):
  - km-Splits & Pace-Zerfall (2. Hälfte vs. 1. Hälfte)
  - HF-Drift / Decoupling (Pace:HF-Verhältnis 1. vs. 2. Hälfte)
    > 5% = aerobe Basis fehlt für diese Dauer/Intensität
  - Zeit in HF-Zonen

Ergebnisse werden in activity_analysis gecacht.
"""

import json
import requests
from datetime import date, timedelta
from database import get_connection, get_setting, _epoch
from metrics import activity_load

STRAVA_API = "https://www.strava.com/api/v3"


def _token():
    from strava_import import refresh_access_token
    return refresh_access_token()


def resolve_strava_id(activity: dict, token: str = None):
    """Strava-ID einer Aktivität – direkt, via Twin-Spalte, oder per API-Match."""
    if activity["id"].startswith("strava_"):
        return activity["id"].replace("strava_", "")
    if activity.get("strava_twin_id"):
        return activity["strava_twin_id"].replace("strava_", "")

    # Per API nachschlagen (Garmin-Aktivität ohne gespeicherten Twin)
    token = token or _token()
    start = _epoch(activity["start_date"])
    resp = requests.get(f"{STRAVA_API}/athlete/activities",
                        headers={"Authorization": f"Bearer {token}"},
                        params={"after": start - 7200, "before": start + 7200, "per_page": 10})
    resp.raise_for_status()
    for cand in resp.json():
        c_start = _epoch(cand["start_date_local"][:19])
        if abs(c_start - start) < 120:
            sid = str(cand["id"])
            conn = get_connection()
            conn.execute("UPDATE activities SET strava_twin_id=? WHERE id=?",
                         (f"strava_{sid}", activity["id"]))
            conn.commit(); conn.close()
            return sid
    return None


def fetch_streams(strava_id: str, token: str = None) -> dict:
    token = token or _token()
    resp = requests.get(
        f"{STRAVA_API}/activities/{strava_id}/streams",
        headers={"Authorization": f"Bearer {token}"},
        params={"keys": "time,distance,heartrate,velocity_smooth,altitude,temp,latlng", "key_by_type": "true"})
    resp.raise_for_status()
    data = resp.json()
    return {k: v["data"] for k, v in data.items()}


def _zone_of(hr, zones):
    for i, (lo, hi) in enumerate(zones):
        if hr >= lo and (hi is None or hr <= hi):
            return i
    return len(zones) - 1


def analyze_streams(streams: dict) -> dict:
    t = streams.get("time", [])
    d = streams.get("distance", [])
    hr = streams.get("heartrate", [])
    alt = streams.get("altitude", [])
    temp = streams.get("temp", [])
    out = {}

    # Höhenprofil: auf ~120 Punkte ausgedünnt (Distanz in km, Höhe in m) + Auf/Abstieg
    if alt and d and d[-1] > 200 and len(alt) == len(d):
        n = len(alt); step = max(1, n // 120)
        idx = list(range(0, n, step))
        if idx[-1] != n - 1:
            idx.append(n - 1)
        out["elev_profile"] = [[round(d[i] / 1000, 3), round(alt[i], 1)] for i in idx]
        gain = sum(max(0, alt[i] - alt[i-1]) for i in range(1, n))
        loss = sum(max(0, alt[i-1] - alt[i]) for i in range(1, n))
        out["elev_gain_m"] = round(gain)
        out["elev_loss_m"] = round(loss)
        out["elev_min_m"] = round(min(alt))
        out["elev_max_m"] = round(max(alt))

    # Temperatur aus dem Geräte-Stream (Strava liefert °C)
    if temp:
        vals = [x for x in temp if x is not None]
        if vals:
            out["avg_temp_c"] = round(sum(vals) / len(vals), 1)
            out["temp_min_c"] = round(min(vals), 1)
            out["temp_max_c"] = round(max(vals), 1)

    # km-Splits
    if t and d and d[-1] > 800:
        splits, next_km, last_i = [], 1000, 0
        for i in range(len(d)):
            if d[i] >= next_km:
                seg_t = t[i] - t[last_i]
                seg_d = (d[i] - d[last_i]) / 1000
                splits.append(round(seg_t / seg_d))
                last_i, next_km = i, next_km + 1000
        out["km_splits_sec"] = splits

        # Pace-Zerfall: 2. Hälfte vs. 1. Hälfte (positiv = langsamer geworden)
        half_i = next(i for i in range(len(d)) if d[i] >= d[-1] / 2)
        pace1 = t[half_i] / (d[half_i] / 1000)
        pace2 = (t[-1] - t[half_i]) / ((d[-1] - d[half_i]) / 1000)
        out["pace_decay_pct"] = round((pace2 / pace1 - 1) * 100, 1)

        # Decoupling (Pace:HF): Effizienzverlust 2. Hälfte
        if hr and len(hr) == len(t):
            hr1 = sum(hr[:half_i]) / half_i
            hr2 = sum(hr[half_i:]) / (len(hr) - half_i)
            eff1 = (d[half_i] / t[half_i]) / hr1
            eff2 = ((d[-1] - d[half_i]) / (t[-1] - t[half_i])) / hr2
            out["decoupling_pct"] = round((1 - eff2 / eff1) * 100, 1)

    # Zeit in Zonen
    zones = get_setting("hr_zones")
    if hr and t and zones:
        zone_sec = [0] * len(zones)
        for i in range(1, len(hr)):
            dt = t[i] - t[i-1]
            if 0 < dt <= 30:
                zone_sec[_zone_of(hr[i], zones)] += dt
        total = sum(zone_sec) or 1
        out["zone_minutes"] = [round(s / 60, 1) for s in zone_sec]
        out["zone_pct"] = [round(100 * s / total) for s in zone_sec]

    # HF-Erholung: bestes 60s-Absinken (Erholungskapazität) + Sekunden über Z4
    if hr and t and len(hr) == len(t):
        best_drop = 0
        j = 0
        for i in range(len(t)):
            while t[i] - t[j] > 60:
                j += 1
            drop = hr[j] - hr[i]
            if drop > best_drop:
                best_drop = drop
        out["hrr60_best"] = best_drop  # bpm-Abfall in bestem 60s-Fenster
        zones = get_setting("hr_zones")
        if zones and len(zones) >= 4:
            z4_lo = zones[3][0]
            sec_high = sum((t[i] - t[i-1]) for i in range(1, len(hr))
                           if hr[i] >= z4_lo and 0 < t[i] - t[i-1] <= 30)
            out["sec_above_z4"] = int(sec_high)

    return out


def analyze_activity(activity_id: str, force: bool = False) -> dict:
    """Analyse einer Aktivität – aus Cache oder neu berechnet."""
    conn = get_connection()
    if not force:
        row = conn.execute("SELECT metrics_json FROM activity_analysis WHERE activity_id=?",
                           (activity_id,)).fetchone()
        if row:
            conn.close()
            return json.loads(row["metrics_json"])

    act = conn.execute("SELECT * FROM activities WHERE id=?", (activity_id,)).fetchone()
    conn.close()
    if not act:
        return {"error": "Aktivität nicht gefunden"}
    act = dict(act)

    result = {"activity_id": activity_id, "load": activity_load(act)}
    try:
        streams = None
        aid = str(act.get("id") or activity_id)
        src = (act.get("source") or "").lower()
        # 1) Garmin-Streams bevorzugen (dort liegen die meisten Einheiten)
        if src == "garmin" or aid.startswith("garmin_"):
            try:
                from garmin_import import fetch_garmin_streams
                gs = fetch_garmin_streams(aid.split("garmin_", 1)[-1])
                if gs and gs.get("heartrate") and any(x is not None for x in gs["heartrate"]):
                    streams = gs
                    result["source_streams"] = "garmin"
            except Exception:
                streams = None
        # 2) Fallback: Strava
        if streams is None:
            token = _token()
            sid = resolve_strava_id(act, token)
            if sid:
                streams = fetch_streams(sid, token)
                result["strava_id"] = sid
        if streams:
            result.update(analyze_streams(streams))
        else:
            result["note"] = "Keine Streams gefunden (weder Garmin noch Strava)"
    except Exception as e:
        result["error"] = f"Stream-Abruf fehlgeschlagen: {e}"

    if "error" not in result:
        conn = get_connection()
        conn.execute("INSERT OR REPLACE INTO activity_analysis (activity_id, metrics_json) VALUES (?,?)",
                     (activity_id, json.dumps(result)))
        # Temperatur in die Aktivität zurückschreiben (z.B. Strava ohne Summary-Temp)
        if result.get("avg_temp_c") is not None:
            conn.execute("UPDATE activities SET avg_temp_c=? WHERE id=? AND avg_temp_c IS NULL",
                         (result["avg_temp_c"], activity_id))
        conn.commit(); conn.close()
    return result


def weekly_report(offset: int = 0) -> dict:
    """Wochenreport (offset 0 = aktuelle Woche, 1 = letzte, ...). Mo-So."""
    today = date.today()
    monday = today - timedelta(days=today.weekday()) - timedelta(weeks=offset)
    sunday = monday + timedelta(days=6)
    prev_monday = monday - timedelta(weeks=1)

    conn = get_connection()

    def week_stats(start, end):
        acts = [dict(r) for r in conn.execute("""
            SELECT * FROM activities
            WHERE substr(replace(start_date,'T',' '),1,10) BETWEEN ? AND ?
            ORDER BY start_date""", (start.isoformat(), end.isoformat()))]
        by_sport = {}
        for a in acts:
            s = by_sport.setdefault(a["sport_type"], {"n": 0, "hours": 0.0, "km": 0.0, "load": 0.0})
            s["n"] += 1
            s["hours"] = round(s["hours"] + (a["duration_sec"] or 0) / 3600, 1)
            s["km"] = round(s["km"] + (a["distance_m"] or 0) / 1000, 1)
            s["load"] = round(s["load"] + activity_load(a), 0)
        return acts, by_sport

    acts, by_sport = week_stats(monday, sunday)
    _, prev_sport = week_stats(prev_monday, monday - timedelta(days=1))

    # Gecachte Analysen der Woche (Decoupling-Trend)
    analyses = []
    for a in acts:
        row = conn.execute("SELECT metrics_json FROM activity_analysis WHERE activity_id=?",
                           (a["id"],)).fetchone()
        if row:
            m = json.loads(row["metrics_json"])
            if "decoupling_pct" in m:
                analyses.append({"date": a["start_date"][:10], "name": a["name"],
                                 "decoupling_pct": m["decoupling_pct"],
                                 "pace_decay_pct": m.get("pace_decay_pct")})

    wellness = conn.execute("""
        SELECT AVG(hrv_rmssd) hrv, AVG(resting_hr) rhr, AVG(sleep_hours) sleep
        FROM daily_metrics WHERE date BETWEEN ? AND ?""",
        (monday.isoformat(), sunday.isoformat())).fetchone()
    conn.close()

    total = lambda d, k: round(sum(s[k] for s in d.values()), 1)
    return {
        "week": f"{monday.isoformat()} – {sunday.isoformat()}",
        "by_sport": by_sport,
        "totals": {"sessions": sum(s["n"] for s in by_sport.values()),
                   "hours": total(by_sport, "hours"), "km": total(by_sport, "km"),
                   "load": total(by_sport, "load")},
        "prev_totals": {"sessions": sum(s["n"] for s in prev_sport.values()),
                        "hours": total(prev_sport, "hours"), "km": total(prev_sport, "km"),
                        "load": total(prev_sport, "load")},
        "run_analyses": analyses,
        "wellness_avg": dict(wellness) if wellness else {},
    }


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        print(json.dumps(analyze_activity(sys.argv[1], force=True), indent=2, ensure_ascii=False))
    else:
        print(json.dumps(weekly_report(0), indent=2, ensure_ascii=False))
