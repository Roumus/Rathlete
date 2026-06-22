# Trainingszonen & Feldtests

Genaue Zonen kommen aus **Feldtests**, nicht aus pauschalen Prozenten der maximalen
Herzfrequenz. Athlete.AI leitet HF-Zonen aus der **LTHR** (Laktatschwellen-Herzfrequenz)
ab und Pace-Zonen optional aus Renn-/Testzeiten (Daniels-VDOT-Logik).

## LTHR – die Bezugsgröße

LTHR ist die Herzfrequenz, die du in einem Wettkampf etwa **60 Minuten** halten kannst.
Sie ist für die Steuerung verlässlicher als die maximale HF, weil sie näher an der
trainingsrelevanten Schwelle liegt und sich mit der Form verschiebt.

### Lauf-HF-Zonen (Friel, 7 Zonen, % der LTHR)

| Zone | Name | % LTHR | Zweck | Gefühl |
|---|---|---|---|---|
| 1 | Recovery | < 81 % | Aktive Erholung, Auf-/Ablaufen | sehr leicht, könnte ewig reden |
| 2 | Aerob | 81–89 % | Grundlage, Fettstoffwechsel | leicht, ganze Sätze |
| 3 | Tempo | 90–93 % | muskuläre Ausdauer | mittel, kurze Sätze |
| 4 | Sub-Schwelle | 94–99 % | Laktattoleranz | hart, wenige Worte |
| 5a | Schwelle | 100–102 % | Schwellenverschiebung | sehr hart, ~60-min-Renntempo |
| 5b | VO2max | 103–106 % | maximale Sauerstoffaufnahme | extrem hart, 3–8 min |
| 5c | Anaerob | > 106 % | neuromuskuläre Power, Speed | maximal, < 3 min |

> Athlete.AI nutzt intern ein kompakteres Zonenmodell (`metrics.py`, `get_setting("hr_zones")`).
> Die Friel-Logik darüber ist die methodische Referenz; Z3/Z4 oben entsprechen dem
> „grauen Bereich", den polarisiertes Training (siehe `load-management.md`) bewusst meidet.

## Lauf-Pace-Zonen (Daniels / VDOT)

Wenn eine Renn- oder Testzeit vorliegt, lassen sich Pace-Zonen ableiten:

| Zone | Name | Beschreibung | Ableitung aus Schwellen-Pace |
|---|---|---|---|
| E | Easy | Alltagsläufe, Long Run | Schwelle + 50–70 s/km |
| M | Marathon | Marathon-Renntempo | Schwelle + 15–25 s/km |
| T | Threshold | Tempoläufe, Cruise-Intervalle | ~60-min-Renntempo (≈ Schwelle) |
| I | Interval | VO2max-Entwicklung | Schwelle − 15–20 s/km, 3–5-min-Wdh. |
| R | Repetition | Speed, Ökonomie | Schwelle − 25–35 s/km, kurze Wdh. |

### Angewendet auf das Ziel sub-4:00-Marathon

- **Marathon-Pace (MP):** 4:00:00 / 42,195 km = **5:41/km** (Ziel-Renntempo).
- Daraus geschätzte **Schwellen-Pace:** MP − ~20 s = **≈ 5:20/km**.
- **Easy-Pace:** Schwelle + ~60 s = **≈ 6:20–6:40/km**.
- **Intervall-Pace (VO2max):** Schwelle − ~18 s = **≈ 5:00/km** für 3–5-min-Wiederholungen.

Diese Werte sind ein **Startpunkt**. Sobald ein Feldtest oder Wettkampf vorliegt,
werden die Zonen über den Reiter „Leistung" → Tests automatisch aktualisiert (`tests.py`).

## Feldtest-Protokolle

### Lauf: 30-Minuten-Schwellentest (LTHR + Schwellen-Pace)

1. 15 min locker einlaufen (Z1–Z2).
2. **30 min** im härtesten gleichmäßig haltbaren Tempo (Renn-Effort, allein, flach).
3. **Durchschnitts-HF der letzten 20 min = LTHR**; Durchschnitts-Pace ≈ Schwellen-Pace.
4. 10 min auslaufen.

Die letzten 20 min werden gewertet, um Anfangs-Pacingfehler auszuschließen.

### Kürzerer Check: Cooper-/3-km-Test

3-km-Zeitfahren all-out → grobe VO2max-/VDOT-Schätzung; nützlich als regelmäßiger
Verlaufsmarker, weniger präzise als der 30-min-Test für die Schwelle.

### Wann erneut testen

- Alle **6–8 Wochen** in Grundlagen-/Aufbauphasen.
- **Nach** einer Erholungswoche (ausgeruht).
- Wenn das empfundene Anstrengungsniveau nicht mehr zu den vorgegebenen Zonen passt.

## Hyrox: Zonen sind kontextabhängig

In Hyrox laufen die 8×1 km **unter Vorermüdung** (siehe `compromised-running.md`).
Die „frische" Schwellen-Pace ist daher nicht das Renntempo – Hyrox-Lauftempo liegt
typischerweise **30–60 s/km langsamer** als die frische 1-km-Pace, abhängig von der
Stationsbelastung davor. Steuere Hyrox-spezifische Läufe primär über **RPE** und die
Wiederholbarkeit nach Vorbelastung, nicht über frische Pace-Zonen.

---

### Quellen
- Joe Friel, *The Triathlete's / Cyclist's Training Bible* – LTHR-Zonenmodell, 30-min-Test.
- Jack Daniels, *Daniels' Running Formula* – VDOT, E/M/T/I/R-Paces.
- Hinshaw (Aerobic Capacity / Hyrox) – kompromittiertes Laufen, RPE-Steuerung unter Ermüdung.
