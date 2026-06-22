# Athlete.AI – Einrichtung (für Tester)

Eine lokale Trainings-App für Laufen & Hyrox. **Alles läuft auf deinem eigenen Rechner** – keine Cloud, deine Daten verlassen die Maschine nicht.

Es gibt zwei Wege. Wähle einen.

---

## Weg A – Fertige App (am einfachsten)

Wenn du eine Datei **`AthleteAI.exe`** bekommen hast:

1. Datei in einen beliebigen Ordner legen (z. B. Desktop).
2. Doppelklick auf **`AthleteAI.exe`**.
   - Beim ersten Start fragt Windows-Defender evtl. nach (unsignierte App) → „Weitere Informationen" → „Trotzdem ausführen".
3. Es öffnet sich ein App-Fenster. Ein kurzer **Onboarding-Dialog** fragt nach max. Herzfrequenz, Ruhepuls und deinem Hauptziel. Fertig.

> Die App legt ihre Datenbank automatisch unter `%LOCALAPPDATA%\AthleteAI` an. Zum Deinstallieren: `.exe` löschen und diesen Ordner entfernen.

---

## Weg B – Aus dem Quellcode (wenn du den Projektordner bekommen hast)

**Voraussetzung:** [Python 3.10+](https://www.python.org/downloads/) installieren – beim Installer **„Add python.exe to PATH"** anhaken.

1. Doppelklick auf **`setup.bat`** → legt die Umgebung an und installiert alles (einmalig, ein paar Minuten).
2. Doppelklick auf **`start.bat`** (Browser) **oder** **`start_app.bat`** (eigenes Fenster).
3. Onboarding-Dialog ausfüllen. Fertig.

---

## Daten verbinden (Garmin / Strava)

Gehe in der App auf **Einstellungen → Import**.

### Garmin (empfohlen, am einfachsten)
- Auf **„Garmin importieren"** klicken. Beim ersten Mal erscheint ein **Login-Fenster** (E-Mail + Passwort, ggf. MFA-Code aus E-Mail/App).
- Danach merkt sich die App den Login – kein erneutes Passwort nötig.
- Dein Passwort wird **nicht** gespeichert.

### Strava (optional, etwas mehr Aufwand)
Strava braucht eine eigene kostenlose API-App:
1. https://www.strava.com/settings/api öffnen → „Create App" (beliebiger Name, Authorization Callback Domain: `localhost`).
2. Du bekommst **Client ID** und **Client Secret**.
3. Diese in die Datei `%LOCALAPPDATA%\AthleteAI\.env` eintragen (öffnet sich mit dem Editor):
   ```
   STRAVA_CLIENT_ID=deine_id
   STRAVA_CLIENT_SECRET=dein_secret
   STRAVA_REFRESH_TOKEN=dein_refresh_token
   ```
4. Den Refresh-Token einmalig über den Strava-OAuth-Flow holen (Anleitung im Strava-Entwicklerportal).

> Nur Garmin reicht völlig zum Testen. Strava ist optional.

---

## Was du testen kannst

- **Dashboard**: Form (CTL/ATL/TSB), Readiness, letzte Aktivitäten mit Karten & HF-Zonen.
- **Kalender**: geplante Einheiten anklicken (Detail-Drawer mit Intervallen, Pace/HF-Zielen), Wochen-Last + ACWR, „🧠 Woche generieren", „♻ Ausrichten".
- **Auto-Regelkreis**: plant beim Start automatisch die kommende Woche (in Einstellungen abschaltbar).
- **Verletzung/Blockaden eintragen** und schauen, wie sich der Plan anpasst.

## Wenn etwas klemmt
- App startet nicht (Weg A): Datei `AthleteAI.exe` aus einem Ordner mit Schreibrechten starten; Defender-Ausnahme setzen.
- Import hängt: oben im Lade-Fenster gibt es „Im Hintergrund weiterlaufen" – die Daten erscheinen automatisch.
- Feedback/Bugs: Screenshot + kurze Beschreibung an mich. 🙏
