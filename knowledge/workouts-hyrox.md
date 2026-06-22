# Hyrox-Einheiten

Hyrox = **8 × 1 km Laufen**, jeweils gefolgt von einer Station. Das Rennen wird nicht von
der reinen Lauf- oder Kraftleistung entschieden, sondern von der **Wiederholbarkeit unter
Ermüdung** und sauberen **Übergängen (Roxzone)**.

## Die 8 Stationen (Renn-Reihenfolge)

| # | Station | Maß (Open/Pro Herren) | Limiter |
|---|---|---|---|
| 1 | SkiErg | 1000 m | Technik/Atmung |
| 2 | Sled Push | 50 m (Open 102 kg / Pro 152 kg inkl. Schlitten) | Beinkraft, Atmung |
| 3 | Sled Pull | 50 m (Open 78 kg / Pro 103 kg) | Rücken, Grip |
| 4 | Burpee Broad Jumps | 80 m | **Ganzkörper unter Ermüdung** |
| 5 | Rowing | 1000 m | Pacing, Atmung |
| 6 | Farmers Carry | 200 m (Open 2×24 kg / Pro 2×32 kg) | Grip, Rumpf |
| 7 | Sandbag Lunges | 100 m (Open 20 kg / Pro 30 kg) | Beine, Balance |
| 8 | Wall Balls | 100 (Open 6 kg / Pro 9 kg, Ziel 3,0 m) | Beine + Atmung am Limit |

> Maße können je nach Saison/Division variieren – vor der Anmeldung offizielle Werte prüfen.

## Kernprinzip: Compromised Running

Die Läufe erfolgen **mit müden Beinen** nach jeder Station. Details und Physiologie in
`compromised-running.md`. Trainingskonsequenz: Laufen und Stationen **gekoppelt** trainieren,
nicht nur isoliert.

### Schlüssel-Session: Run–Station-Kombis

Struktur-Beispiel (Runden=4):
- item `1000m @ Hyrox-Pace`
- item `50m Sled Push`
- item `15 Wall Balls`
- rest `60s` (Roxzone-Übergang üben)

→ trainiert genau den Übergang Station→Laufen, der im Rennen Zeit kostet.

### „Pfas" / Run-after-Station-Reize

Kurze, intensive Stationsarbeit unmittelbar vor einem Lauf, um den Beineinbruch zu simulieren:
- 20 Wall Balls → sofort 400 m schnell, 4–6 ×.
- Sled Push 25 m → 200 m Lauf, mehrfach.

## Stationsspezifisches Training

**Sled Push/Pull (oft die größten Zeitfresser):**
- Schwerer Sled über kurze Distanzen, niedrige Position, kurze schnelle Schritte.
- 6–8 × 12,5–25 m mit renn­nahem/höherem Gewicht, vollständige Pause.

**Wall Balls (Endstation, am Limit):**
- Unbroken-Kapazität bauen: Sätze von 25–50 ohne Absetzen, sauberer Ziel-Höhe.
- Atemrhythmus koppeln (ausatmen am Wurf).

**Burpee Broad Jumps (dein genannter Schwachpunkt):**
- Effizienz vor Tempo: flacher Step-down, weiter Sprung, ökonomische Atmung.
- Vorermüdungs-Reiz: 10 BBJ nach Sled, dann 200 m Lauf – Technik unter Müdigkeit halten.

**Farmers Carry / Lunges:** Grip- und Rumpfausdauer, Carries über 100–200 m schwer.

## Kraft für Hyrox

| Übung | Zweck |
|---|---|
| Kniebeuge / Frontkniebeuge | Sled, Lunges, Wall Balls |
| Kreuzheben / RDL | Sled Pull, Rückenausdauer |
| Ausfallschritte (gewichtet) | Sandbag Lunges |
| Schulterdrücken / Thruster | Wall Balls, SkiErg |
| Farmers Walk / Carries | Grip, Rumpf |

Maximalkraft in der Grundlage (>80 % 1RM), Kraftausdauer + Spezifik im Aufbau, Erhalt im
Taper (siehe `periodization.md`). e1RM-Verlauf trackt das Tool unter „Kraft" (`strength.py`).

## Hyrox-spezifische „Simulation"

Halb- oder Voll-Simulation (4 oder 8 Stationen) in Renn-Reihenfolge, gegen die Uhr –
liefert Stationssplits und die größten Verlustquellen (Athlete.AI: Reiter „Leistung" →
Hyrox, `hyrox.py`). Sparsam einsetzen (sehr ermüdend), v. a. in der Schärfungsphase.

---

### Quellen
- Offizielle Hyrox-Regularien (Stationsmaße/Divisionen) – vor Anmeldung verifizieren.
- Hinshaw (Aerobic Capacity) – Compromised Running, Hybrid-Intervalle.
- Coffey & Hawley – Concurrent Training / Interferenz-Management.
