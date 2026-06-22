@echo off
REM ── Athlete.AI starten (ein Doppelklick) ───────────────────────────
REM Startet den Server und oeffnet das Dashboard im Browser.
set PYTHONUTF8=1
cd /d "%~dp0"

REM Server im eigenen (minimierten) Fenster starten
start "Athlete.AI Server" /min cmd /c "venv\Scripts\python.exe backend\api_server.py"

REM kurz warten, bis der Server laeuft, dann Browser oeffnen
timeout /t 3 >nul
start "" http://localhost:5000

echo Athlete.AI laeuft. Dieses Fenster kann geschlossen werden.
echo Zum Beenden das Server-Fenster schliessen.
timeout /t 4 >nul
