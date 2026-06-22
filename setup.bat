@echo off
REM ── Athlete.AI – Einmal-Setup (venv + Abhaengigkeiten) ──────────────
REM  Doppelklick genuegt. Danach die App per start.bat starten.
setlocal
cd /d "%~dp0"
echo.
echo ===== Athlete.AI Setup =====
echo.

REM 1) Python vorhanden?
where python >nul 2>nul
if errorlevel 1 (
  echo [FEHLER] Python wurde nicht gefunden.
  echo          Bitte Python 3.10+ von https://www.python.org/downloads/ installieren
  echo          und beim Installer "Add python.exe to PATH" anhaken.
  echo.
  pause
  exit /b 1
)

REM 2) venv anlegen (falls noch nicht vorhanden)
if not exist "venv\Scripts\python.exe" (
  echo [1/3] Erstelle virtuelle Umgebung ^(venv^)...
  python -m venv venv
  if errorlevel 1 ( echo [FEHLER] venv konnte nicht erstellt werden. & pause & exit /b 1 )
) else (
  echo [1/3] venv existiert bereits - ueberspringe.
)

REM 3) pip + Abhaengigkeiten
echo [2/3] Aktualisiere pip...
venv\Scripts\python.exe -m pip install --upgrade pip >nul

echo [3/3] Installiere Abhaengigkeiten ^(kann ein paar Minuten dauern^)...
venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 ( echo [FEHLER] Installation fehlgeschlagen. & pause & exit /b 1 )

echo.
echo ===== Fertig! =====
echo  Starten:  Doppelklick auf  start.bat   ^(Browser^)
echo            oder             start_app.bat ^(eigenes App-Fenster^)
echo.
echo  Beim ersten Start fuehrt dich ein kurzer Onboarding-Dialog durch
echo  die wichtigsten Werte ^(max. HF, Ruhepuls, dein Ziel^).
echo.
pause
