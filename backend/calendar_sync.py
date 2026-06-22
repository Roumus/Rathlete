# -*- coding: utf-8 -*-
"""
calendar_sync.py – Push geplanter Einheiten + Wettkämpfe in einen
Google-Kalender ("Athlete.AI Training"). Den Kalender zeigt das iPhone
(Apple Kalender) automatisch an, sobald das Google-Konto dort hinterlegt ist.

EINMALIGE EINRICHTUNG
─────────────────────
1. https://console.cloud.google.com → neues Projekt anlegen.
2. "APIs & Dienste" → Bibliothek → "Google Calendar API" aktivieren.
3. "APIs & Dienste" → Anmeldedaten → OAuth-Client-ID erstellen,
   Anwendungstyp: **Desktop-App**. JSON herunterladen und neben diese
   Datei als  google_credentials.json  legen.
4. Pakete installieren:
       pip install google-api-python-client google-auth-httplib2 google-auth-oauthlib
5. Erster Lauf öffnet den Browser zur Zustimmung; danach wird der Token
   in  google_token.json  gespeichert (kein erneutes Login nötig).

VERWENDUNG
──────────
    python calendar_sync.py            # synchronisiert die nächsten 120 Tage
    python calendar_sync.py --days 60

Sync-Logik: Idempotent. Jedes Event trägt eine private Property
'athleteai_id' = planned_workouts.id bzw. 'goal_<id>'. Bestehende Events
werden aktualisiert, gelöschte Plan-Einträge werden im Kalender entfernt.
"""

import argparse
from datetime import date, datetime, timedelta
from pathlib import Path

from database import get_planned_range, get_goals
from applog import RunLogger

HERE        = Path(__file__).parent
CRED_FILE   = HERE / "google_credentials.json"
TOKEN_FILE  = HERE / "google_token.json"
CAL_NAME    = "Athlete.AI Training"
SCOPES      = ["https://www.googleapis.com/auth/calendar"]

INTENSITY_EMOJI = {"race": "🏁", "hard": "🔥", "moderate": "🏃", "easy": "🟢", "rest": "😴"}


def _service():
    """Authentifizierter Google-Calendar-Service (lazy imports → Pakete optional)."""
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build

    creds = None
    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not CRED_FILE.exists():
                raise FileNotFoundError(
                    "google_credentials.json fehlt – siehe Einrichtung oben in calendar_sync.py")
            flow = InstalledAppFlow.from_client_secrets_file(str(CRED_FILE), SCOPES)
            creds = flow.run_local_server(port=0)
        TOKEN_FILE.write_text(creds.to_json())
    return build("calendar", "v3", credentials=creds, cache_discovery=False)


def _get_or_create_calendar(svc) -> str:
    page = None
    while True:
        res = svc.calendarList().list(pageToken=page).execute()
        for c in res.get("items", []):
            if c.get("summary") == CAL_NAME:
                return c["id"]
        page = res.get("nextPageToken")
        if not page:
            break
    created = svc.calendars().insert(body={"summary": CAL_NAME, "timeZone": "Europe/Berlin"}).execute()
    return created["id"]


def _desired_events(days: int) -> dict:
    """Baut die Soll-Events: {athleteai_id: event_body}."""
    start = date.today().isoformat()
    end   = (date.today() + timedelta(days=days)).isoformat()
    events = {}

    for w in get_planned_range(start, end):
        if w.get("event_type") == "blocked":
            title = f"🚫 {w['title']}"
        else:
            emoji = INTENSITY_EMOJI.get(w.get("intensity"), "🏃")
            title = f"{emoji} {w['title']}" + (f" ({w['duration_min']}min)" if w.get("duration_min") else "")
        desc = (w.get("description") or "")
        if w.get("goal_codes"):
            desc += f"\n\nZiele: {w['goal_codes']}"
        if w.get("location"):
            desc += f"\nOrt: {w['location']}"
        aid = f"w{w['id']}"
        events[aid] = {
            "summary": title,
            "description": desc.strip(),
            "start": {"date": w["date"]},
            "end":   {"date": w["date"]},
            "transparency": "transparent",
            "extendedProperties": {"private": {"athleteai_id": aid}},
        }

    for g in get_goals("active"):
        if not g.get("target_date"):
            continue
        if g["target_date"] < start or g["target_date"] > end:
            continue
        aid = f"goal{g['id']}"
        events[aid] = {
            "summary": f"🏁 [{g['priority']}] {g['title']}",
            "description": f"Ziel: {g.get('target_value') or ''}\n{g.get('notes') or ''}".strip(),
            "start": {"date": g["target_date"]},
            "end":   {"date": g["target_date"]},
            "extendedProperties": {"private": {"athleteai_id": aid}},
        }
    return events


def sync(days: int = 120) -> dict:
    """Synchronisiert Plan → Google-Kalender. Gibt Kennzahlen zurück."""
    svc = _service()
    cal_id = _get_or_create_calendar(svc)
    desired = _desired_events(days)

    # Bestehende, von uns erzeugte Events einlesen
    existing = {}
    page = None
    win_start = datetime.now().isoformat() + "Z"
    while True:
        res = svc.events().list(calendarId=cal_id, privateExtendedProperty="athleteai_id=*"
                                if False else None,
                                singleEvents=True, maxResults=2500, pageToken=page).execute()
        for ev in res.get("items", []):
            aid = ev.get("extendedProperties", {}).get("private", {}).get("athleteai_id")
            if aid:
                existing[aid] = ev
        page = res.get("nextPageToken")
        if not page:
            break

    created = updated = deleted = 0
    for aid, body in desired.items():
        if aid in existing:
            svc.events().update(calendarId=cal_id, eventId=existing[aid]["id"], body=body).execute()
            updated += 1
        else:
            svc.events().insert(calendarId=cal_id, body=body).execute()
            created += 1
    # Verwaiste Events (Plan gelöscht) entfernen
    for aid, ev in existing.items():
        if aid not in desired:
            svc.events().delete(calendarId=cal_id, eventId=ev["id"]).execute()
            deleted += 1

    return {"created": created, "updated": updated, "deleted": deleted, "calendar": CAL_NAME}


def sync_logged(days: int = 120) -> dict:
    with RunLogger(f"gcal-sync days={days}") as log:
        try:
            r = sync(days)
            log.line(f"{r['created']} neu, {r['updated']} aktualisiert, {r['deleted']} gelöscht")
            log.ok(**r)
            return r
        except Exception as e:
            log.fail(str(e))
            return {"error": str(e)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=120)
    args = ap.parse_args()
    print(sync_logged(args.days))
