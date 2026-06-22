@echo off
REM ── Athlete.AI als eigenstaendige .exe bauen ────────────────────────
REM  Voraussetzung: setup.bat wurde einmal ausgefuehrt (venv vorhanden).
setlocal
cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
  echo [FEHLER] Keine venv gefunden. Bitte zuerst setup.bat ausfuehren.
  pause & exit /b 1
)

echo [1/2] Stelle PyInstaller bereit...
venv\Scripts\python.exe -m pip install --upgrade pyinstaller >nul
if errorlevel 1 ( echo [FEHLER] PyInstaller-Installation fehlgeschlagen. & pause & exit /b 1 )

echo [2/2] Baue AthleteAI.exe ^(dauert ein paar Minuten^)...
venv\Scripts\python.exe -m PyInstaller --noconfirm AthleteAI.spec
if errorlevel 1 ( echo [FEHLER] Build fehlgeschlagen. & pause & exit /b 1 )

echo.
echo ===== Fertig =====
echo  Deine App:  dist\AthleteAI.exe
echo  Diese Datei kannst du weitergeben ^(Windows 64-bit^).
echo  Startet die .exe nicht: in AthleteAI.spec console=True setzen und neu bauen,
echo  dann zeigt ein Konsolenfenster die Ursache.
echo.
pause
