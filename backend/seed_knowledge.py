# -*- coding: utf-8 -*-
"""
seed_knowledge.py – Wissensbasis der Trainings-Engine.

Jede Berechnung/Empfehlung wird einer wissenschaftlichen Quelle oder
Experten-Methode zugeordnet. evidence_grade:
  A = Meta-Analyse / systematisches Review / RCT
  B = peer-reviewte Einzelstudie / Review
  C = Experten-Konsens etablierter Coaches/Wissenschaftler
  D = Praxiserprobt, schwächere Evidenz

Alle URLs am 2026-06-10 per Websuche verifiziert.
"""

from database import get_connection, init_db

REFERENCES = [
    ("banister_1975", "Banister EW et al.", "1975",
     "A systems model of training for athletic performance",
     "Australian Journal of Sports Medicine", "", "peer_reviewed", "B",
     "Impulse-Response-Modell: Trainingsreiz erzeugt Fitness (langsam) und Ermüdung (schnell). Mathematische Grundlage von CTL/ATL/TSB."),
    ("coggan_pmc", "Allen H, Coggan A, McGregor S", "2019",
     "Training and Racing with a Power Meter (Performance Management Chart, TSS)",
     "VeloPress", "", "book", "C",
     "Operationalisierung des Banister-Modells: CTL (42-Tage-Konstante), ATL (7 Tage), TSB=CTL-ATL. Definition von TSS und hrTSS."),
    ("seiler_2010", "Seiler S", "2010",
     "What is Best Practice for Training Intensity and Duration Distribution in Endurance Athletes?",
     "International Journal of Sports Physiology and Performance", "https://www.researchgate.net/publication/46403553", "peer_reviewed", "B",
     "Polarisiertes Training: Elite-Ausdauerathleten trainieren ~80% niedrig-intensiv, ~20% hart. Grundlage der Zonenverteilung."),
    ("rosenblat_meta_2024", "Diverse (Meta-Analyse)", "2024",
     "Comparison of Polarized Versus Other Training Intensity Distributions: Systematic Review with Meta-analysis",
     "PMC11329428", "https://pmc.ncbi.nlm.nih.gov/articles/PMC11329428/", "peer_reviewed", "A",
     "Hohe Evidenz: polarisiertes Training überlegen für VO2peak (kleiner Effekt). Stützt 80/20 für hochtrainierte Athleten."),
    ("esteve_lanao_2007", "Esteve-Lanao J et al.", "2007",
     "Impact of training intensity distribution on performance in endurance athletes",
     "Journal of Strength and Conditioning Research", "", "peer_reviewed", "B",
     "Subelite-Läufer mit ~80/20-Verteilung verbesserten 10k-Zeiten stärker als bei mehr Schwellentraining."),
    ("friel_decoupling", "Friel J", "2015",
     "Aerobic Endurance and Decoupling (Pa:HR / Pw:HR)",
     "Joe Friel Blog / The Triathlete's Training Bible", "https://joefrielsblog.com/aerobic-endurance-and-your-heart-rate/", "expert", "D",
     "Aerobes Decoupling: steigt das Verhältnis Leistung:HF in der 2. Hälfte um >5%, fehlt aerobe Basis für diese Dauer. Grundlage der Decoupling-Analyse."),
    ("dhulst_wodscience", "D'Hulst G (WOD Science)", "2024",
     "The In-Depth Science of HYROX / CrossFit vs HYROX Physiology",
     "WOD Science (PhD KU Leuven, ETH Zürich)", "https://www.youtube.com/watch?v=6e8sovDmnc8", "expert", "C",
     "HYROX ist endurance-dominant: ~80% der Zeit in oberen HF-Zonen, hoher aerober Beitrag. Elite in CrossFit UND HYROX gleichzeitig praktisch unmöglich – getrennte Periodisierung nötig."),
    ("dhulst_compromised", "D'Hulst G (WOD Science)", "2024",
     "Running under fatigue / Compromised Running in HYROX",
     "WOD Science", "https://johngetstrong.substack.com/p/the-in-depth-science-of-hyrox-what", "expert", "C",
     "HYROX-Leistung hängt entscheidend vom Laufen unter Muskelermüdung und den Übergängen Station→Lauf ab. Begründet das gezielte Compromised-Running-Training."),
    ("davids_2025", "Davids C et al.", "2025",
     "A Performance Analysis of HYROX: A Review of the Physiologic, Mechanical, and Technical Demands",
     "NSCA Strength & Conditioning Journal", "https://journals.lww.com/nsca-scj/abstract/9900/a_performance_analysis_of_hyrox__a_review_of_the.198.aspx", "peer_reviewed", "B",
     "Determinanten: aerobe Kapazität (fundamental, Erholung zwischen Stationen), anaerobe Power, lokale Muskelausdauer, Maximalkraft. Empfiehlt HIIT, Zirkeltraining."),
    ("mangine_hyrox_2025", "Mangine GT et al.", "2025",
     "Acute physiological responses and performance determinants in Hyrox",
     "PMC11994925", "https://pmc.ncbi.nlm.nih.gov/articles/PMC11994925/", "peer_reviewed", "B",
     "Erste akute Physiologie-Studie zu HYROX: laufdominiert, hohe Laktat- und HF-Werte, Ausdauer als Hauptdeterminante."),
    ("hifit_review_2025", "Diverse (Scoping Review)", "2025",
     "High Intensity Functional Training in Hybrid Competitions: A Scoping Review",
     "PMC12550923", "https://pmc.ncbi.nlm.nih.gov/articles/PMC12550923/", "peer_reviewed", "A",
     "Überblick zu Leistungsmodellen und physiologischen Anpassungen im Hybrid-Sport. Betont begrenzte HYROX-Studienlage."),
    ("blagrove_2022", "Blagrove RC / Llanos-Lagos C et al.", "2023",
     "Effect of Strength Training Programs on Middle- and Long-Distance Runners' Economy: Systematic Review with Meta-analysis",
     "Sports Medicine", "https://link.springer.com/article/10.1007/s40279-023-01978-y", "peer_reviewed", "A",
     "Schweres Krafttraining (>=80% 1RM) verbessert Laufoekonomie, besonders bei hoeheren Tempi und gut entwickeltem VO2max. Plyometrie ebenfalls wirksam."),
    ("schumann_2024", "Schumann M et al.", "2024",
     "Concurrent Strength and Endurance Training: Meta-Analysis on Impact of Sex and Training Status",
     "Sports Medicine / PMC10933151", "https://pmc.ncbi.nlm.nih.gov/articles/PMC10933151/", "peer_reviewed", "A",
     "Interferenz-Effekt: kleine Beeintraechtigung der Unterkoerper-Kraft bei Maennern; steigt mit Volumen und wenn die Ausdauerform Laufen ist. Begruendet Dosierung/Platzierung von Metcon."),
    ("hinshaw_ac", "Hinshaw C (Aerobic Capacity)", "2023",
     "Aerobic Capacity: Aerobic Threshold, Lactate Threshold, VO2max Progression",
     "aerobiccapacity.com", "https://www.aerobiccapacity.com/", "expert", "C",
     "Drei Säulen: aerobe Schwelle (Effizienz), Laktatschwelle (längere Intervalle), VO2max (kurze Intervalle). 'Maximum sustainable pace' pro Bewegung; Training mit aufgebauter Ermüdung."),
    ("acsm_marathon", "Diverse / ACSM-Konsens", "2020",
     "Long-run progression & taper for marathon preparation",
     "Etablierter Coaching-Konsens (Daniels, Pfitzinger)", "", "practitioner", "C",
     "Long Run schrittweise auf 30-35km, ~10% Volumensteigerung, Entlastungswochen alle ~4 Wochen, 2-3-wöchiger Taper mit -40-60% Volumen bei gehaltener Intensität."),
]

# feature, category, principle, implementation, confidence, reference_ids
PRINCIPLES = [
    ("CTL / Fitness", "Last",
     "Fitness = exponentiell gewichteter Schnitt der Tageslast über ~42 Tage.",
     "metrics.py: ctl += (load - ctl)/42 pro Tag.", "Certain", "banister_1975,coggan_pmc"),
    ("ATL / Ermüdung", "Last",
     "Ermüdung = schneller exponentieller Schnitt über ~7 Tage.",
     "metrics.py: atl += (load - atl)/7 pro Tag.", "Certain", "banister_1975,coggan_pmc"),
    ("TSB / Form", "Last",
     "Form = Fitness minus Ermüdung (Stand Vortag). Negativ=müde/produktiv, stark positiv=frisch/Detraining-Risiko.",
     "metrics.py: tsb = ctl - atl; Ampelschwellen -25/-10/+15.", "Certain", "coggan_pmc"),
    ("hrTSS / Trainingslast", "Last",
     "Last ohne Power aus HF: Dauer × (HF/LTHR)² × 100; Power-TSS bei Rad; Fallback 40/h.",
     "metrics.py: activity_load().", "Likely", "coggan_pmc,banister_1975"),
    ("Readiness-Ampel", "Erholung",
     "Bereitschaft kombiniert TSB mit HRV-Abweichung von der Baseline, Schlaf und Body Battery.",
     "metrics.py: readiness() – HRV <85% der 30-Tage-Baseline, Schlaf <6h, BB<40 erhöhen Score.", "Likely", "coggan_pmc,friel_decoupling"),
    ("HF-Decoupling", "Lauf",
     "Steigt Pace:HF in der 2. Hälfte um >5%, fehlt die aerobe Basis für diese Belastung.",
     "analysis.py: analyze_streams() vergleicht Effizienz 1. vs. 2. Hälfte.", "Practice-based", "friel_decoupling"),
    ("Polarisierte Zonen", "Periodisierung",
     "Grundlagenumfang niedrig-intensiv (~80%), gezielte harte Reize (~20%) statt Dauer-Schwelle.",
     "Plan: easy-Einheiten dominieren, hard gezielt gesetzt.", "Certain", "seiler_2010,rosenblat_meta_2024,esteve_lanao_2007"),
    ("Compromised Running", "Hyrox",
     "HYROX-Schwäche 'Laufen unter Muskelermüdung' wird durch Kraft→Lauf-Kopplung trainiert.",
     "seed_plan.py: wöchentliche Hybrid-Einheit (z.B. 4×800m + Wall Balls/Lunges).", "Certain", "dhulst_compromised,davids_2025"),
    ("HYROX = Ausdauer-dominant", "Hyrox",
     "Aerobe Kapazität ist fundamental (~80% Zeit in oberen HF-Zonen); Marathonaufbau stützt auch HYROX.",
     "Plan: Marathonblock dient doppelt; Kraftausdauer-Erhalt parallel.", "Certain", "dhulst_wodscience,davids_2025,mangine_hyrox_2025"),
    ("Getrennte Periodisierung", "Periodisierung",
     "Man kann nicht gleichzeitig in CrossFit/Kraft UND HYROX/Ausdauer maximal sein – Phasen trennen.",
     "seed_plan.py: Hyrox-Basisblock → Marathonaufbau → Hyrox-Brücke nacheinander.", "Likely", "dhulst_wodscience,hifit_review_2025"),
    ("Aerobe Basis vor Schärfe", "Periodisierung",
     "Erst aerobe Schwelle/Effizienz aufbauen, dann Laktatschwelle, zuletzt VO2max.",
     "Plan: Basisblock easy/moderat vor intensiven Marathon-Tempoblöcken.", "Likely", "hinshaw_ac,seiler_2010"),
    ("Schwere Kraft fuer Laufoekonomie", "Lauf",
     "Schweres Krafttraining (>=80% 1RM, niedrige Wdh) verbessert Laufoekonomie und Ermuedungsresistenz - dient Marathon UND Hyrox.",
     "seed_plan.py: woechentlich 'Schwere Kraft Unterkoerper' (Kniebeuge/Kreuzheben 4x4-5), getaggt MARA+HYROX.", "Certain", "blagrove_2022,davids_2025"),
    ("Metcon-Dosierung (Interferenz)", "Periodisierung",
     "Hochintensives Metcon (Burpees/Sled bis Erschoepfung) hilft dem Marathonlaufen kaum und erzeugt Ermuedung - daher dosiert und NACH Schluessellaeufen, nie davor.",
     "seed_plan.py: Hyrox-Metcon nach der harten Laufwoche platziert, im Marathonblock auf 1x reduziert.", "Likely", "schumann_2024,dhulst_wodscience"),
    ("Long-Run-Progression & Taper", "Periodisierung",
     "Long Run schrittweise bis ~30-35km, Entlastung alle ~4 Wochen, Taper -40-60% Volumen.",
     "seed_plan.py: Marathonaufbau-Phase + Marathon-Taper-Phase.", "Likely", "acsm_marathon,hinshaw_ac"),
]


def seed():
    init_db()
    conn = get_connection()
    conn.execute("DELETE FROM kb_references")
    conn.execute("DELETE FROM kb_principles")
    conn.executemany(
        "INSERT INTO kb_references (id,authors,year,title,source,url,ref_type,evidence_grade,summary) VALUES (?,?,?,?,?,?,?,?,?)",
        REFERENCES)
    conn.executemany(
        "INSERT INTO kb_principles (feature,category,principle,implementation,confidence,reference_ids) VALUES (?,?,?,?,?,?)",
        PRINCIPLES)
    conn.commit()
    nr = conn.execute("SELECT COUNT(*) FROM kb_references").fetchone()[0]
    npr = conn.execute("SELECT COUNT(*) FROM kb_principles").fetchone()[0]
    conn.close()
    print(f"OK: {nr} Quellen, {npr} Prinzipien")


if __name__ == "__main__":
    seed()
