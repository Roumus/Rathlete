# -*- coding: utf-8 -*-
"""
seed_plan.py – Saisonplan Juni–November 2026.

Mehrziel-Logik: Jedes Workout trägt via goal_codes zu einem oder MEHREREN
Zielen bei. Trotz Lauffokus laufen Kraft- und Hyrox-Spuren parallel weiter.

Dosierungsregel (Interferenz-Effekt vermeiden):
  - SCHWERE Kraft (≥80% 1RM, niedrige Wdh) → verbessert Laufökonomie, dient MARA+HYROX
  - Hyrox-Metcon (Burpees/Sled/Wall Balls) → Hyrox-Erhalt, NACH Schlüsselläufen platziert,
    nie am Tag vor einer harten Laufeinheit.

Ziel-Codes:  MARA=Marathon Frankfurt · HYROX=Hyrox Düsseldorf
             CAMPUS=Campus Run · DD=Deadly Dozen
"""

from database import get_connection, init_db

GOAL_CODES = {
    "Marathon Frankfurt":       "MARA",
    "Hyrox Düsseldorf":         "HYROX",
    "Campus Run 6km":           "CAMPUS",
    "Deadly Dozen Stuttgart":   "DD",
}

PHASES = [
    ("Rennwoche Juni", "2026-06-10", "2026-06-18",
     "Deadly Dozen (C) als Reiz, Campus Run (B) mit Mini-Taper",
     "Zwischen den Rennen locker. Kraft nur Oberkörper, Beine frei für Campus Run."),
    ("Hyrox-Basisblock", "2026-06-19", "2026-07-12",
     "Compromised Running + Kraftausdauer. Aerobe Basis Richtung Marathon aufbauen.",
     "Wochenstruktur: 3-4x Lauf (überwiegend easy), 1x schwere Kraft, 1x Hyrox-Metcon, 1x Long Run."),
    ("Marathonaufbau", "2026-07-13", "2026-10-11",
     "Volumen Long Run bis 30-32km, Marathontempo 5:30-5:40/km. Hyrox-Erhalt parallel.",
     "Schwere Kraft 1x/Woche bleibt (Laufökonomie). Hyrox-Metcon 1x/Woche reduziert, immer NACH Schlüssellauf. Entlastung jede 4. Woche."),
    ("Marathon-Taper", "2026-10-12", "2026-10-24",
     "Volumen -40/-60%, Intensität halten. Kraft auf Erhalt, kein Metcon.",
     "Letzte lange Einheit 3 Wochen vorher. Carbo-Loading ab Do."),
    ("Marathon Frankfurt", "2026-10-25", "2026-10-25", "RENNEN: sub 4:00", "Pacing 5:35-5:40/km, erste 10k verhalten."),
    ("Regeneration + Hyrox-Brücke", "2026-10-26", "2026-11-08",
     "Woche 1 nur Regeneration. Woche 2 Hyrox-Spezifik mit Lauffokus (Open).",
     "Open gewählt: auf Marathon-Ausdauer Laufsplits attackieren, Stationen submaximal."),
    ("Hyrox Düsseldorf Rennwoche", "2026-11-09", "2026-11-15",
     "Mini-Taper, Stationen locker durchgehen, RENNEN ~15.11.", "Datum unbestätigt."),
]

# (date, sport, title, description, min, intensity, focus, goal_codes)
WORKOUTS = [
    # ── Rennwoche Juni ──
    ("2026-06-11", "Run",      "Easy Run", "40min Z2 (HF <160), locker. Optional 10min Mobility.", 40, "easy", "Grundlage", "MARA"),
    ("2026-06-12", "Rest",     "Ruhetag", "Beine frisch für Deadly Dozen. Max. 20min Spaziergang.", 0, "rest", "Erholung", ""),
    ("2026-06-13", "Hyrox",    "Deadly Dozen Stuttgart (C)", "Trainingsreiz, NICHT ausbelasten (Campus Run in 5 Tagen). 85-90%.", 60, "race", "Wettkampf", "DD,HYROX"),
    ("2026-06-14", "Run",      "Recovery Run", "30min Z1 (HF <140) oder lockeres Rad. Nur Durchblutung.", 30, "easy", "Erholung", "MARA"),
    ("2026-06-15", "Run",      "Easy Run + Steigerungen", "45min Z2 + 4x80m Steigerungen auf Campus-Renntempo.", 45, "easy", "Grundlage", "MARA,CAMPUS"),
    ("2026-06-16", "Strength", "Kraft-Erhalt Oberkörper", "45min, KEINE schweren Beine - Beine gehören dem Campus Run.", 45, "moderate", "Kraft-Erhalt", "HYROX"),
    ("2026-06-17", "Run",      "Aktivierung", "20min locker + 3x1min @ 4:30/km, volle Pausen.", 25, "easy", "Tapering", "CAMPUS"),
    ("2026-06-18", "Run",      "Campus Run 6km (B)", "ZIEL sub 27:00 = 4:30/km. Erste 2km kontrolliert, dann steigern.", 27, "race", "Wettkampf", "CAMPUS"),
    # ── Übergang / Hyrox-Basisblock Woche 1 ──
    ("2026-06-19", "Rest",     "Ruhetag", "Nach dem Rennen regenerieren.", 0, "rest", "Erholung", ""),
    ("2026-06-20", "Hyrox",    "Compromised Running I", "4 Runden: 800m @ 5:15/km + 15 Wall Balls + 20 Lunges / 60s Übergang. Ziel: Laufen unter Muskelermüdung – deine HYROX-Schwäche, daher wöchentlich.", 50, "hard", "Compromised Running", "HYROX,MARA"),
    ("2026-06-21", "Run",      "Long Run", "80min Z2 (HF 140-160). Start Marathonaufbau, wöchentlich +2km.", 80, "moderate", "Grundlage", "MARA"),
    # ── Repräsentative Vollwoche Basisblock (parallele Spuren sichtbar) ──
    ("2026-06-22", "Strength", "Schwere Kraft Unterkörper", "Kniebeuge + Kreuzheben 4x4-5 @ ~85% 1RM. Verbessert Laufökonomie. Volle Pausen, KEIN Metcon.", 50, "hard", "Schwere Kraft", "MARA,HYROX"),
    ("2026-06-23", "Run",      "Easy Run", "50min Z2. Beine nach Kraft locker ausschütteln.", 50, "easy", "Grundlage", "MARA"),
    ("2026-06-24", "Run",      "Intervalle VO2max", "15min ein + 5x3min @ 4:15/km / 2min Trab + 10min aus.", 50, "hard", "Schärfe", "MARA,CAMPUS"),
    ("2026-06-25", "Run",      "Recovery Run", "35min Z1. Optional Mobility.", 35, "easy", "Erholung", "MARA"),
    ("2026-06-26", "Hyrox",    "Hyrox-Metcon (Stationen)", "Sled Push/Pull + Burpee Broad Jumps + Farmers Carry, 3 Runden. NACH der Woche platziert, nicht vor Long Run.", 45, "hard", "Hyrox-Spezifik", "HYROX"),
    ("2026-06-27", "Run",      "Long Run", "90min Z2, letzte 15min im oberen Z2. Wöchentliche Steigerung.", 90, "moderate", "Grundlage", "MARA"),
    ("2026-06-28", "Rest",     "Ruhetag / Mobility", "Vollständige Erholung oder 20min lockere Mobility.", 0, "rest", "Erholung", ""),
]


def seed():
    init_db()
    conn = get_connection()
    # Ziel-Codes setzen (idempotent über Titel)
    for title, code in GOAL_CODES.items():
        conn.execute("UPDATE goals SET code=? WHERE title=?", (code, title))
    # Phasen neu
    conn.execute("DELETE FROM plan_phases")
    conn.executemany(
        "INSERT INTO plan_phases (name,start_date,end_date,focus,notes) VALUES (?,?,?,?,?)", PHASES)
    # Zukünftige, noch nicht erledigte Workouts ersetzen
    conn.execute("DELETE FROM planned_workouts WHERE status='planned' AND date >= date('now')")
    conn.executemany(
        "INSERT INTO planned_workouts (date,sport_type,title,description,duration_min,intensity,focus,goal_codes) "
        "VALUES (?,?,?,?,?,?,?,?)", WORKOUTS)
    conn.commit()
    np_ = conn.execute("SELECT COUNT(*) FROM plan_phases").fetchone()[0]
    nw = conn.execute("SELECT COUNT(*) FROM planned_workouts").fetchone()[0]
    codes = conn.execute("SELECT title, code FROM goals WHERE code IS NOT NULL").fetchall()
    conn.close()
    print(f"OK: {np_} Phasen, {nw} Workouts, Ziel-Codes: {[tuple(c) for c in codes]}")


if __name__ == "__main__":
    seed()
