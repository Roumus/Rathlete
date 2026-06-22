"""
strava_import.py – Strava API Import
Holt Aktivitäten und speichert sie in der lokalen Datenbank.
"""

import os
import json
import argparse
import requests
from pathlib import Path
from datetime import datetime, timedelta
from dotenv import load_dotenv
from database import upsert_activity, log_import, init_db

import appdata
load_dotenv(appdata.ENV_PATH)   # zentrale .env im App-Daten-Ordner

STRAVA_TOKEN_URL = "https://www.strava.com/oauth/token"
STRAVA_API_BASE  = "https://www.strava.com/api/v3"


# ── Sport-Typ Mapping (Strava → einheitliche Bezeichnung) ────────────────────

SPORT_MAP = {
    "Run":           "Run",
    "TrailRun":      "Run",
    "VirtualRun":    "Run",
    "Ride":          "Ride",
    "VirtualRide":   "Ride",
    "GravelRide":    "Ride",
    "WeightTraining":"Strength",
    "Workout":       "Strength",
    "CrossFit":      "Hyrox",
    "Swim":          "Swim",
    "Walk":          "Walk",
    "Hike":          "Hike",
}


def refresh_access_token() -> str:
    """Holt einen neuen Access Token via Refresh Token."""
    client_id     = os.getenv("STRAVA_CLIENT_ID")
    client_secret = os.getenv("STRAVA_CLIENT_SECRET")
    refresh_token = os.getenv("STRAVA_REFRESH_TOKEN")

    if not all([client_id, client_secret, refresh_token]):
        raise ValueError(
            "Fehlende Strava Credentials in .env!\n"
            "Benötigt: STRAVA_CLIENT_ID, STRAVA_CLIENT_SECRET, STRAVA_REFRESH_TOKEN\n"
            "Führe zuerst strava_auth.py aus."
        )

    resp = requests.post(STRAVA_TOKEN_URL, data={
        "client_id":     client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "grant_type":    "refresh_token",
    })
    resp.raise_for_status()
    data = resp.json()

    # Refresh Token aktualisieren (kann sich ändern)
    new_refresh = data.get("refresh_token")
    if new_refresh and new_refresh != refresh_token:
        _update_env("STRAVA_REFRESH_TOKEN", new_refresh)
        print("  ↻ Refresh Token aktualisiert")

    return data["access_token"]


def _update_env(key: str, value: str):
    """Aktualisiert einen Wert in der .env Datei."""
    env_path = ".env"
    if not os.path.exists(env_path):
        with open(env_path, "w") as f:
            f.write(f"{key}={value}\n")
        return

    with open(env_path, "r") as f:
        lines = f.readlines()

    updated = False
    new_lines = []
    for line in lines:
        if line.startswith(f"{key}="):
            new_lines.append(f"{key}={value}\n")
            updated = True
        else:
            new_lines.append(line)

    if not updated:
        new_lines.append(f"{key}={value}\n")

    with open(env_path, "w") as f:
        f.writelines(new_lines)


def parse_activity(raw: dict) -> dict:
    """Konvertiert Strava-Aktivität in unser Datenbankformat."""
    duration_sec = raw.get("moving_time", 0)
    distance_m   = raw.get("distance", 0)

    # Pace berechnen (Sekunden pro km) – nur für Lauf sinnvoll
    avg_pace_sec = None
    if distance_m > 0 and raw.get("type") in ("Run", "TrailRun", "VirtualRun"):
        avg_pace_sec = int((duration_sec / (distance_m / 1000)))

    sport_type = SPORT_MAP.get(raw.get("type", ""), raw.get("type", "Unknown"))

    return {
        "id":           f"strava_{raw['id']}",
        "source":       "strava",
        "name":         raw.get("name", ""),
        "sport_type":   sport_type,
        "start_date":   raw.get("start_date_local", ""),
        "duration_sec": duration_sec,
        "distance_m":   distance_m,
        "elevation_m":  raw.get("total_elevation_gain"),
        "avg_hr":       raw.get("average_heartrate"),
        "max_hr":       raw.get("max_heartrate"),
        "avg_pace_sec": avg_pace_sec,
        "avg_power_w":  raw.get("average_watts"),
        "calories":     raw.get("calories"),
        "tss":          None,  # Strava liefert keinen TSS direkt
        "raw_json":     json.dumps(raw),
    }


def fetch_activities(days: int = 30, access_token: str = None) -> list:
    """Holt Aktivitäten der letzten N Tage von Strava."""
    if not access_token:
        access_token = refresh_access_token()

    after_ts = int((datetime.now() - timedelta(days=days)).timestamp())
    headers  = {"Authorization": f"Bearer {access_token}"}
    all_acts = []
    page     = 1

    print(f"  Lade Strava-Aktivitäten (letzte {days} Tage)...")

    while True:
        resp = requests.get(
            f"{STRAVA_API_BASE}/athlete/activities",
            headers=headers,
            params={"after": after_ts, "per_page": 100, "page": page}
        )
        resp.raise_for_status()
        batch = resp.json()

        if not batch:
            break

        all_acts.extend(batch)
        print(f"    Seite {page}: {len(batch)} Aktivitäten geladen")

        if len(batch) < 100:
            break
        page += 1

    return all_acts


def import_strava(days: int = 30) -> dict:
    """
    Haupt-Import Funktion.
    Gibt Zusammenfassung zurück: {"new": N, "skipped": N}
    """
    print("\n🚴 Strava Import gestartet...")

    try:
        token    = refresh_access_token()
        raw_acts = fetch_activities(days=days, access_token=token)

        new_count  = 0
        skip_count = 0

        for raw in raw_acts:
            activity = parse_activity(raw)
            is_new   = upsert_activity(activity)
            if is_new:
                new_count += 1
                sport = activity["sport_type"]
                date  = activity["start_date"][:10]
                dur   = activity["duration_sec"] // 60
                print(f"    ✓ {date} | {sport} | {dur} min")
            else:
                skip_count += 1

        log_import("strava", "success", new_count, skip_count)
        print(f"\n  Strava: {new_count} neu importiert, {skip_count} bereits vorhanden")
        return {"new": new_count, "skipped": skip_count}

    except Exception as e:
        msg = str(e)
        log_import("strava", "error", message=msg)
        print(f"  ✗ Strava Import Fehler: {msg}")
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Strava Aktivitäten importieren")
    parser.add_argument("--days", type=int, default=30,
                        help="Aktivitäten der letzten N Tage importieren (default: 30)")
    args = parser.parse_args()

    init_db()
    import_strava(days=args.days)
