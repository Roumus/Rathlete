@echo off
REM ── Sauberes Weitergabe-Paket bauen (Quellcode-ZIP ohne venv/.env/DB/Caches) ──
REM  Ergebnis: AthleteAI_share.zip  → an die Testperson schicken.
setlocal
cd /d "%~dp0"
set "STAGE=%TEMP%\AthleteAI_pkg"
set "OUT=%~dp0AthleteAI_share.zip"

echo Erstelle sauberes Paket...
if exist "%STAGE%" rmdir /s /q "%STAGE%"
if exist "%OUT%" del /q "%OUT%"

REM Alles kopieren AUSSER: Umgebung, Geheimnisse, Daten, Build-Artefakte, Caches
robocopy "." "%STAGE%" /E /NFL /NDL /NJH /NJS /NP ^
  /XD venv .venv .git coach_data build dist data logs .pytest_cache __pycache__ .idea .vscode ^
  /XF .env *.env *.db *.sqlite *.pyc *.pyo AthleteAI_share.zip >nul

REM robocopy: Rückgabecodes 0-7 sind Erfolg → Fehler-Flag zuruecksetzen
if %ERRORLEVEL% GEQ 8 ( echo [FEHLER] Kopieren fehlgeschlagen. & pause & exit /b 1 )
set "ERRORLEVEL="

powershell -NoProfile -Command ^
  "Compress-Archive -Path '%STAGE%\*' -DestinationPath '%OUT%' -Force"
if not exist "%OUT%" ( echo [FEHLER] ZIP konnte nicht erstellt werden. & pause & exit /b 1 )

rmdir /s /q "%STAGE%"
echo.
echo ===== Fertig =====
echo  Paket:  %OUT%
echo  Enthaelt: Quellcode + Anleitung (FRIEND_SETUP.md), KEINE Geheimnisse/DB/venv.
echo  Die Testperson: ZIP entpacken  ^>  setup.bat  ^>  start.bat
echo.
pause
