# Compromised Running – Laufen unter Ermüdung

Dein genannter Hauptlimiter: **Laufen mit vorermüdeten Beinen** und **langsame
HF-/Laktat-Erholung**. Das ist die zentrale Hyrox-Fähigkeit und trainierbar – aber anders
als frisches Lauftempo.

## Was im Körper passiert

Nach einer Station (Sled, Wall Balls, Burpees) ist die Beinmuskulatur lokal ermüdet:
- **Glykolytische Vorbelastung** → erhöhtes Blutlaktat, das beim anschließenden Laufen
  erst „weggepuffert" werden muss. Die HF bleibt hoch, die Pace bricht ein.
- **Neuromuskuläre Ermüdung** → reduzierte Rekrutierung/Steifigkeit, schlechtere Laufökonomie.
- **Veränderte Laufmechanik** → kürzere Schritte, höhere Kosten pro km.

Messbar in Athlete.AI als **Pace-Zerfall** und **HF-Decoupling** in der 2. Hälfte
(`analysis.py`), sowie als langsames **60-s-HF-Absinken (hrr60)** bei der Erholung
(`diagnose.py`). Genau diese Marker quantifizieren deinen Limiter.

## Trainingsprinzip: spezifische Kopplung

Frische Maximalwerte (1-km-Bestzeit, 1RM Sled) übertragen sich **nicht automatisch** auf
die Wiederholbarkeit unter Ermüdung. Du musst den ermüdeten Zustand gezielt trainieren.

### 1) Vorermüdungs-Intervalle (Brick/Pfas)

Station → sofort Lauf, ohne volle Erholung:
- 20 Wall Balls → 400 m schnell, 5 ×.
- Sled Push 25 m → 200 m Lauf, 6 ×.
- 10 Burpee Broad Jumps → 400 m, 4 × (deckt Burpee-Einbruch ab).

Ziel: **Technik und Pace trotz Müdigkeit halten**, nicht maximaler Einzelwert.

### 2) Laktat-Clearance / Erholungsfähigkeit

Verbessert, wie schnell HF und Laktat zwischen Belastungen sinken:
- **Kurze, dichte Intervalle:** 10–12 × 1 min hart / 1 min locker (aktive Erholung,
  nicht stehen) – trainiert Wiederholbarkeit und parasympathische Reaktivierung.
- **Aerobe Basis** (Z2-Volumen) ist die Grundlage der Clearance – ohne Basis hilft kein Trick.

### 3) Über-Distanz-Kopplung

Gelegentlich härtere/längere Station vor dem Lauf als im Rennen → der Renn­übergang
fühlt sich danach leichter an (Überlastungsprinzip).

## Pacing-Konsequenz im Rennen

- Stationen **nicht im roten Bereich** verlassen – wer die Station all-out beendet,
  verliert die ersten 200–300 m des Laufs komplett. Submaximal raus = schneller gesamt.
- Erste 100 m nach jeder Station bewusst kontrolliert antraben, dann aufbauen.

## Fortschritt messen

- Sinkender **Pace-Zerfall** und **Decoupling** bei gleicher Belastung = bessere Ermüdungsresistenz.
- Steigender **hrr60** (mehr bpm-Abfall in 60 s) = bessere Erholungsfähigkeit.
- Kleinere **Stationssplit-Verluste** in der Hyrox-Simulation (`hyrox.py`).

---

### Quellen
- Hinshaw (Aerobic Capacity) – Compromised Running, Hybrid-/Brick-Intervalle.
- Friel – HF-Decoupling als Marker aerober Ermüdung.
- Laktat-Shuttle-Konzept (Brooks) – aktive Erholung beschleunigt Clearance.
