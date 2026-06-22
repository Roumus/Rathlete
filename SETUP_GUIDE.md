# Athlete.AI – Einrichtung & Bedienung

Lokale Trainings-Software für Hyrox + Marathon. Alles läuft auf deinem Rechner
(SQLite-Datei + Flask-Server), keine Cloud. Diese Anleitung beschreibt den
aktuellen Stand mit der Ordnerstruktur `backend / frontend / data`.

---

## 1. Voraussetzungen / Installation

```bat
cd C:\Users\hofmannr\Documents\athlete-ai
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

Kernpakete: `garminconnect`, `curl_cffi`, `requests`, `flask`, `flask-cors`, `python-dotenv`.
Optional: `pywebview` (App-Fenster), `google-api-python-client` & Co. (Kalender-Sync).

---

## 2. Zugangsdaten – `.env` (im App-Daten-Ordner)

**Neu:** Datenbank und `.env` liegen nicht mehr im Code-Ordner, sondern an einem
OS-typischen App-Ort (Windows `%LOCALAPPDATA%\AthleteAI`), damit das Tool weitergegeben
werden kann. Beim ersten Start wird der Ordner samt leerer `.env`-Vorlage automatisch
angelegt; vorhandene Daten aus dem Projektordner werden einmalig dorthin migriert.

Am einfachsten pflegst du die Zugänge **im Dashboard → Einstellungen → „Zugangsdaten (.env)"**
(Felder ausfüllen oder bestehende `.env` per „einfügen" übernehmen). Alternativ direkt die
Datei `%LOCALAPPDATA%\AthleteAI\.env` bearbeiten. Inhalt:

```
STRAVA_CLIENT_ID=123456
STRAVA_CLIENT_SECRET=...
STRAVA_REFRESH_TOKEN=        # füllt strava_auth.py
GARMIN_EMAIL=deine@email.de
TELEGRAM_BOT_TOKEN=          # optional
TELEGRAM_ALLOWED_CHAT=       # optional
```

### Strava einmalig autorisieren
1. https://www.strava.com/settings/api → App anlegen (Callback-Domain `localhost`).
2. Client ID/Secret in `.env`.
3. Browser: `https://www.strava.com/oauth/authorize?client_id=DEINE_ID&response_type=code&redirect_uri=http://localhost&approval_prompt=force&scope=activity:read_all`
4. `code` aus der Redirect-URL kopieren, dann (aus dem Stammordner):
   `venv\Scripts\python.exe backend\strava_auth.py --code DEIN_CODE`
   → speichert den Refresh-Token in `.env`.

### Garmin
Kein Eintrag nötig außer `GARMIN_EMAIL`. Der erste Login (Passwort + ggf. MFA)
läuft bequem über das Dashboard (Import-Knopf öffnet ein Login-Fenster) oder per Konsole:
`venv\Scripts\python.exe backend\import_all.py --garmin --days 7`.
Danach ist ein Token gespeichert – künftige Importe brauchen keinen Login.

---

## 3. Starten

- **`start.bat`** – startet den Server (`backend\api_server.py`) und öffnet das
  Dashboard unter http://localhost:5000.
- **`start_app.bat`** – startet als eigenes App-Fenster (benötigt `pywebview`).
- Manuell: `venv\Scripts\python.exe backend\api_server.py`

> Immer aus dem **Stammordner** starten (die `.bat` erledigen das). Der Server
> muss laufen, solange das Dashboard genutzt wird.

---

## 4. Daten importieren

- **Im Dashboard:** oben Zeitraum wählen (1–90 Tage) und **⬇ Import** (Strava + Garmin).
  Verlangt Garmin einen Login, öffnet sich automatisch ein Login-/MFA-Fenster.
  Der Hyrox-Ladescreen zeigt den Fortschritt.
- **Automatisch täglich** (Windows-Aufgabenplaner, vor den Coaches um 6:00):
  ```bat
  schtasks /Create /SC DAILY /ST 05:30 /TN "AthleteAI Import" /TR "C:\Users\hofmannr\Documents\athlete-ai\run_import.bat"
  ```
- Strava läuft ohne Interaktion; Garmin braucht einen gespeicherten Token.
- Importprotokoll: `data\import.log`; strukturierte Läufe: `venv\Scripts\python.exe backend\applog.py 2`.

---

## 5. Das Dashboard (Reiter)

- **Übersicht:** Ziele, Readiness (inkl. Morgen-Check), Form (CTL/ATL/TSB), letzte Nacht,
  Morgen-Check-Eingabe, Wochenreport, Trainingsplan, Fitness-Verlauf,
  Belastung nach Disziplin (Interferenz), HRV/Schlaf, letzte Aktivitäten (★ bewerten / ⌕ Diagnose).
- **Kalender:** Monatsansicht; Tag anklicken → planen, verschieben, blockieren,
  Tagesvorschlag, strukturierte Intervalle, 📋 Soll-Ist je Intervall.
  Bei strukturierten Einheiten: **⌚** lädt das Workout als `.fit` herunter
  (auf die Garmin-Uhr kopieren), **⬆️** sendet es direkt an Garmin Connect
  (braucht gespeicherten Garmin-Login; sonst öffnet sich der Login-Dialog).
  Optionale Pace-Marker (z. B. `@ MP` im Intervalltext) über das Setting
  `pace_markers` als JSON, z. B. `{"MP":341,"HMP":320}` (Sekunden/km).
- **Kraft:** Sätze erfassen, e1RM-Bestwerte + Trend.
- **Leistung:** Renn-Prognose (Riegel) + Best-Efforts-Scan, aerobe Effizienz,
  Tests (→ Zonen-Update), Hyrox (Stationen-Splits & Schwachstellen),
  VO2max/Wettkampfzeiten (manuell ergänzbar, löschbar, wiederherstellbar).
- **Erkenntnisse:** Beobachtungen + Limiter-Hypothesen, Verletzungs-/Niggle-Log.
- **Einstellungen:** Athleten-Werte (maxHF, LTHR, FTP, Gewicht), Ziele verwalten,
  Import-Knöpfe, Google-Kalender-Sync.
- **Wissen:** wissenschaftliche Grundlage jeder Berechnung (mit Quellen).

---

## 6. Geplante „Coaches" (Cowork-Tasks)

- **Daily Coach** (6:00): Import anstoßen + Readiness/Tagesempfehlung.
- **Fueling Coach** (6:30): Verpflegung passend zur heutigen Belastung.
- **Session-Analyst** (20:00): Auswertung der heutigen Einheit + Erinnerung zum Bewerten.
- **Periodisierungs-Planer** (So 18:00): Wochen-Review + Anpassungsvorschläge.

Laufen nur, wenn die Cowork-App geöffnet ist. Berichte erscheinen als Benachrichtigung.

---

## 7. Optionale Integrationen

- **Google-Kalender-Sync** (Einstellungen-Reiter): Plan → Google-Kalender → iPhone.
  Einrichtung (OAuth-Desktop-Client → `backend\google_credentials.json`) steht in `backend\calendar_sync.py`.
- **Telegram-Bot** (befehlsbasiert, ohne KI): `venv\Scripts\python.exe backend\telegram_bot.py`.
  Befehle: `/heute /form /readiness /plan /woche /pr /diagnose /kraft /hyrox /test /ziele`.

---

## 8. Troubleshooting

| Problem | Lösung |
|---|---|
| Dashboard bleibt bei „Laden…" | F12 → Konsole, erste rote Zeile prüfen; Server neu starten |
| „Import-Problem" | Im Dashboard „Details" / `backend\applog.py 2`; Strava-Token via `strava_auth.py` erneuern |
| Garmin 429 / Login | später erneut; MFA über das Login-Fenster eingeben |
| `UnicodeEncodeError` (Konsole) | `set PYTHONUTF8=1` (in den `.bat` bereits gesetzt) |
| Port 5000 belegt | in `backend\api_server.py` Port ändern |

---

## 9. Datensicherung, Übertragung & Verteilung

- **Speicherort der Daten:** `%LOCALAPPDATA%\AthleteAI\` (DB, `.env`, Logs). Im Dashboard
  unter Einstellungen → „Datenbank & Speicherort" siehst du den genauen Pfad.
- **Sichern/Übertragen:** im Dashboard **„Datenbank exportieren"** lädt `training.db` herunter;
  auf einem anderen System **„Datenbank importieren"** (die vorhandene wird vorher automatisch gesichert).
- **Verteilung an andere:** Es genügt, den **Code-Ordner** (ohne `data\`/`.env`) weiterzugeben.
  Beim ersten Start legt die App den eigenen Daten-Ordner + leere `.env` an; jeder Nutzer
  trägt seine Zugänge über das Dashboard ein.

## 10. Server / Raspberry Pi

Setze die Umgebungsvariable **`ATHLETE_DATA_DIR`** auf einen festen Pfad (z. B. ein
Netzlaufwerk oder Pi-Verzeichnis), dann liegen DB/`.env`/Logs dort statt im lokalen AppData:

```bash
ATHLETE_DATA_DIR=/srv/athlete-ai/data  python backend/api_server.py
```

So können mehrere Geräte denselben Datenstand nutzen bzw. die App zentral auf einem Pi laufen.
Der Code ist pfad-portabel (alles relativ zu `ATHLETE_DATA_DIR` bzw. App-Ort).
