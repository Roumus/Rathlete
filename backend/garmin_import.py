"""
garmin_import.py – Garmin Connect Import (garminconnect >= 0.3.x)

INSTALLATION:
    pip uninstall garth -y
    pip install --upgrade garminconnect curl_cffi

VERWENDUNG:
    python garmin_import.py              # Letzte 30 Tage
    python garmin_import.py --days 90   # Letzte 90 Tage (Erstimport)
"""

import os
import sys
import json
import getpass
import argparse
from datetime import datetime, date, timedelta
from pathlib import Path
from dotenv import load_dotenv

try:
    from garminconnect import Garmin
except ImportError:
    print("FEHLER: garminconnect nicht installiert.")
    print("Führe aus: pip uninstall garth -y && pip install --upgrade garminconnect curl_cffi")
    raise

from database import upsert_activity, upsert_daily_metrics, log_import, init_db

import appdata
load_dotenv(appdata.ENV_PATH)   # zentrale .env im App-Daten-Ordner

# Token-Speicherort (wird automatisch angelegt)
TOKEN_DIR = Path.home() / ".garminconnect_athlete_ai"

# ── Sport-Typ Mapping ────────────────────────────────────────────────────────

SPORT_MAP = {
    "running":            "Run",
    "trail_running":      "Run",
    "treadmill_running":  "Run",
    "indoor_running":     "Run",
    "cycling":            "Ride",
    "road_biking":        "Ride",
    "gravel_cycling":     "Ride",
    "indoor_cycling":     "Ride",
    "mountain_biking":    "Ride",
    "strength_training":  "Strength",
    "fitness_equipment":  "Strength",
    "crossfit":           "Hyrox",
    "hiit":               "Hyrox",
    "swimming":           "Swim",
    "open_water_swimming":"Swim",
    "walking":            "Walk",
    "hiking":             "Hike",
    "yoga":               "Mobility",
    "pilates":            "Mobility",
    "elliptical":         "Cardio",
    "rowing":             "Cardio",
}


# ── Authentifizierung ────────────────────────────────────────────────────────

def get_client() -> Garmin:
    """
    Gibt einen authentifizierten Garmin-Client zurück.

    - Erster Aufruf:  Login mit E-Mail + Passwort (+ MFA falls aktiv).
                      MFA wird automatisch per Callback abgefragt.
    - Folgeaufrufe:   Gespeicherte Tokens (~/.garminconnect_athlete_ai/)
                      werden wiederverwendet – kein Passwort nötig.
    """
    TOKEN_DIR.mkdir(exist_ok=True)
    token_file = TOKEN_DIR / "garmin_tokens.json"

    def _noninteractive():
        # Web-Import läuft als Subprozess ohne Konsole (stdin=DEVNULL) → kein Prompt möglich.
        return not (sys.stdin and sys.stdin.isatty())

    # MFA-Callback: wird von der Library automatisch aufgerufen wenn nötig
    def prompt_mfa():
        if _noninteractive():
            raise RuntimeError("GARMIN_LOGIN_REQUIRED")  # Web-Flow (garmin_web) übernimmt MFA
        return input("  Garmin MFA-Code (aus E-Mail oder Authenticator-App): ").strip()

    # ── Gespeicherte Tokens laden ────────────────────────────────────────────
    if token_file.exists():
        try:
            # Nicht-interaktiv NIE per input() nachfragen (würde EOF werfen).
            email  = os.getenv("GARMIN_EMAIL") or ("" if _noninteractive() else input("Garmin E-Mail: "))
            client = Garmin(email=email, password="", is_cn=False, prompt_mfa=prompt_mfa)
            client.login(tokenstore=str(TOKEN_DIR))
            print("  ✓ Garmin Session geladen (kein Login nötig)")
            return client
        except Exception as e:
            if _noninteractive():
                # Tokens NICHT löschen – Fehler kann transient sein (z. B. 429 Rate-Limit).
                # Web-Login wird angestoßen; ein erfolgreicher Login überschreibt die Tokens.
                raise RuntimeError("GARMIN_LOGIN_REQUIRED")
            print("  Session abgelaufen, starte neuen Login...")
            for old_file in TOKEN_DIR.glob("*.json"):
                old_file.unlink()

    # ── Kein Token vorhanden ──────────────────────────────────────────────────
    # Im nicht-interaktiven Betrieb (Web-Import per Button) kann hier kein
    # Passwort/MFA abgefragt werden → klare Meldung, die das Dashboard erkennt.
    if _noninteractive():
        raise RuntimeError("GARMIN_LOGIN_REQUIRED")

    # ── Neuer Login mit Passwort (nur Konsole) ────────────────────────────────
    print("\n  Hinweis: Das Passwort wird nicht gespeichert.")
    print("  Falls du MFA aktiviert hast, kommt danach eine Code-Abfrage.\n")

    email    = os.getenv("GARMIN_EMAIL") or input("Garmin E-Mail: ")
    password = getpass.getpass("Garmin Passwort: ")

    client = Garmin(
        email=email,
        password=password,
        is_cn=False,
        prompt_mfa=prompt_mfa,    # Library ruft diese Funktion automatisch auf
    )

    client.login()

    # Tokens speichern für nächste Aufrufe
    # Methode hängt von garminconnect-Version ab:
    # >= 0.3.x: client.garth.dump()  (garth ist ein garth.Client Objekt)
    # Fallback:  client.dump() oder kein Token-Speichern
    try:
        saved = False
        # garminconnect aktuell: Garmin.client ist ein client.Client mit .dump(path)
        inner = getattr(client, "client", None)
        if inner is not None and hasattr(inner, "dump"):
            inner.dump(str(TOKEN_DIR)); saved = True
        elif hasattr(client, "garth") and hasattr(client.garth, "dump"):
            client.garth.dump(str(TOKEN_DIR)); saved = True
        elif hasattr(client, "dump"):
            client.dump(str(TOKEN_DIR)); saved = True

        print(f"  ✓ Erfolgreich eingeloggt")
        if saved:
            print(f"  ✓ Tokens gespeichert in: {TOKEN_DIR} (nächstes Mal kein MFA nötig)")
        else:
            print("  ⚠ Token-Speichern nicht verfügbar – Login wird beim nächsten Mal wiederholt")
    except Exception as e:
        print(f"  ⚠ Tokens konnten nicht gespeichert werden: {e}")
        print(f"  ✓ Login erfolgreich, aber nächstes Mal erneut Passwort nötig")
    return client


# ── Aktivitäten ──────────────────────────────────────────────────────────────

def fetch_activities(client: Garmin, days: int = 30) -> list:
    """Holt Aktivitäten der letzten N Tage."""
    start_date = (date.today() - timedelta(days=days)).isoformat()
    end_date   = date.today().isoformat()
    print(f"  Lade Aktivitäten ({start_date} → {end_date})...")
    activities = client.get_activities_by_date(startdate=start_date, enddate=end_date)
    return activities or []


def parse_activity(raw: dict) -> dict:
    """Konvertiert Garmin-Aktivität in unser Datenbankformat."""
    activity_type = raw.get("activityType", {}).get("typeKey", "") or ""
    sport_type    = SPORT_MAP.get(
        str(activity_type).lower(),
        str(activity_type).replace("_", " ").title() or "Unknown"
    )

    duration_sec = int(raw.get("duration", 0) or 0)
    distance_m   = float(raw.get("distance", 0) or 0)

    avg_pace_sec = None
    if distance_m > 100 and sport_type == "Run":
        avg_pace_sec = int(duration_sec / (distance_m / 1000))

    # Temperatur: Garmin liefert für Outdoor-Aktivitäten min/max (°C) mit.
    avg_temp_c = None
    tmin, tmax = raw.get("minTemperature"), raw.get("maxTemperature")
    if tmin is not None and tmax is not None:
        avg_temp_c = round((float(tmin) + float(tmax)) / 2, 1)
    elif raw.get("averageTemperature") is not None:
        avg_temp_c = round(float(raw["averageTemperature"]), 1)

    return {
        "id":           f"garmin_{raw['activityId']}",
        "source":       "garmin",
        "name":         raw.get("activityName", ""),
        "sport_type":   sport_type,
        "start_date":   raw.get("startTimeLocal", ""),
        "duration_sec": duration_sec,
        "distance_m":   distance_m,
        "elevation_m":  raw.get("elevationGain"),
        "avg_hr":       raw.get("averageHR"),
        "max_hr":       raw.get("maxHR"),
        "avg_pace_sec": avg_pace_sec,
        "avg_power_w":  raw.get("avgPower"),
        "calories":     raw.get("calories"),
        "tss":          raw.get("trainingStressScore"),
        "avg_temp_c":   avg_temp_c,
        "raw_json":     json.dumps(raw),
    }


# ── Wellness-Daten ───────────────────────────────────────────────────────────

def fetch_hrv(client: Garmin, target_date: date) -> dict:
    try:
        data = client.get_hrv_data(target_date.isoformat())
        if data and "hrvSummary" in data:
            s = data["hrvSummary"]
            return {
                # Garmin-Keys: lastNightAvg (ms), weeklyAvg, status, baseline
                "hrv_rmssd":  s.get("lastNightAvg") or s.get("weeklyAvg"),
                "hrv_status": s.get("status"),
            }
    except Exception:
        pass
    return {}


def fetch_sleep(client: Garmin, target_date: date) -> dict:
    try:
        data = client.get_sleep_data(target_date.isoformat())
        if data and "dailySleepDTO" in data:
            s    = data["dailySleepDTO"]
            secs = s.get("sleepTimeSeconds", 0) or 0
            score = None
            if "sleepScores" in s:
                score = s["sleepScores"].get("overall", {}).get("value")
            return {
                "sleep_hours": round(secs / 3600, 1),
                "sleep_score": score,
            }
    except Exception:
        pass
    return {}


def fetch_wellness(client: Garmin, target_date: date) -> dict:
    result = {}
    try:
        if hasattr(client, "get_rhr_day"):
            hr = client.get_rhr_day(target_date.isoformat())
        else:
            hr = client.get_resting_heart_rate(target_date.isoformat())
        if hr:
            # Format: {"allMetrics": {"metricsMap": {"WELLNESS_RESTING_HEART_RATE": [{"value": 48, ...}]}}}
            vals = (hr.get("allMetrics", {})
                      .get("metricsMap", {})
                      .get("WELLNESS_RESTING_HEART_RATE", []))
            if vals:
                result["resting_hr"] = vals[0].get("value")
            else:
                result["resting_hr"] = hr.get("restingHeartRate") or hr.get("value")
    except Exception:
        pass
    try:
        stress = client.get_stress_data(target_date.isoformat())
        if stress:
            result["stress_avg"] = stress.get("avgStressLevel")
    except Exception:
        pass
    try:
        stats = client.get_stats(target_date.isoformat())
        if stats:
            result["steps"]        = stats.get("totalSteps")
            result["body_battery"] = stats.get("bodyBatteryHighestValue")
            if result.get("resting_hr") is None:
                result["resting_hr"] = stats.get("restingHeartRate")
    except Exception:
        pass
    return result


def _dig_training_status(ts) -> str:
    """Status-Phrase aus der verschachtelten Garmin-Training-Status-Antwort ziehen."""
    if not isinstance(ts, dict):
        return None
    try:
        m = (ts.get("mostRecentTrainingStatus") or {}).get("latestTrainingStatusData") or {}
        for dev in m.values():
            ph = (dev or {}).get("trainingStatusFeedbackPhrase")
            if ph:
                return str(ph)
    except Exception:
        pass
    return None


def fetch_garmin_metrics(client: Garmin, target_date: date) -> dict:
    """Training Readiness (0–100), Recovery Time (min), Training Status (Phrase).
    Sehr defensiv – Endpunkte/Felder variieren je Account/Gerät."""
    out = {}
    iso = target_date.isoformat()
    try:
        tr = client.get_training_readiness(iso)
        rec = tr[0] if isinstance(tr, list) and tr else (tr if isinstance(tr, dict) else None)
        if isinstance(rec, dict):
            if rec.get("score") is not None:
                out["training_readiness"] = int(rec["score"])
            rt = rec.get("recoveryTime")
            if rt is None:
                rt = rec.get("recoveryTimeMinutes") or rec.get("recoveryTimeInMinutes")
            if rt is not None:
                out["recovery_min"] = int(rt)
    except Exception:
        pass
    try:
        ph = _dig_training_status(client.get_training_status(iso))
        if ph:
            out["training_status"] = ph
    except Exception:
        pass
    return out


def fetch_garmin_streams(activity_id) -> dict:
    """Sample-Level-Streams (HF/Pace/Höhe/GPS) einer Garmin-Aktivität, normalisiert auf
    dasselbe Format wie die Strava-Streams ({time, heartrate, velocity_smooth, altitude,
    distance, latlng}). `activity_id` = numerische Garmin-ID (ohne 'garmin_'-Präfix).
    Sehr defensiv – fehlende Metriken → leere Listen."""
    client = get_client()
    det = None
    for args in ((activity_id, 2000, 4000), (activity_id, 2000), (activity_id,)):
        try:
            det = client.get_activity_details(*args)
            break
        except TypeError:
            continue
    if not isinstance(det, dict):
        return {}
    descs = det.get("metricDescriptors") or []
    rows = det.get("activityDetailMetrics") or []
    idx = {}
    for d in descs:
        k, i = d.get("key"), d.get("metricsIndex")
        if k is not None and i is not None:
            idx[k] = i

    def col(key):
        i = idx.get(key)
        if i is None:
            return []
        out = []
        for r in rows:
            m = r.get("metrics") or []
            out.append(m[i] if i < len(m) else None)
        return out

    ts = col("directTimestamp")           # ms seit Epoch
    t0 = next((x for x in ts if x is not None), None)
    time_s = ([round((x - t0) / 1000) if (x is not None and t0 is not None) else None for x in ts]
              if t0 is not None else [])
    hr = col("directHeartRate")
    # Falls kein Timestamp geliefert wird: Zeitachse aus Sample-Index (1 s/Sample) synthetisieren,
    # damit der HF-Verlauf trotzdem gezeichnet werden kann.
    if not any(x is not None for x in time_s):
        n = max(len(hr), len(col("directSpeed")), len(col("directElevation")))
        time_s = list(range(n))
    lat, lon = col("directLatitude"), col("directLongitude")
    latlng = []
    if lat and lon:
        latlng = [[la, lo] for la, lo in zip(lat, lon) if la is not None and lo is not None]
    return {
        "time":            time_s,
        "distance":        col("sumDistance"),        # m
        "heartrate":       [int(x) if x is not None else None for x in hr],
        "velocity_smooth": col("directSpeed"),         # m/s
        "altitude":        col("directElevation"),     # m
        "temp":            col("directAirTemperature"),
        "latlng":          latlng,
    }


# ── Haupt-Import ─────────────────────────────────────────────────────────────

def import_garmin(days: int = 30) -> dict:
    print("\n⌚ Garmin Import gestartet...")
    try:
        client   = get_client()
        raw_acts = fetch_activities(client, days=days)

        new_count  = 0
        skip_count = 0

        for raw in raw_acts:
            activity = parse_activity(raw)
            is_new   = upsert_activity(activity)
            if is_new:
                new_count += 1
                dur = activity["duration_sec"] // 60
                d   = activity["start_date"][:10]
                print(f"    ✓ {d} | {activity['sport_type']} | {dur} min")
            else:
                skip_count += 1

        print(f"\n  Aktivitäten: {new_count} neu, {skip_count} bereits vorhanden")
        print(f"  Lade Wellness-Daten (letzte {days} Tage)...")

        wellness_count = 0
        for i in range(days):
            target  = date.today() - timedelta(days=i)
            hrv     = fetch_hrv(client, target)
            sleep   = fetch_sleep(client, target)
            wellness = fetch_wellness(client, target)
            # Training Readiness/Recovery/Status nur für die letzte Woche (begrenzt API-Last)
            gm = fetch_garmin_metrics(client, target) if i < 7 else {}

            metrics = {
                "date":         target.isoformat(),
                "resting_hr":   wellness.get("resting_hr"),
                "hrv_rmssd":    hrv.get("hrv_rmssd"),
                "hrv_status":   hrv.get("hrv_status"),
                "sleep_hours":  sleep.get("sleep_hours"),
                "sleep_score":  sleep.get("sleep_score"),
                "stress_avg":   wellness.get("stress_avg"),
                "body_battery": wellness.get("body_battery"),
                "weight_kg":    None,
                "steps":        wellness.get("steps"),
                "training_readiness": gm.get("training_readiness"),
                "recovery_min":       gm.get("recovery_min"),
                "training_status":    gm.get("training_status"),
                "source":       "garmin",
            }

            has_data = any(
                v is not None
                for k, v in metrics.items()
                if k not in ("date", "source", "weight_kg")
            )
            if has_data:
                upsert_daily_metrics(metrics)
                wellness_count += 1

        print(f"  Wellness: {wellness_count} Tage importiert")

        # VO2max erfassen (best effort) → performance_log, dedupe je Datum
        try:
            from database import get_connection, add_perf
            vo_count = 0
            for i in range(min(days, 21)):
                td = (date.today() - timedelta(days=i)).isoformat()
                v = None
                try:
                    mm = client.get_max_metrics(td)
                    if mm and isinstance(mm, list) and mm:
                        gen = mm[0].get("generic") or {}
                        v = gen.get("vo2MaxPreciseValue") or gen.get("vo2MaxValue")
                except Exception:
                    continue
                if v:
                    conn = get_connection()
                    ex = conn.execute("SELECT 1 FROM performance_log WHERE metric='vo2max' AND date=?",
                                      (td,)).fetchone()
                    conn.close()
                    if not ex:
                        add_perf({"metric": "vo2max", "date": td, "value_num": float(v),
                                  "unit": "ml/kg/min", "source": "garmin"})
                        vo_count += 1
            if vo_count:
                print(f"  VO2max: {vo_count} Werte erfasst")
        except Exception as e:
            print(f"  VO2max nicht erfasst: {e}")

        log_import("garmin", "success", new_count, skip_count)
        return {"new": new_count, "skipped": skip_count}

    except Exception as e:
        msg = str(e)
        log_import("garmin", "error", message=msg)
        print(f"\n  ✗ Garmin Import Fehler: {msg}")
        raise


# ── CLI ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Garmin Daten importieren")
    parser.add_argument("--days", type=int, default=30,
                        help="Daten der letzten N Tage (default: 30)")
    args = parser.parse_args()
    init_db()
    import_garmin(days=args.days)