# -*- coding: utf-8 -*-
"""Tests für den .fit-Workout-Export (Parser + FIT-Round-Trip)."""

import pytest

fitexport = pytest.importorskip("fitexport")
from fit_tool.fit_file import FitFile  # noqa: E402
from fit_tool.profile.profile_type import (  # noqa: E402
    WorkoutStepDuration as DUR, WorkoutStepTarget as TGT,
)


def test_parse_duration_distance():
    assert fitexport.parse_duration("800m") == (DUR.DISTANCE, 80000)
    assert fitexport.parse_duration("5km") == (DUR.DISTANCE, 500000)
    assert fitexport.parse_duration("1,5km") == (DUR.DISTANCE, 150000)
    assert fitexport.parse_duration("400 m") == (DUR.DISTANCE, 40000)


def test_parse_duration_time():
    assert fitexport.parse_duration("3min") == (DUR.TIME, 180000)
    assert fitexport.parse_duration("30s") == (DUR.TIME, 30000)
    assert fitexport.parse_duration("90sec") == (DUR.TIME, 90000)
    assert fitexport.parse_duration("2:00") == (DUR.TIME, 120000)
    assert fitexport.parse_duration("1min30") == (DUR.TIME, 90000)


def test_parse_duration_reps_is_none():
    assert fitexport.parse_duration("15 Wall Balls") is None
    assert fitexport.parse_duration("20 Lunges") is None


def test_parse_pace_range_low_is_slower():
    lo, hi = fitexport.parse_pace_target("800m @ 4:15-4:30/km")
    # 4:30 = 270 s/km -> 3.7037 m/s -> 3704 ; 4:15 = 255 -> 3.9216 -> 3922
    assert lo == 3704 and hi == 3922
    assert lo < hi  # untere Grenze = langsamer = kleinere Geschwindigkeit


def test_parse_pace_single_makes_window():
    lo, hi = fitexport.parse_pace_target("1km @ 5:00/km")
    assert lo < hi


def test_parse_named_marker():
    lo, hi = fitexport.parse_pace_target("@ MP", {"MP": 330})
    assert lo is not None and lo < hi


def test_parse_hr_targets():
    assert fitexport.parse_hr_target("15min @ Z2") == ("zone", 2)
    assert fitexport.parse_hr_target("Zone 4") == ("zone", 4)
    assert fitexport.parse_hr_target("140-150bpm") == ("bpm", 140, 150)


def _steps_of(data):
    open("_t.fit", "wb").write(data)
    steps, wkt = [], None
    for r in FitFile.from_file("_t.fit").records:
        m = r.message
        n = type(m).__name__
        if n == "WorkoutMessage":
            wkt = m
        if n == "WorkoutStepMessage":
            steps.append(m)
    return wkt, steps


def test_build_fit_roundtrip_structure(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    blocks = [
        {"rounds": 1, "items": ["15min @ Z2"], "rest": ""},
        {"rounds": 5, "items": ["800m @ 4:15-4:30/km"], "rest": "2min"},
        {"rounds": 3, "items": ["15 Wall Balls", "20 Lunges"], "rest": "1min"},
    ]
    data = fitexport.build_fit("Test", "Run", blocks)
    assert isinstance(data, (bytes, bytearray)) and len(data) > 100
    wkt, steps = _steps_of(data)
    assert wkt.num_valid_steps == len(steps)

    # dekodierte Enums kommen als rohe Integer zurück -> gegen .value vergleichen
    # erster Schritt: Zeit 900 s, HF-Zone 2
    assert steps[0].duration_type == DUR.TIME.value and steps[0].duration_value == 900000
    assert steps[0].target_type == TGT.HEART_RATE.value and steps[0].target_value == 2

    # ein Distanz-Schritt mit Speed-Ziel existiert
    dist = [s for s in steps if s.duration_type == DUR.DISTANCE.value]
    assert dist and dist[0].duration_value == 80000
    assert dist[0].target_type == TGT.SPEED.value

    # zwei Repeat-Schritte (Block 2 mit 5, Block 3 mit 3)
    reps = [s for s in steps if s.duration_type == DUR.REPEAT_UNTIL_STEPS_CMPLT.value]
    assert len(reps) == 2
    counts = sorted(s.target_value for s in reps)
    assert counts == [3, 5]

    # OPEN-Schritte für Reps/Kraft
    opens = [s for s in steps if s.duration_type == DUR.OPEN.value]
    assert len(opens) == 2


def test_build_fit_empty_raises():
    with pytest.raises(ValueError):
        fitexport.build_fit("Leer", "Run", [])


# ── Garmin-Connect-Workout-JSON ───────────────────────────────────────────────

def _collect_orders(steps, acc):
    for s in steps:
        acc.append(s["stepOrder"])
        if s["type"] == "RepeatGroupDTO":
            _collect_orders(s["workoutSteps"], acc)


def test_garmin_json_structure_and_units():
    import json
    blocks = [
        {"rounds": 1, "items": ["15min @ Z2"], "rest": ""},
        {"rounds": 5, "items": ["800m @ 4:15-4:30/km"], "rest": "2min"},
        {"rounds": 3, "items": ["15 Wall Balls", "20 Lunges"], "rest": "1min"},
    ]
    w = fitexport.build_garmin_workout_json("Demo", "Run", blocks, {"MP": 330})
    assert w["sportType"] == {"sportTypeId": 1, "sportTypeKey": "running"}
    steps = w["workoutSegments"][0]["workoutSteps"]

    # erster Schritt: Zeit in Sekunden (nicht ms), HF-Zone 2
    assert steps[0]["endCondition"]["conditionTypeKey"] == "time"
    assert steps[0]["endConditionValue"] == 900.0
    assert steps[0]["targetType"]["workoutTargetTypeKey"] == "heart.rate.zone"
    assert steps[0]["zoneNumber"] == 2

    reps = [s for s in steps if s["type"] == "RepeatGroupDTO"]
    assert [r["numberOfIterations"] for r in reps] == [5, 3]

    # Distanz in Metern, Pace-Ziel in m/s (slow < fast)
    d = reps[0]["workoutSteps"][0]
    assert d["endCondition"]["conditionTypeKey"] == "distance" and d["endConditionValue"] == 800.0
    assert d["targetType"]["workoutTargetTypeKey"] == "pace.zone"
    assert d["targetValueOne"] < d["targetValueTwo"]
    assert abs(d["targetValueOne"] - 3.704) < 0.01 and abs(d["targetValueTwo"] - 3.922) < 0.01

    # lap.button-Schritte für Reps
    opens = [s for s in reps[1]["workoutSteps"]
             if s["endCondition"]["conditionTypeKey"] == "lap.button"]
    assert len(opens) == 2

    # stepOrder eindeutig & sequenziell in Dokumentreihenfolge
    acc = []
    _collect_orders(steps, acc)
    assert acc == sorted(acc) and len(acc) == len(set(acc))

    json.dumps(w)  # muss JSON-serialisierbar sein


def test_garmin_json_empty_raises():
    with pytest.raises(ValueError):
        fitexport.build_garmin_workout_json("Leer", "Run", [])
