# -*- coding: utf-8 -*-
"""
garmin_web.py – Garmin-Login über das Dashboard (Passwort + optional MFA).

Führt den Login IM Flask-Prozess aus (nicht im Subprozess), damit Passwort/MFA
über Eingabefelder kommen können. Bei Erfolg werden die Tokens gespeichert –
danach laufen die normalen (Hintergrund-)Importe ohne erneuten Login.

Sicherheit: Passwort wird nur für den Login-Aufruf verwendet, nicht gespeichert.
"""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    import appdata
    load_dotenv(appdata.ENV_PATH)
except Exception:
    pass

from garminconnect import Garmin

TOKEN_DIR = Path.home() / ".garminconnect_athlete_ai"
_pending = {}  # hält den Client zwischen Login- und MFA-Schritt


def _save(client):
    TOKEN_DIR.mkdir(exist_ok=True)
    inner = getattr(client, "client", None)
    if inner is not None and hasattr(inner, "dump"):
        inner.dump(str(TOKEN_DIR))
    elif hasattr(client, "garth") and hasattr(client.garth, "dump"):
        client.garth.dump(str(TOKEN_DIR))


def status() -> dict:
    return {"has_token": (TOKEN_DIR / "garmin_tokens.json").exists(),
            "email": os.getenv("GARMIN_EMAIL", "")}


def login_start(email: str, password: str) -> dict:
    """Schritt 1: E-Mail+Passwort. Gibt mfa_required zurück, falls MFA nötig."""
    if not email or not password:
        return {"error": "E-Mail und Passwort erforderlich"}
    try:
        client = Garmin(email=email, password=password, is_cn=False)
        result = client.login()  # (needs_mfa, None) wenn MFA nötig, sonst (None, None)
        needs_mfa = isinstance(result, (list, tuple)) and result and result[0]
        if needs_mfa:
            _pending["client"] = client
            return {"mfa_required": True}
        _save(client)
        return {"ok": True}
    except Exception as e:
        return {"error": _friendly(e)}


def _friendly(e) -> str:
    s = str(e)
    if "429" in s or "rate lim" in s.lower():
        return ("Garmin hat zu viele Login-Versuche von deiner IP blockiert (429). "
                "Bitte 15–30 Min warten und erneut versuchen – das liegt an Garmin, nicht an der App.")
    if "401" in s or "credential" in s.lower() or "password" in s.lower():
        return "E-Mail oder Passwort wurde von Garmin abgelehnt."
    return s


def login_mfa(code: str) -> dict:
    """Schritt 2: MFA-Code übergeben und Login abschließen."""
    client = _pending.get("client")
    if not client:
        return {"error": "Keine laufende Anmeldung – bitte erneut mit Passwort starten."}
    if not code:
        return {"error": "MFA-Code erforderlich"}
    try:
        client.resume_login(code.strip())
        _save(client)
        _pending.clear()
        return {"ok": True}
    except Exception as e:
        return {"error": _friendly(e)}
