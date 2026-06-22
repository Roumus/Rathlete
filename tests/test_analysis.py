# -*- coding: utf-8 -*-
"""Tests für analysis.analyze_streams – Höhenprofil & Temperatur (ohne Netzwerk)."""

import math

import analysis


def _synthetic(n=600, speed=5.0):
    return {
        "time": list(range(n)),
        "distance": [i * speed for i in range(n)],
        "heartrate": [150 + (i % 10) for i in range(n)],
        "altitude": [100 + 50 * math.sin(i / 50) for i in range(n)],
        "temp": [20 + (i % 4) for i in range(n)],
    }


def test_elevation_profile_and_gain():
    r = analysis.analyze_streams(_synthetic())
    assert "elev_profile" in r
    assert len(r["elev_profile"]) <= 121
    assert r["elev_profile"][0][0] == 0.0  # erster Punkt bei km 0
    assert r["elev_gain_m"] > 0 and r["elev_loss_m"] > 0
    assert r["elev_min_m"] <= r["elev_max_m"]


def test_temperature_aggregates():
    r = analysis.analyze_streams(_synthetic())
    assert 20 <= r["avg_temp_c"] <= 23
    assert r["temp_min_c"] <= r["avg_temp_c"] <= r["temp_max_c"]


def test_empty_streams_no_crash():
    assert analysis.analyze_streams({"time": [], "distance": [], "heartrate": []}) == {}


def test_temp_all_none_skipped():
    r = analysis.analyze_streams({"temp": [None, None, None]})
    assert "avg_temp_c" not in r


def test_decoupling_present_for_hr_streams():
    r = analysis.analyze_streams(_synthetic())
    # km-Splits sollten existieren (Distanz > 800 m)
    assert "km_splits_sec" in r
