# Athlete.AI

Private Trainings-Software für **Hyrox + Marathon**: importiert Strava- & Garmin-Daten,
berechnet Form/Readiness, plant Einheiten, analysiert Schwächen und sagt Wettkampfzeiten voraus.
Läuft komplett lokal (SQLite + Flask), keine Cloud nötig.

## Projektstruktur

```
athlete-ai/
├── backend/         Python: Server, Import, Analyse, Logik
│   ├── api_server.py      Flask-Server + alle API-Endpunkte (Start hier)
│   ├── app.py             optional: App-Fenster (pywebview) statt Browser
│   ├── database.py        SQLite-Schema + alle DB-Funktionen
│   ├── import_all.py      Sammel-Import (Strava + Garmin) + Auto-Erfassung
│   ├── strava_import.py / strava_auth.py     Strava
│   ├── garmin_import.py / garmin_web.py      Garmin (Import + Login/MFA)
│   ├── dedup.py           Strava/Garmin-Duplikate bereinigen
│   ├── metrics.py         CTL/ATL/TSB, Trainingslast, Readiness
│   ├── analysis.py        Einzel-Einheit (HF-Drift, Zonen, Pace-Zerfall, HF-Erholung)
│   ├── diagnose.py        Limiter-Hypothesen (Beine/Laktat/Pacing …)
│   ├── trends.py          aerobe Effizienz (Pace bei HF über Zeit)
│   ├── predict.py         Renn-Prognose (Riegel) + Ziel-Abgleich
│   ├── interference.py    Belastung getrennt nach Disziplin
│   ├── bestefforts.py     schnellste 5k/10k/HM-Abschnitte aus Läufen
│   ├── performance.py     VO2max, Wettkampfzeiten, Bestwerte
│   ├── strength.py        Krafttraining (Sätze, e1RM, Progression)
│   ├── hyrox.py           Hyrox-Stationen, Benchmarks, Schwachstellen
│   ├── tests.py           Leistungstests → Zonen-Autoupdate
│   ├── explain.py         kontextuelle Erklärungen (ⓘ im Dashboard)
│   ├── planner.py         Tagesvorschlag + Re-Planung
│   ├── seed_plan.py / seed_knowledge.py      Saisonplan + Wissensbasis
│   ├── calendar_sync.py   Google-Kalender-Sync (optional)
│   ├── telegram_bot.py    befehlsbasierter Bot (optional)
│   └── applog.py          strukturiertes Logging
├── frontend/        dashboard.html  (das gesamte Web-Dashboard)
├── data/            training.db, logs/, import.log, Reports
├── venv/            Python-Umgebung
├── .env             Zugangsdaten (Strava/Garmin/Telegram) – NICHT teilen
├── requirements.txt
├── start.bat        Server starten + Browser öffnen
├── start_app.bat    als App-Fenster starten
├── run_import.bat   Import (für den Aufgabenplaner)
├── README.md        diese Datei
└── SETUP_GUIDE.md   ausführliche Einrichtung
```

## Schnellstart

1. **Starten:** Doppelklick auf `start.bat` → Dashboard öffnet sich unter http://localhost:5000
   (oder `start_app.bat` für ein eigenes App-Fenster).
2. **Daten holen:** im Dashboard oben **⬇ Import** (Strava + Garmin, Zeitraum wählbar).
   Beim ersten Garmin-Login öffnet sich ein Login-/MFA-Fenster.
3. **Täglich:** Morgen-Check ausfüllen, Plan ansehen, Einheiten bewerten (★).

Details und Erstkonfiguration (.env, Strava-App, Garmin, Google, Telegram, Aufgabenplaner)
stehen in `SETUP_GUIDE.md`.

## Wichtig

- **Starte immer aus dem Projekt-Stammordner** (die `.bat` tun das automatisch).
  Manuell: `venv\Scripts\python.exe backend\api_server.py`
- Alle Pfade sind an den Dateispeicherort gekoppelt – die Datenbank liegt fest in `data\`.
- Der Server muss laufen, solange du das Dashboard nutzt.
