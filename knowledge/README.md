# Wissens-Referenz – Athlete.AI

Methodische Grundlage für die Trainingsplanung in **Marathon** (Frankfurt, sub-4:00)
und **Hyrox** (Düsseldorf). Diese Dateien ergänzen die Quellen-Datenbank im Reiter
„Wissen" um längere, lesbare Referenztexte – analog zu professionellen Coaching-Plattformen.

Die Inhalte sind auf etablierte Sportwissenschaft gestützt; die wichtigsten Quellen sind
am Ende jeder Datei genannt. Wo Athlete.AI eine Berechnung selbst durchführt, ist das
zugehörige Modul angegeben (z. B. `metrics.py`).

## Dateien

| Datei | Inhalt |
|---|---|
| `zones.md` | Trainingszonen (LTHR/Friel, Daniels-VDOT-Pace), Feldtests, Zonen-Pipeline |
| `load-management.md` | hrTSS, CTL/ATL/TSB, Form-Ziele zum Wettkampf, Ramp-Rate, Erholung |
| `periodization.md` | Saisonaufbau, Doppelziel Marathon→Hyrox, polarisiertes 80/20 |
| `workouts-running.md` | Lauf-Einheiten (Easy, Long, Tempo, Schwelle, VO2max) mit Struktur-Beispielen |
| `workouts-hyrox.md` | Hyrox-Stationen, Compromised Running, Sled/Wall-Balls/Burpees, Kraft |
| `compromised-running.md` | „Laufen unter Ermüdung" – Physiologie & gezieltes Training |
| `race-day.md` | Renntag: Pacing & Verpflegung Marathon + Hyrox-Strategie |

## Wichtiger Hinweis zur Anwendung

Zahlen wie LTHR, FTP oder Schwellen-Pace sind **individuell** und sollten aus einem
Feldtest stammen (Reiter „Leistung" → Tests, schreibt die Zonen automatisch fort,
`tests.py`). Pauschale Prozentwerte sind nur ein Startpunkt, bis Testdaten vorliegen.
