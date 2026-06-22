# -*- coding: utf-8 -*-
"""
appdata.py – Portabler Daten-/Konfig-Speicherort.

Damit das Tool weitergegeben werden kann, liegen Datenbank, .env und Logs
NICHT im Code-Ordner, sondern an einem OS-typischen App-Ort:

  Windows : %LOCALAPPDATA%\\AthleteAI
  macOS   : ~/Library/Application Support/AthleteAI
  Linux   : $XDG_DATA_HOME/athlete-ai  (sonst ~/.local/share/athlete-ai)

Override für Pi/Server/Netzlaufwerk:
  Umgebungsvariable  ATHLETE_DATA_DIR=/pfad/zu/daten

Beim ersten Start wird der Ordner angelegt, eine leere .env-Vorlage geschrieben
und – falls vorhanden – die bisherige Datenbank/`.env` aus dem Projektordner
einmalig hierher migriert.
"""

import os
import sys
import shutil
from pathlib import Path

CODE_ROOT = Path(__file__).resolve().parent.parent          # Projekt (backend/..)

ENV_TEMPLATE = """# Athlete.AI Zugangsdaten – lokal, nicht teilen
STRAVA_CLIENT_ID=
STRAVA_CLIENT_SECRET=
STRAVA_REFRESH_TOKEN=
GARMIN_EMAIL=
TELEGRAM_BOT_TOKEN=
TELEGRAM_ALLOWED_CHAT=
"""


def data_dir() -> Path:
    override = os.getenv("ATHLETE_DATA_DIR")
    if override:
        base = Path(override).expanduser()
    elif os.name == "nt":
        base = Path(os.getenv("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")) / "AthleteAI"
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / "AthleteAI"
    else:
        base = Path(os.getenv("XDG_DATA_HOME") or (Path.home() / ".local" / "share")) / "athlete-ai"
    base.mkdir(parents=True, exist_ok=True)
    return base


DATA_DIR = data_dir()
DB_PATH  = DATA_DIR / "training.db"
ENV_PATH = DATA_DIR / ".env"
LOG_DIR  = DATA_DIR / "logs"


def bootstrap():
    """Erst-Einrichtung + einmalige Migration aus dem Projektordner."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    # .env: vorhandene aus Projektordner übernehmen, sonst Vorlage schreiben
    if not ENV_PATH.exists():
        legacy_env = CODE_ROOT / ".env"
        if legacy_env.exists():
            try: shutil.copy2(legacy_env, ENV_PATH)
            except Exception: ENV_PATH.write_text(ENV_TEMPLATE, encoding="utf-8")
        else:
            ENV_PATH.write_text(ENV_TEMPLATE, encoding="utf-8")

    # Datenbank: bestehende aus Projekt/data übernehmen (einmalig)
    if not DB_PATH.exists():
        for legacy_db in (CODE_ROOT / "data" / "training.db", CODE_ROOT / "training.db"):
            if legacy_db.exists():
                try: shutil.copy2(legacy_db, DB_PATH)
                except Exception: pass
                break


def load_env():
    """Lädt die zentrale .env (aus dem App-Daten-Ordner)."""
    try:
        from dotenv import load_dotenv
        load_dotenv(ENV_PATH, override=False)
    except Exception:
        pass


# ── .env lesen/schreiben (für die Oberfläche) ─────────────────────────────────

SECRET_KEYS = {"STRAVA_CLIENT_SECRET", "STRAVA_REFRESH_TOKEN", "TELEGRAM_BOT_TOKEN", "ANTHROPIC_API_KEY"}
KNOWN_KEYS  = ["STRAVA_CLIENT_ID", "STRAVA_CLIENT_SECRET", "STRAVA_REFRESH_TOKEN",
               "GARMIN_EMAIL", "TELEGRAM_BOT_TOKEN", "TELEGRAM_ALLOWED_CHAT"]


def read_env() -> dict:
    d = {}
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            d[k.strip()] = v.strip()
    return d


def read_env_masked() -> dict:
    """Werte für die UI – Geheimnisse nur als 'gesetzt/leer'."""
    d = read_env()
    out = {}
    for k in KNOWN_KEYS:
        v = d.get(k, "")
        if k in SECRET_KEYS:
            out[k] = {"set": bool(v), "secret": True, "value": ""}
        else:
            out[k] = {"set": bool(v), "secret": False, "value": v}
    return out


def write_env(updates: dict):
    """Merged Updates in die .env (leere Strings löschen den Wert nicht,
    None überspringt – so können Secrets unverändert bleiben)."""
    cur = read_env()
    for k, v in updates.items():
        if v is None:
            continue
        cur[k] = str(v)
    lines = ["# Athlete.AI Zugangsdaten – lokal, nicht teilen"]
    for k in KNOWN_KEYS:
        lines.append(f"{k}={cur.get(k,'')}")
    for k, v in cur.items():            # unbekannte Keys erhalten
        if k not in KNOWN_KEYS:
            lines.append(f"{k}={v}")
    ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def import_env_text(text: str) -> int:
    """Komplette .env aus eingefügtem Text übernehmen. Gibt Anzahl Keys zurück."""
    n = 0; updates = {}
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, _, v = line.partition("="); updates[k.strip()] = v.strip(); n += 1
    if updates:
        write_env(updates)
    return n


if __name__ == "__main__":
    bootstrap()
    print("DATA_DIR:", DATA_DIR)
    print("DB_PATH :", DB_PATH, "| exists:", DB_PATH.exists())
    print("ENV_PATH:", ENV_PATH, "| exists:", ENV_PATH.exists())
