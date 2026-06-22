# Weitergabe an eine Testperson – Anleitung (für Roman)

Ziel: Jemand anderes testet die App mit **eigenen** Daten, ohne deine Geheimnisse zu bekommen.

> ⚠️ **Wichtig vorab:** Gib **niemals** den Ordner `venv\`, die Datei `.env` oder `coach_data\` weiter – die `.env` enthält deine Strava-/Garmin-Zugänge. Die Skripte unten schließen das automatisch aus.

---

## Welcher Weg passt?

| Weg | Aufwand für dich | Aufwand für die Testperson | Wann |
|---|---|---|---|
| **A · `.exe`** | mittel (1× bauen) | minimal (Doppelklick) | nicht-technische Person, Windows |
| **B · Quellcode-ZIP** | gering (1 Klick) | Python installieren + `setup.bat` | technik-affine Person |
| **C · GitHub** | mittel (Repo anlegen) | `git clone` + `setup.bat` | wenn ihr gemeinsam weiterentwickelt |

---

## Weg A – fertige `.exe` (am bequemsten für den Tester)

1. Bei dir einmalig: `setup.bat` (falls noch nicht geschehen), dann **`build_exe.bat`**.
2. Ergebnis: **`dist\AthleteAI.exe`**.
3. **Nur diese eine Datei** weitergeben (z. B. WeTransfer/USB). Sie enthält keine Daten und keine Geheimnisse – die Testperson startet mit leerer DB.
4. Schick zusätzlich `FRIEND_SETUP.md` mit (oder den Abschnitt „Weg A" daraus).

> Hinweis: Unsignierte `.exe` → beim Tester meldet sich Windows-Defender („Weitere Informationen → Trotzdem ausführen"). Das ist normal.

---

## Weg B – Quellcode als ZIP (empfohlen für Technik-Affine)

1. **`package.bat`** doppelklicken → erzeugt **`AthleteAI_share.zip`** (sauber: ohne `venv`, `.env`, DB, Caches, Build-Reste).
2. Dieses ZIP weitergeben.
3. Die Testperson:
   - [Python 3.10+](https://www.python.org/downloads/) installieren (Häkchen „Add python.exe to PATH").
   - ZIP entpacken → **`setup.bat`** (einmalig) → **`start.bat`** (oder `start_app.bat`).
   - Der Onboarding-Dialog führt durch max. HF, Ruhepuls, Ziel. Garmin/Strava in den Einstellungen verbinden.

Die ausführliche Anleitung steckt schon als `FRIEND_SETUP.md` im ZIP.

---

## Weg C – GitHub (für gemeinsame Weiterentwicklung)

```bat
cd /d "%~dp0"
git init
git add .
git commit -m "Athlete.AI – erster Stand"
```

Die `.gitignore` ist bereits so gesetzt, dass **`venv/`, `.env`, `*.db`, `coach_data/`, `build/`, `dist/`** nicht hochgeladen werden. Danach das Repo auf GitHub pushen (privat empfohlen). Die Testperson: `git clone …` → `setup.bat` → `start.bat`.

**Sicherheits-Check vor dem ersten Push** (zeigt, was *nicht* ignoriert ist):
```bat
git status --ignored
```
In der Liste der zu committenden Dateien darf **keine** `.env` und **keine** `.db` auftauchen.

---

## Was die Testperson zum Verbinden braucht

- **Garmin:** nichts vorab – Login + MFA passieren beim ersten Import direkt im Fenster.
- **Strava (optional):** eigene kostenlose API-App auf <https://www.strava.com/settings/api> (Callback-Domain `localhost`), dann in den Einstellungen unter „Verbindungen → Strava verbinden" Client-ID/Secret eintragen und autorisieren.

> Nur Garmin reicht zum Testen völlig – Strava ist Kür.

---

## Updates an die Testperson ausliefern

Wie die Testperson neue Stände bekommt, hängt vom Weg ab:

| Weg | Update-Mechanismus |
|---|---|
| **A · `.exe`** | Neu bauen (`build_exe.bat`) und die neue `AthleteAI.exe` schicken. Kein Auto-Update. |
| **B · ZIP** | Neues `package.bat`-ZIP schicken; entpacken (überschreiben), `setup.bat` erneut laufen lassen falls neue Pakete. |
| **C · GitHub (empfohlen für Updates)** | Testperson führt **`update.bat`** aus → `git pull` + Pakete nachziehen → App neu starten. |

**Eingebaute Update-Benachrichtigung (optional, nur Weg C):**
1. In der Datei **`VERSION`** bei jeder Auslieferung die Nummer hochsetzen (z. B. Datum `2026.07.01`) und committen/pushen.
2. Der Testperson **einmalig** die Raw-URL eurer `VERSION`-Datei als Setting hinterlegen, z. B. per Konsole:
   ```bat
   curl -X POST http://localhost:5000/api/settings -H "Content-Type: application/json" ^
     -d "{\"update_check_url\":\"https://raw.githubusercontent.com/DEINUSER/DEINREPO/main/VERSION\"}"
   ```
3. Ab dann zeigt die App beim Start einen Hinweis **„🔄 Update verfügbar"**, sobald deine `VERSION` neuer ist. Die Testperson führt dann `update.bat` aus.

> Ohne gesetzte `update_check_url` ist die Prüfung still aus – es geht nichts nach außen.

---

## Datenschutz / Fairness
- Alles läuft lokal auf dem Rechner der Testperson; ihre Daten landen nirgends bei dir.
- Umgekehrt bekommt sie keine deiner Daten – die liegen in `%LOCALAPPDATA%\AthleteAI` und sind in keinem der Pakete enthalten.
