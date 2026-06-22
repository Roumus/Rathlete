# -*- coding: utf-8 -*-
"""
diagnose.py – Limiter-Hypothesen aus Objektivdaten + subjektivem Feedback.

KEINE KI, sondern transparente Regeln. Verdichtet:
  - Objektiv (aus analysis.py): Pace-Zerfall, HF-Decoupling, HF-Erholung (hrr60),
    Zonenverteilung, Sekunden über Z4.
  - Subjektiv (session_feedback): RPE, Ziel erreicht, Kontinuität, Limiter-Tags.
Ergebnis: rangierte Hypothesen mit Evidenz + gezielte Gegenfragen.
Die eigentliche Tiefenanalyse macht Claude im Chat – diese Engine strukturiert nur.

Limiter-Tags (Kürzel):
  legs       Beinmuskel-Ermüdung
  lungs      Atmung/zentral
  lactate    Laktat-Clearance / HF beruhigt sich langsam
  pacing     zu schnell angegangen
  prefatigue Vorermüdung (z.B. Burpees/Stationen vor dem Laufen)
  heat       Hitze
  fuel       Energie/Verpflegung
  sleep      Schlafmangel
  motivation Kopf/Motivation
"""

from database import get_feedback
from analysis import analyze_activity

LIMITER_LABEL = {
    "legs": "Beinmuskel-Ermüdung", "lungs": "Atmung/zentral",
    "lactate": "Laktat-Clearance", "pacing": "zu schnelles Angehen",
    "prefatigue": "Vorermüdung", "heat": "Hitze", "fuel": "Energie/Verpflegung",
    "sleep": "Schlafmangel", "motivation": "Kopf/Motivation",
}


def diagnose(activity_id: str) -> dict:
    obj = analyze_activity(activity_id) or {}
    fb = get_feedback(activity_id) or {}
    tags = [t.strip() for t in (fb.get("limiters") or "").split(",") if t.strip()]

    decoup = obj.get("decoupling_pct")
    decay  = obj.get("pace_decay_pct")
    hrr    = obj.get("hrr60_best")
    rpe    = fb.get("rpe")
    goal   = fb.get("goal_met")
    cont   = fb.get("continuity")

    hyp, questions = [], []

    def add(limiter, conf, evidence):
        hyp.append({"limiter": limiter, "label": LIMITER_LABEL.get(limiter, limiter),
                    "confidence": conf, "evidence": evidence})

    # 1) Compromised running: Pace bricht ein + Effizienzverlust + Beine getaggt
    if (decay is not None and decay > 3) and (decoup is not None and decoup > 5):
        if "legs" in tags or "prefatigue" in tags:
            add("legs", "hoch",
                f"Pace-Zerfall {decay}% + Decoupling {decoup}% bei getaggter Beinermüdung – "
                f"klassisches 'Laufen unter Muskelermüdung'.")
        else:
            add("lactate", "mittel",
                f"Pace-Zerfall {decay}% + Decoupling {decoup}% ohne Bein-Tag – eher aerobe Basis/Laktat als Muskel.")
            questions.append("Waren in der 2. Hälfte eher die Beine schwer oder die Atmung limitierend?")

    # 2) Langsame HF-Erholung → Laktat/parasympathische Reaktivierung
    if hrr is not None and hrr < 18 and (obj.get("sec_above_z4", 0) > 120):
        add("lactate", "mittel",
            f"Bestes 60s-HF-Absinken nur {hrr} bpm trotz {obj.get('sec_above_z4')}s über Z4 – "
            f"Puls beruhigt sich langsam, Hinweis auf Laktat-Clearance/Erholungsfähigkeit.")

    # 3) Vorermüdung explizit
    if "prefatigue" in tags:
        add("prefatigue", "hoch",
            "Vorermüdung getaggt – Leistung bricht erst nach Vorbelastung ein (z.B. Burpees nach Stationen). "
            "Trainierbar über belastungsspezifische Kopplung, nicht über frische Maximalwerte.")

    # 4) Ziel verfehlt bei hohem RPE → Intensität evtl. zu hoch
    if goal == "no" and rpe and rpe >= 9:
        add("pacing", "mittel",
            f"Ziel nicht erreicht bei RPE {rpe}/10 – Zielintensität evtl. über aktueller Form angesetzt.")
        questions.append("War die Zielpace/-last realistisch für deine aktuelle Form, oder bewusst ambitioniert?")

    # 5) Ziel erreicht, aber nur mit Extrapausen → Ermüdungsresistenz fehlt
    if goal in ("yes", "partial") and cont == "extra_rest":
        add("legs" if "legs" in tags else "lactate", "mittel",
            "Zielwerte vorhanden, aber nur mit zusätzlichen Pausen – die Leistung ist da, "
            "die Ermüdungsresistenz/Pufferung (Wiederholbarkeit unter Müdigkeit) fehlt.")

    # 6) Reine Tag-Aufnahme, falls Objektivdaten fehlen
    if not hyp and tags:
        for t in tags:
            add(t, "niedrig", "Vom Athleten als Limiter markiert (keine Objektivdaten verfügbar).")

    # Gegenfragen zur Disambiguierung
    if hrr is None and (decoup is not None):
        questions.append("Keine HF-Stream-Daten gefunden – war die Uhr/HF-Messung aktiv?")
    if not tags:
        questions.append("Noch kein Limiter markiert – was hat sich angefühlt, als hätte es dich gestoppt: Beine, Atmung oder Kopf?")
    if "legs" in tags and "lactate" in tags:
        questions.append("Beine UND Puls genannt – kamen die schweren Beine VOR oder NACH dem Puls-Anstieg?")

    # Ranking: hoch > mittel > niedrig
    order = {"hoch": 0, "mittel": 1, "niedrig": 2}
    hyp.sort(key=lambda h: order.get(h["confidence"], 3))

    return {
        "activity_id": activity_id,
        "objective": {"pace_decay_pct": decay, "decoupling_pct": decoup,
                      "hrr60_best": hrr, "sec_above_z4": obj.get("sec_above_z4")},
        "feedback": fb,
        "hypotheses": hyp,
        "questions": questions,
        "note": "Strukturierter Vorschlag – für die echte Deutung im Chat: 'analysiere meine letzte Einheit'.",
    }


if __name__ == "__main__":
    import sys, json
    if len(sys.argv) > 1:
        print(json.dumps(diagnose(sys.argv[1]), indent=2, ensure_ascii=False))
