# -*- coding: utf-8 -*-
"""Tests für planner.py – Paces, Phasen, prefs, Readiness-Anpassung."""

from datetime import date, timedelta

import planner


def test_fmt_pace():
    assert planner._fmt_pace(341) == "5:41"
    assert planner._fmt_pace(303) == "5:03"
    assert planner._fmt_pace(None) == "?"


def test_phase_kind():
    assert planner._phase_kind({"name": "Grundlage"}) == "base"
    assert planner._phase_kind({"name": "Aufbau"}) == "build"
    assert planner._phase_kind({"name": "Peak/Schärfung"}) == "peak"
    assert planner._phase_kind({"name": "Taper"}) == "taper"
    assert planner._phase_kind({}) == "base"


def test_prefs_merge(clean_db):
    import database
    database.set_setting("planner_prefs", {"max_shift_days": 3, "quality_days": [0, 2]})
    p = planner.prefs()
    assert p["max_shift_days"] == 3
    assert p["quality_days"] == [0, 2]
    # nicht gesetzte Schlüssel kommen aus den Defaults
    assert p["readiness_mode"] == planner.PLANNER_DEFAULTS["readiness_mode"]


def test_athlete_paces_fallback(clean_db):
    """Ohne Prognose/Ziel -> sub-4-Default (MP 341 s/km = 5:41)."""
    paces = planner.athlete_paces(persist=False)
    assert paces["M"] == 341
    assert paces["T"] == 321 and paces["I"] == 303
    assert paces["E"] > paces["M"] > paces["I"]  # langsam → schnell


def test_athlete_paces_from_goal(clean_db):
    """Marathon-Ziel 'sub 4:30' -> MP ~ 4:30/42.195."""
    import database
    database.get_connection().close()
    conn = database.get_connection()
    conn.execute("INSERT INTO goals (title, goal_type, target_value, priority, status) "
                 "VALUES ('Marathon','race','sub 4:30','A','active')")
    conn.commit(); conn.close()
    paces = planner.athlete_paces(persist=False)
    assert paces["M"] == round(4.5 * 3600 / 42.195)  # 384


def test_suggest_workout_returns_paces(clean_db):
    """Ein normaler Zukunftstag liefert einen Vorschlag inkl. Paces."""
    nxt = (date.today() + timedelta(days=3)).isoformat()
    s = planner.suggest_workout(nxt)
    assert s["blocked"] is False
    assert s["suggestion"] and s["suggestion"]["sport_type"]
    assert "paces" in s and "M" in s["paces"]
    assert isinstance(s["reasons"], list) and s["reasons"]


def test_persisted_pace_markers(clean_db):
    """athlete_paces persistiert pace_markers (für .fit/Garmin-Export)."""
    import database
    planner.athlete_paces(persist=True)
    pm = database.get_setting("pace_markers")
    assert isinstance(pm, dict) and "MP" in pm and "HMP" in pm
