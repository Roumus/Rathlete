# -*- coding: utf-8 -*-
"""Tests für database.py – Aktivitäten inkl. Temperatur, Ziele, Backfill."""

import database


def _act(aid="garmin_1", source="garmin", temp=None):
    return {
        "id": aid, "source": source, "name": "Lauf", "sport_type": "Run",
        "start_date": "2026-06-10 07:00:00", "duration_sec": 3600,
        "distance_m": 10000, "elevation_m": 120.0, "avg_hr": 150, "max_hr": 170,
        "avg_pace_sec": 360, "avg_power_w": None, "calories": 600, "tss": None,
        "raw_json": "{}", "avg_temp_c": temp,
    }


def test_upsert_activity_with_temperature(clean_db):
    assert database.upsert_activity(_act("garmin_t1", temp=18.5)) is True
    rows = database.get_recent_activities(days=3650)
    found = [r for r in rows if r["id"] == "garmin_t1"]
    assert found and found[0]["avg_temp_c"] == 18.5
    assert found[0]["elevation_m"] == 120.0


def test_upsert_activity_without_temperature_defaults_none(clean_db):
    assert database.upsert_activity(_act("garmin_t2")) is True
    rows = database.get_recent_activities(days=3650)
    found = [r for r in rows if r["id"] == "garmin_t2"][0]
    assert found["avg_temp_c"] is None


def test_set_activity_temp_backfill_only_when_null(clean_db):
    database.upsert_activity(_act("garmin_t3"))           # temp None
    database.set_activity_temp("garmin_t3", 21.0)
    rows = {r["id"]: r for r in database.get_recent_activities(days=3650)}
    assert rows["garmin_t3"]["avg_temp_c"] == 21.0
    # darf vorhandenen Wert nicht überschreiben
    database.set_activity_temp("garmin_t3", 99.0)
    rows = {r["id"]: r for r in database.get_recent_activities(days=3650)}
    assert rows["garmin_t3"]["avg_temp_c"] == 21.0


def test_goals_days_left(clean_db):
    conn = database.get_connection()
    conn.execute(
        "INSERT INTO goals (title, goal_type, target_date, target_value, priority, status) "
        "VALUES (?,?,?,?,?,'active')",
        ("Marathon", "race", "2099-12-31", "sub 4:00", "A"))
    conn.execute(
        "INSERT INTO goals (title, goal_type, target_date, target_value, priority, status) "
        "VALUES (?,?,?,?,?,'active')",
        ("Altes Rennen", "race", "2000-01-01", "x", "B"))
    conn.commit(); conn.close()

    goals = database.get_goals_with_progress()
    by_title = {g["title"]: g for g in goals}
    assert by_title["Marathon"]["days_left"] > 0
    assert by_title["Altes Rennen"]["days_left"] < 0
    assert by_title["Marathon"]["goal_type"] == "race"
