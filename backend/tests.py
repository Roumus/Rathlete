# -*- coding: utf-8 -*-
"""
tests.py – Leistungstests auswerten und Zonen/Settings automatisch aktualisieren.

Unterstützt:
  5k_tt      5-km-Zeit (z.B. '20:30'), optional Ø-HF → schätzt Schwellenpace + LTHR
  ftp_20     20-min-Durchschnittsleistung (Watt) → FTP = 0.95 × Wert
  lthr_field Feldtest: Ø-HF der letzten 20 min eines 30-min-Allout → LTHR
  cooper     12-min-Distanz (m) → VO2max-Schätzung

Bei LTHR-Änderung werden die HF-Zonen nach Friel (% der LTHR) neu berechnet.
"""

import json
from database import set_setting, get_setting, add_perf


def parse_time(txt: str) -> int:
    parts = [int(x) for x in str(txt).strip().split(":")]
    if len(parts) == 3: return parts[0]*3600 + parts[1]*60 + parts[2]
    if len(parts) == 2: return parts[0]*60 + parts[1]
    return int(parts[0])


def fmt_pace(sec_per_km: int) -> str:
    m = sec_per_km // 60; s = sec_per_km % 60
    return f"{m}:{s:02d}/km"


def hr_zones_from_lthr(lthr: int) -> list:
    """Friel-Laufzonen aus LTHR."""
    z1 = round(0.84 * lthr); z2 = round(0.89 * lthr)
    z3 = round(0.94 * lthr); z4 = round(0.99 * lthr)
    return [[0, z1], [z1+1, z2], [z2+1, z3], [z3+1, z4], [z4+1, None]]


def apply_test(test_type: str, result_text: str, avg_hr=None, date=None) -> dict:
    """Wertet einen Test aus, aktualisiert Settings/Zonen, gibt derived zurück."""
    derived = {}
    changes = []

    if test_type == "5k_tt":
        sec = parse_time(result_text)
        pace5k = round(sec / 5.0)                       # sec/km im 5k
        thr_pace = round(pace5k * 1.06)                 # Schwellenpace grob langsamer
        derived = {"5k_sec": sec, "pace_5k": fmt_pace(pace5k),
                   "threshold_pace": fmt_pace(thr_pace)}
        if avg_hr:
            lthr = int(avg_hr)                          # 5k-Ø-HF ≈ LTHR (trainiert)
            set_setting("lthr", lthr)
            set_setting("hr_zones", hr_zones_from_lthr(lthr))
            derived["lthr"] = lthr
            changes += ["LTHR", "HF-Zonen"]
        # 5k-Zeit auch in den Leistungsverlauf
        add_perf({"metric": "race_5k", "date": date, "value_num": sec, "unit": "sec",
                  "source": "test", "note": "5k Time-Trial"})

    elif test_type == "ftp_20":
        power = float(result_text)
        ftp = round(power * 0.95)
        set_setting("ftp", ftp)
        derived = {"ftp": ftp, "test_power": power}
        changes.append("FTP")

    elif test_type == "lthr_field":
        lthr = int(float(result_text))
        set_setting("lthr", lthr)
        set_setting("hr_zones", hr_zones_from_lthr(lthr))
        derived = {"lthr": lthr, "hr_zones": hr_zones_from_lthr(lthr)}
        changes += ["LTHR", "HF-Zonen"]

    elif test_type == "cooper":
        dist = float(result_text)                       # Meter in 12 min
        vo2 = round((dist - 504.9) / 44.73, 1)
        derived = {"distance_m": dist, "vo2max_est": vo2}
        add_perf({"metric": "vo2max", "date": date, "value_num": vo2,
                  "unit": "ml/kg/min", "source": "test", "note": "Cooper-Test"})
        changes.append("VO2max (Verlauf)")

    derived["applied_to"] = changes
    return derived


if __name__ == "__main__":
    print(apply_test("lthr_field", "172"))
    print("Neue Zonen:", get_setting("hr_zones"))
