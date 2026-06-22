@echo off
REM ── Athlete.AI als App-Fenster starten ─────────────────────────────
set PYTHONUTF8=1
cd /d "%~dp0"
venv\Scripts\python.exe backend\app.py
