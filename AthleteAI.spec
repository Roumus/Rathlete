# -*- mode: python ; coding: utf-8 -*-
# PyInstaller-Spec für Athlete.AI  →  eine eigenständige AthleteAI.exe
#
# Bauen:   build_exe.bat   (oder:  venv\Scripts\python -m PyInstaller --noconfirm AthleteAI.spec)
# Ergebnis: dist\AthleteAI.exe  (startet Server + natives Fenster; DB in %LOCALAPPDATA%\AthleteAI)
#
# Hinweise:
#  - console=False = Fenster-App. Startet die .exe nicht, console=True setzen (zeigt Fehler).
#  - Die Backend-Module werden großteils LAZY importiert (in Endpunkten) → daher explizit
#    als hiddenimports gelistet, sonst fehlen sie im Build.

import os
from PyInstaller.utils.hooks import collect_all

datas, binaries, hiddenimports = [], [], []

# Native/dritte Bibliotheken vollständig einsammeln
for _pkg in ("garminconnect", "garth", "curl_cffi", "fit_tool",
             "flask", "flask_cors", "dotenv", "requests"):
    try:
        _d, _b, _h = collect_all(_pkg)
        datas += _d; binaries += _b; hiddenimports += _h
    except Exception:
        pass

# Backend-Module (werden in api_server lazy importiert → explizit aufnehmen)
hiddenimports += [
    "api_server", "database", "appdata", "applog", "metrics", "planner", "matcher",
    "analysis", "diagnose", "workoutinfo", "fitexport", "predict", "performance",
    "strength", "hyrox", "tests", "interference", "bestefforts", "explain",
    "garmin_import", "strava_import", "garmin_web", "calendar_sync", "telegram_bot",
    "import_all", "seed_plan", "seed_knowledge",
]

# Ressourcen bündeln (Frontend zwingend; knowledge optional)
datas += [("frontend", "frontend")]
if os.path.isdir("knowledge"):
    datas += [("knowledge", "knowledge")]

a = Analysis(
    ["backend/app.py"],
    pathex=["backend"],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="AthleteAI",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,          # Fenster-App. Bei Startproblemen auf True setzen.
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
