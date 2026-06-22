"""
strava_auth.py – Einmalige Strava OAuth Authentifizierung
Führe dieses Script einmalig aus um den Refresh Token zu erhalten.

Ablauf:
1. Öffne den generierten Auth-Link im Browser
2. Authorize die App bei Strava
3. Kopiere den 'code' Parameter aus der Redirect-URL
4. Führe: python strava_auth.py --code DEIN_CODE
"""

import os
import argparse
import requests
from pathlib import Path
from dotenv import load_dotenv

import appdata
load_dotenv(appdata.ENV_PATH)   # zentrale .env im App-Daten-Ordner

STRAVA_TOKEN_URL = "https://www.strava.com/oauth/token"


def get_auth_url() -> str:
    """Generiert die Strava OAuth URL."""
    client_id = os.getenv("STRAVA_CLIENT_ID")
    if not client_id:
        raise ValueError(
            "STRAVA_CLIENT_ID nicht in .env gefunden!\n"
            "Erstelle zuerst eine Strava App unter: https://www.strava.com/settings/api"
        )
    return (
        f"https://www.strava.com/oauth/authorize"
        f"?client_id={client_id}"
        f"&response_type=code"
        f"&redirect_uri=http://localhost"
        f"&approval_prompt=force"
        f"&scope=activity:read_all,profile:read_all"
    )


def exchange_code_for_token(code: str) -> dict:
    """Tauscht den Auth-Code gegen Tokens."""
    client_id     = os.getenv("STRAVA_CLIENT_ID")
    client_secret = os.getenv("STRAVA_CLIENT_SECRET")

    if not all([client_id, client_secret]):
        raise ValueError("STRAVA_CLIENT_ID oder STRAVA_CLIENT_SECRET fehlt in .env")

    resp = requests.post(STRAVA_TOKEN_URL, data={
        "client_id":     client_id,
        "client_secret": client_secret,
        "code":          code,
        "grant_type":    "authorization_code",
    })
    resp.raise_for_status()
    return resp.json()


def save_refresh_token(refresh_token: str):
    """Speichert den Refresh Token in der .env Datei."""
    env_path = ".env"
    lines = []

    if os.path.exists(env_path):
        with open(env_path, "r") as f:
            lines = f.readlines()

    updated = False
    new_lines = []
    for line in lines:
        if line.startswith("STRAVA_REFRESH_TOKEN="):
            new_lines.append(f"STRAVA_REFRESH_TOKEN={refresh_token}\n")
            updated = True
        else:
            new_lines.append(line)

    if not updated:
        new_lines.append(f"STRAVA_REFRESH_TOKEN={refresh_token}\n")

    with open(env_path, "w") as f:
        f.writelines(new_lines)

    print(f"  ✓ Refresh Token in .env gespeichert")


def main():
    parser = argparse.ArgumentParser(
        description="Strava OAuth Setup",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Schritt 1 – Auth-URL anzeigen:
  python strava_auth.py

Schritt 2 – Code einlösen:
  python strava_auth.py --code AbCdEf1234567890
        """
    )
    parser.add_argument(
        "--code",
        help="Der 'code' Parameter aus der Strava Redirect-URL"
    )
    args = parser.parse_args()

    if not args.code:
        # Schritt 1: Auth-URL anzeigen
        url = get_auth_url()
        print("\n" + "="*60)
        print("STRAVA AUTHENTIFIZIERUNG – Schritt 1 von 2")
        print("="*60)
        print("\n1. Öffne diese URL in deinem Browser:\n")
        print(f"   {url}\n")
        print("2. Klicke 'Authorize' bei Strava")
        print("3. Du wirst zu http://localhost/... weitergeleitet")
        print("   (Die Seite lädt nicht – das ist normal!)")
        print("4. Kopiere den 'code=...' Wert aus der URL")
        print("\n5. Führe dann aus:")
        print("   python strava_auth.py --code DEIN_CODE\n")
        print("="*60)
    else:
        # Schritt 2: Token austauschen
        print("\n" + "="*60)
        print("STRAVA AUTHENTIFIZIERUNG – Schritt 2 von 2")
        print("="*60)
        print(f"\n  Code einlösen: {args.code[:10]}...")

        try:
            tokens = exchange_code_for_token(args.code)
            athlete = tokens.get("athlete", {})

            print(f"  ✓ Eingeloggt als: {athlete.get('firstname', '')} {athlete.get('lastname', '')}")
            print(f"  ✓ Strava ID: {athlete.get('id', 'unbekannt')}")

            save_refresh_token(tokens["refresh_token"])

            print("\n  Strava Setup abgeschlossen!")
            print("  Du kannst jetzt importieren mit:")
            print("  python strava_import.py --days 90\n")
            print("="*60)

        except requests.HTTPError as e:
            print(f"\n  ✗ Fehler: {e}")
            print("  Tipp: Der Code ist nur einmalig gültig. Starte Schritt 1 erneut.")


if __name__ == "__main__":
    main()
