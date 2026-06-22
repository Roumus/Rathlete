@echo off
REM ── Athlete.AI aktualisieren (holt neue Version + Abhaengigkeiten) ──────
REM  Funktioniert, wenn die App per GitHub bezogen wurde (Ordner ist ein git-Repo).
setlocal
cd /d "%~dp0"

where git >nul 2>nul
if errorlevel 1 (
  echo [HINWEIS] Git ist nicht installiert oder dieser Ordner ist kein Repo.
  echo           Dann gibt es Updates nur als neue Datei/ZIP vom Absender.
  pause & exit /b 1
)
if not exist ".git" (
  echo [HINWEIS] Kein git-Repo hier. Update nur ueber neue Datei/ZIP moeglich.
  pause & exit /b 1
)

echo [1/3] Lokale Aenderungen sichern (falls vorhanden)...
git stash --include-untracked >nul 2>nul

echo [2/3] Neueste Version holen...
git pull --rebase
if errorlevel 1 ( echo [FEHLER] git pull fehlgeschlagen. & pause & exit /b 1 )

echo [3/3] Abhaengigkeiten aktualisieren...
if exist "venv\Scripts\python.exe" (
  venv\Scripts\python.exe -m pip install -r requirements.txt
) else (
  echo [HINWEIS] Keine venv gefunden - bitte setup.bat ausfuehren.
)

echo.
echo ===== Update fertig =====
echo  App neu starten ^(start.bat / start_app.bat^), dann Strg+F5 im Browser.
echo.
pause
