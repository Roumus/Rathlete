@echo off
REM Täglicher Import: Strava + Garmin (letzte 7 Tage, Duplikate werden übersprungen)
set PYTHONUTF8=1
cd /d "%~dp0"
call venv\Scripts\activate.bat
python backend\import_all.py --days 7 >> data\import.log 2>&1
