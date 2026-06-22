# Belastungssteuerung – hrTSS, CTL/ATL/TSB, Erholung

Ziel: Belastung quantifizieren, Ermüdung managen, Übertraining vermeiden und zum
Wettkampf in Form sein. Athlete.AI berechnet diese Größen selbst (`metrics.py`).

## Trainingslast pro Einheit – hrTSS

Da kein Powermeter im Spiel ist, nutzt Athlete.AI **hrTSS** (HF-basierter Training Stress
Score) statt eines Power-TSS oder des Strava-„suffer_score". Grundidee:

```
hrTSS = (Dauer_in_Stunden) × IF² × 100
IF (Intensitätsfaktor) ≈ Ø-HF der Einheit relativ zur LTHR (TRIMP-gewichtet)
```

- Eine Stunde **genau an der Schwelle** ≈ 100 hrTSS (Definitionsanker).
- Einheiten werden über die Zonen-Verweildauer gewichtet (`metrics.py`), nicht nur über
  die Roh-Ø-HF – so zählt ein hartes Intervalltraining mehr als ein gleich langer Dauerlauf.

Für **Kraft/Hyrox-Stationen** ohne saubere HF nutzt das Tool eine konservative
Dauer×RPE-Schätzung, damit diese Last nicht „verschwindet" (wichtig wegen Interferenz,
siehe unten).

## CTL – „Fitness" (chronische Last)

Gleitender, exponentiell gewichteter **42-Tage**-Schnitt der täglichen hrTSS.
Repräsentiert die angesammelte Fitness.

### Ramp-Rate (CTL-Zuwachs/Woche)

| Niveau | max. CTL-Zuwachs/Woche | Hinweis |
|---|---|---|
| Einsteiger | 3–5 /Tag | konservativ, Verletzungsschutz |
| Fortgeschritten | 5–7 /Tag | Standard |
| Ambitioniert | 7–10 /Tag | nur mit gutem Recovery-Monitoring |

Ein Ramp von ~7/Woche bedeutet ca. +50 hrTSS Wochenlast. **Schneller = höheres
Verletzungs-/Burnout-Risiko**, besonders beim Laufen wegen orthopädischer Last.

## ATL – „Ermüdung" (akute Last)

Gleitender **7-Tage**-Schnitt der täglichen hrTSS. Repräsentiert die frische Ermüdung.

## TSB – „Form" (Balance)

```
TSB = CTL − ATL
```

| TSB | Zustand | Bedeutung |
|---|---|---|
| +15 bis +25 | frisch / getapert | renn­bereit, hält nicht lange |
| +5 bis +15 | erholt | gut für Qualität / kleine Wettkämpfe |
| −10 bis +5 | neutral | normaler Trainingszustand |
| −10 bis −30 | ermüdet | Aufbau läuft, bald Erholung |
| < −30 | Overreaching | hohes Verletzungs-/Burnout-Risiko |

### Form-Ziele am Wettkampftag

| Event | Ziel-TSB | Taper-Länge |
|---|---|---|
| Marathon | +10 bis +20 | 14–21 Tage |
| Hyrox (Einzel) | +8 bis +18 | 7–12 Tage |
| B-/C-Wettkampf | 0 bis +10 | 3–7 Tage |

> Doppelziel-Hinweis: Liegen Marathon (25.10.) und Hyrox (~15.11.) nur ~3 Wochen
> auseinander, ist ein voller zweiter Taper unrealistisch. Strategie in
> `periodization.md`: Marathon als A-Peak, danach kurze Schärfung statt neuem Aufbau.

## Wochenlast nach Phase

| Phase | % der Spitzen-Wochenlast | Fokus |
|---|---|---|
| Grundlage (früh) | 60–70 % | Volumen aufbauen |
| Grundlage (spät) | 75–85 % | Volumen + erste Intensität |
| Aufbau | 90–100 % | Spitzenvolumen, renn­spezifisch |
| Peak | 85–95 % | Fitness halten, schärfen |
| Taper | 40–60 % | Volumen runter, Intensität halten |
| Erholungswoche | 50–60 % | alle 3–4 Wochen |

## Interferenz (Concurrent Training)

Laufen + Krafttraining gleichzeitig → das **Interferenz-Phänomen**: hartes Kraft- direkt
vor/nach hartem Lauftraining dämpft die aerobe Anpassung (und umgekehrt). Athlete.AI
zeigt das in der **Interferenz-Sicht** (`interference.py`). Praxis:

- Harte Läufe und schwere Beinkraft **nicht** in dasselbe enge Fenster legen (>6 h Abstand,
  besser an verschiedene Tage).
- In Marathon-Spitzenwochen Kraft auf **Erhalt** (1×/Woche) reduzieren.
- Hyrox-spezifische Stationsarbeit zählt als Last – im ACWR berücksichtigen, nicht ignorieren.

## Erholungs-Monitoring

### Objektiv (aus Garmin, täglich)

- **Ruhe-HF (RHF):** 5–10 bpm über Baseline = angesammelte Ermüdung; >3 Tage erhöht → Erholungstag.
- **HRV:** 7-Tage-Schnitt nutzen, nicht Tagesschwankungen. 10 %+ unter Baseline → Intensität raus.
- Plötzlicher RHF-Anstieg + HRV-Einbruch → mögliche Erkrankung, nicht „durchtrainieren".

### Subjektiv (Morgen-Check, 1–5)

Schlafqualität, Energie, Muskelkater, Stimmung, Appetit. Athlete.AI bezieht den
Morgen-Check in die **Readiness** ein (`metrics.py`, Feld `morning`). Muster:
2+ niedrige Werte über 3+ Tage → zurückfahren.

### Erholungswoche (alle 3–4 Wochen)

Volumen −40–50 %, **kein** Z4+. Lieber zu früh als zu spät – Fitness entsteht in der Erholung.

---

### Quellen
- Coggan & Allen, *Training and Racing with a Power Meter* – CTL/ATL/TSB-Modell (PMC).
- Banister – ursprüngliches Impulse-Response-/TRIMP-Modell (Basis für hrTSS).
- Friel – TSB-Form-Interpretation, Taper-Längen.
- Hickson 1980 / Coffey & Hawley – Interferenz beim Concurrent Training.
