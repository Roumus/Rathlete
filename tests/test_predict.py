# -*- coding: utf-8 -*-
"""Tests für predict.py – Riegel-Prognose & Zielzeit-Parser."""

import predict


def test_fmt():
    assert predict.fmt(None) == "–"
    assert predict.fmt(90) == "1:30"
    assert predict.fmt(3661) == "1:01:01"


def test_parse_target_variants():
    assert predict._parse_target("sub 4:00 marathon") == 4 * 3600
    assert predict._parse_target("1:50:00") == 1 * 3600 + 50 * 60
    assert predict._parse_target("sub 4 marathon") == 4 * 3600
    assert predict._parse_target("20:00") == 20 * 60       # 5k -> mm:ss
    assert predict._parse_target("kein wert") is None


def test_riegel_prediction(clean_db):
    """10k-Bestzeit -> Halbmarathon-Prognose via Riegel (Exponent 1.06)."""
    import database
    # 10 km in 50:00 erfassen
    database.add_perf({"metric": "race_10k", "date": "2026-06-01",
                       "value_num": 3000, "value_text": "50:00", "unit": "s",
                       "source": "test", "activity_id": "t1", "note": ""})
    pr = predict.predict_races()
    assert pr["have_data"] is True
    hm = pr["predictions"]["race_hm"]
    assert hm["actual"] is False
    # Riegel: t2 = t1 * (d2/d1)^1.06
    expected = round(3000 * (predict.DIST["race_hm"] / predict.DIST["race_10k"]) ** predict.RIEGEL)
    assert hm["sec"] == expected
    # Plausibilität: etwas mehr als die doppelte 10k-Zeit
    assert hm["sec"] > 6000
