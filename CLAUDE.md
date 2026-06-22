# Athlete.AI – Orientierung für Claude-Sessions

Lokale Trainings-App (Hyrox + Marathon) für **einen** Athleten (Roman). Läuft komplett
lokal: **Flask + SQLite**, kein Cloud-Backend. Frontend = statisches HTML/JS, per Chart.js
+ Leaflet (CDN). Kein KI-Call im Betrieb – alle Auswertungen sind regelbasiert.

## Starten / Betrieb
- `start.bat` → Server (`backend/api_server.py`) auf http://localhost:5000, öffnet Dashboard.
- Routen: `/` = Landing, `/app` = Dashboard, `/assets/<datei>` = JS/CSS, `/api/...` = JSON.
- **Nach Backend-Änderung: Server neu starten.** Nach Frontend-Änderung: **Strg+F5** (Hard-Reload, CDN/Module-Cache umgehen). DB-Migrationen laufen beim Start automatisch (`init_db`).

## Daten (wichtig!)
- DB/`.env`/Logs liegen in **`%LOCALAPPDATA%\AthleteAI\`** (NICHT im Projekt). `backend/appdata.py`
  löst das auf (`ATHLETE_DATA_DIR` überschreibt). Das alte `data/` ist entfernt.
- Kern-Tabellen: `activities` (Strava/Garmin), `daily_metrics` (HRV/Schlaf/RHF/BodyBattery/
  **training_readiness/recovery_min/training_status**), `planned_workouts` (Plan, `steps_json`,
  `actuals_json`, `matched_activity_id`), `goals`, `session_feedback`, `injuries`, `morning_check`,
  `performance_log` (VO2max, Renn-/Best­zeiten), `strength_sets`, `hyrox_sims`, `fitness_tests`,
  `activity_analysis` (gecachte Stream-Analyse), `athlete_settings` (Key/Value, JSON), `import_log`.

## Datenfluss (Regelkreis)
Import (`import_all.py` → `strava_import`/`garmin_import`) → `activities`/`daily_metrics`
→ `metrics.py` (CTL/ATL/TSB, **acwr()**, readiness inkl. Garmin Training Readiness)
→ `planner.suggest_workout` (Phase, Readiness, **ACWR/Deload/Verletzung**, echte Paces)
→ Kalender/Plan → Ausführung → `matcher.auto_match` (Plan↔Aktivität) → `diagnose`/`analysis`
(Decoupling, hrr60, Zonen, Splits) → fließt zurück in Readiness/Vorschläge.

## Backend-Module (eine Zeile je Datei)
- `api_server.py` – alle Flask-Routen (groß; lazy-importiert Spezialmodule in Endpoints).
- `appdata.py` – Speicherort/Bootstrap/Migration, `.env`-Verwaltung.
- `database.py` – Schema, Migrationen, alle DB-Zugriffe.
- `metrics.py` – `activity_load`, CTL/ATL/TSB (`compute_fitness`), `acwr()`, `readiness()`.
- `planner.py` – **Tagesvorschlag** (`suggest_workout`), Paces (`athlete_paces`), `prefs()`,
  `propose_replan`. ← **Hier sitzt die Trainingsplanung.**
- `matcher.py` – verknüpft erledigte Plan-Einheiten mit Aktivitäten (Auto-„done").
- `analysis.py` – Strava-Streams: Splits, Decoupling, Zonen, Höhe/Temp; cached in `activity_analysis`.
- `diagnose.py` – Limiter-Hypothesen aus Objektiv + Feedback.
- `workoutinfo.py` – Segmente/Brief/Strava-Notiz; **`parse_description`/`blocks_for`** (Freitext→Blöcke).
- `fitexport.py` – `parse_duration`/Pace/HR-Parser, **`build_fit`** (.fit) + **`build_garmin_workout_json`**.
- `predict.py` – Riegel-Prognose; `performance.py` – Auto-Erfassung Wettkampfzeiten/VO2max.
- `strength.py`, `hyrox.py`, `tests.py`, `interference.py`, `bestefforts.py`, `explain.py`.
- `telegram_bot.py` – befehlsbasierter Bot (kein KI). Selbsttest: `python backend/telegram_bot.py --test`.
- `calendar_sync.py`, `garmin_web.py` (Login/MFA), `seed_plan.py`/`seed_knowledge.py`.

## Frontend (modular, in Ladereihenfolge in dashboard.html)
`core.js` (Helpers get/postJSON/toast, **iso()=lokal**, Tab-Dispatch) → `data.js` (Leistung/
Kraft/Tests/Erkenntnisse) → `feedback.js` (**openActivity**-Drawer + Analyse-Charts) →
`dashboard.js` (Übersicht/Charts/Fitness) → `settings.js` (Einstellungen/**planner_prefs**/Ziele/
Import) → `calendar.js` (**Kalender, openWorkout-Drawer, Segment-Blöcke `dwRenderSegs`/`parseSeg`,
Woche planen, Drawer-Infra `closeDrawer`**) → `main.js` (Knowledge, Render `main()`, Boot + die
abschließenden `bootInit();loadLocations();main();`).
- `landing.html` (eigene Datei, eigenes JS), `app.css` (gesamtes Styling).
- **Konvention:** Funktionen sind global (hoisted) → Reihenfolge der Definition egal. Nur
  Top-Level-AUSFÜHRUNG (Boot-Aufrufe) muss zuletzt = `main.js`. Konkatenation der 7 Dateien
  == ehemalige `app.js` (byte-identisch beim Split).

## Schlüssel-Konventionen
- `steps_json` = `[{rounds:int, rest:str, items:[str]}]`; items frei (z. B. `"3min @ 4:15/km"`).
- `pace_markers` (Setting, JSON `{"MP":341,...}`) – von `athlete_paces` gepflegt, vom Export genutzt.
- `planner_prefs` (Setting) – Verfügbarkeit, `readiness_mode`, `max_shift_days`, `freeze_next_hours` …
- Datumsangaben: lokal (`iso()` ist bewusst NICHT UTC).

## ⚠ Sandbox-Gotcha (sehr wichtig für Verifikation)
Der Linux-Sandbox-**Mount liest große/kürzlich editierte Dateien oft abgeschnitten** (EOF fehlt).
Folge: `node --check`/`py_compile` schlägt mit „unexpected end / unterminated" **am Dateiende**
fehl, obwohl die echte Datei korrekt ist. **Bash-Writes persistieren** dagegen in den echten Ordner.
Vorgehen: zur Verifikation entweder (a) das Read-Tool (autoritativ) nutzen, (b) Logik als
Standalone-Snippet `node --check`/`py_compile`, oder (c) Datei rekonstruieren (truncierter Kopf +
autoritativer Tail). Niemals committen, was nicht so geprüft wurde.

## Tests
`venv\Scripts\python.exe -m pytest` (Ordner `tests/`, isolierte Test-DB via `ATHLETE_DATA_DIR`).

## Trainingsplaner – Stand & Offenes
Vorhanden: Tagesvorschlag (`suggest_workout`), ACWR/Deload/Verletzungs-Guardrails, Tages-Constraints
(Verfügbarkeit/Ort, `day_constraints`-Setting), Plan-Neuausrichtung bei Abweichung (`realign_from`,
Button „♻ Ausrichten"), **rollierender Wochen-Generator** (`generate_week` + Defizit-Gewichtung
`recent_profile`/`pick_focuses`, Button „🧠 Woche generieren") und Ist-Aktivitäten im Kalender
(`/api/activities-range`, auto-Flag an `planned_workouts` für generierte Einheiten).
Offen/feiner: echte Progression über Wochen (Volumen-Rampe), workout-typ-bewusstes Matching
(`matcher.py`), „move statt downgrade" beim Realign, Gewichtung verfeinern (Zonen-Soll-Ist je Phase).
Relevante Stellen: `planner.py`, `api_server` (`/api/generate-week`, `/api/realign`, `/api/suggest`),
`calendar.js`, `planner_prefs`, `knowledge/periodization.md`.
