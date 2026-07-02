"""
database.py – SQLite Datenbank für Trainingsdaten
Wird automatisch erstellt beim ersten Ausführen.
"""

import sqlite3
import json
from datetime import datetime
from pathlib import Path

import appdata
appdata.bootstrap()          # legt App-Daten-Ordner an + migriert ggf. alte Daten
appdata.load_env()           # zentrale .env aus dem App-Daten-Ordner laden
DB_PATH = appdata.DB_PATH    # liegt in %LOCALAPPDATA%\AthleteAI (bzw. ATHLETE_DATA_DIR)


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # Ergebnisse als Dict-ähnliche Objekte
    return conn


def init_db():
    """Erstellt alle Tabellen falls nicht vorhanden."""
    conn = get_connection()
    cur = conn.cursor()

    cur.executescript("""
        CREATE TABLE IF NOT EXISTS activities (
            id              TEXT PRIMARY KEY,   -- Strava/Garmin ID
            source          TEXT NOT NULL,      -- 'strava' oder 'garmin'
            name            TEXT,
            sport_type      TEXT,               -- Run, Ride, WeightTraining, etc.
            start_date      TEXT,               -- ISO 8601
            duration_sec    INTEGER,            -- Sekunden
            distance_m      REAL,               -- Meter
            elevation_m     REAL,               -- Höhenmeter
            avg_hr          INTEGER,            -- Durchschnittliche Herzfrequenz
            max_hr          INTEGER,
            avg_pace_sec    INTEGER,            -- Sekunden pro km (nur Lauf)
            avg_power_w     REAL,               -- Watt (Rad)
            calories        INTEGER,
            avg_temp_c      REAL,               -- Durchschnittstemperatur (°C)
            tss             REAL,               -- Training Stress Score (wenn vorhanden)
            raw_json        TEXT,               -- Komplette Rohdaten als JSON
            imported_at     TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS daily_metrics (
            date            TEXT PRIMARY KEY,   -- YYYY-MM-DD
            resting_hr      INTEGER,
            hrv_rmssd       REAL,               -- HRV in ms
            hrv_status      TEXT,               -- 'balanced', 'unbalanced', etc.
            sleep_hours     REAL,
            sleep_score     INTEGER,            -- Garmin Schlaf-Score
            stress_avg      INTEGER,            -- Garmin Stress Score
            body_battery    INTEGER,            -- Garmin Body Battery
            weight_kg       REAL,
            steps           INTEGER,
            training_readiness INTEGER,           -- Garmin Training Readiness (0–100)
            recovery_min       INTEGER,           -- Garmin Recovery Time (Minuten)
            training_status    TEXT,              -- Garmin Training Status (Phrase)
            source          TEXT DEFAULT 'garmin',
            imported_at     TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS import_log (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            source          TEXT,
            status          TEXT,               -- 'success', 'error'
            activities_new  INTEGER DEFAULT 0,
            activities_skip INTEGER DEFAULT 0,
            message         TEXT,
            run_at          TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS goals (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            title           TEXT NOT NULL,      -- z.B. 'Hyrox Pro Stuttgart'
            goal_type       TEXT,               -- 'race', 'performance', 'habit'
            target_date     TEXT,               -- YYYY-MM-DD (Wettkampftag)
            target_value    TEXT,               -- z.B. 'sub 1:15', '3:45 Marathon'
            sport_type      TEXT,               -- Run, Hyrox, Ride, ...
            priority        TEXT DEFAULT 'A',   -- A/B/C Wettkampf-Priorität
            status          TEXT DEFAULT 'active',  -- active, done, dropped
            notes           TEXT,
            created_at      TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS athlete_settings (
            key             TEXT PRIMARY KEY,   -- max_hr, resting_hr, lthr, ftp, hr_zones, ...
            value           TEXT,               -- JSON-codiert
            updated_at      TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS plan_phases (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            name            TEXT NOT NULL,      -- z.B. 'Marathonaufbau'
            start_date      TEXT,               -- YYYY-MM-DD
            end_date        TEXT,
            focus           TEXT,               -- Schwerpunkt der Phase
            notes           TEXT
        );

        CREATE TABLE IF NOT EXISTS planned_workouts (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            date            TEXT NOT NULL,      -- YYYY-MM-DD
            sport_type      TEXT,               -- Run, Strength, Hyrox, Ride, Rest
            title           TEXT NOT NULL,
            description     TEXT,
            duration_min    INTEGER,
            intensity       TEXT,               -- easy / moderate / hard / race / rest
            status          TEXT DEFAULT 'planned',  -- planned / done / skipped
            matched_activity_id TEXT,
            created_at      TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS activity_analysis (
            activity_id     TEXT PRIMARY KEY,
            metrics_json    TEXT,               -- berechnete Analyse (Splits, Drift, Zonen)
            computed_at     TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS session_feedback (
            activity_id     TEXT PRIMARY KEY,   -- 1 Feedback je Aktivität
            planned_id      INTEGER,            -- optionaler Bezug zur geplanten Einheit
            date            TEXT,
            rpe             INTEGER,            -- empfundene Anstrengung 1-10
            goal_met        TEXT,               -- yes / partial / no
            continuity      TEXT,               -- as_planned / extra_rest / cut_short
            limiters        TEXT,               -- CSV: legs,lungs,lactate,pacing,prefatigue,heat,fuel,sleep,motivation
            notes           TEXT,
            created_at      TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS exercises (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT NOT NULL UNIQUE,
            category    TEXT,               -- squat/hinge/push/pull/core/olympic/accessory/hyrox
            unit        TEXT DEFAULT 'kg',  -- kg / bw (Körpergewicht) / band
            notes       TEXT
        );

        CREATE TABLE IF NOT EXISTS strength_sets (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            date        TEXT,               -- YYYY-MM-DD
            activity_id TEXT,               -- optionaler Bezug zur Einheit
            exercise_id INTEGER,
            set_no      INTEGER,
            weight_kg   REAL,
            reps        INTEGER,
            rpe         REAL,
            is_warmup   INTEGER DEFAULT 0,
            note        TEXT,
            created_at  TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS hyrox_sims (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            date        TEXT,
            division    TEXT,               -- Pro / Open / Doubles
            total_sec   INTEGER,
            activity_id TEXT,
            note        TEXT,
            created_at  TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS hyrox_splits (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            sim_id      INTEGER,
            seq         INTEGER,            -- Reihenfolge 1..n
            kind        TEXT,               -- run / station
            name        TEXT,               -- z.B. 'Run 1', 'Sled Push'
            split_sec   INTEGER,
            target_sec  INTEGER             -- Zielzeit (Benchmark)
        );

        CREATE TABLE IF NOT EXISTS fitness_tests (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            date        TEXT,
            test_type   TEXT,               -- 5k_tt / ftp_20 / lthr_field / cooper
            result_text TEXT,               -- Eingabe (z.B. '20:30', '250')
            avg_hr      INTEGER,            -- optional, für LTHR
            derived     TEXT,               -- JSON: berechnete Werte
            applied     INTEGER DEFAULT 0,  -- wurde auf Zonen/Settings angewandt?
            note        TEXT,
            created_at  TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS performance_log (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            metric      TEXT NOT NULL,      -- vo2max, weight, race_5k, race_10k, race_hm, race_marathon, hyrox
            date        TEXT,               -- Messdatum / Wettkampftag YYYY-MM-DD
            value_num   REAL,               -- Zahl: VO2max, kg, ODER Sekunden (Zeiten)
            value_text  TEXT,               -- z.B. Hyrox-Division 'Pro'/'Open', frei
            unit        TEXT,               -- ml/kg/min, kg, sec
            source      TEXT,               -- garmin / strava / auto / manual
            activity_id TEXT,               -- Bezug zur Aktivität (für Dedup bei Auto-Erfassung)
            note        TEXT,
            deleted     INTEGER DEFAULT 0,  -- Soft-Delete: erlaubt 'zurücksetzen'
            created_at  TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS morning_check (
            date            TEXT PRIMARY KEY,   -- YYYY-MM-DD
            soreness_legs   INTEGER,            -- 1 (frisch) .. 5 (sehr wund)
            soreness_upper  INTEGER,
            sleep_quality   INTEGER,            -- 1 (schlecht) .. 5 (top)
            motivation      INTEGER,            -- 1 .. 5
            mood            INTEGER,            -- allgemeines Gefühl 1 .. 5
            stress          INTEGER,            -- 1 (entspannt) .. 5 (gestresst)
            note            TEXT,
            created_at      TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS injuries (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            date        TEXT,               -- erstes Auftreten
            area        TEXT,               -- z.B. Wade, Knie, Achillessehne, ISG
            side        TEXT,               -- links / rechts / beidseitig / -
            severity    INTEGER,            -- 1 (leicht) .. 5 (stark)
            kind        TEXT,               -- Muskel / Sehne / Gelenk / Knochen / sonstiges
            status      TEXT DEFAULT 'open',-- open / monitoring / resolved
            load_note   TEXT,              -- Auslöser / Belastungsbezug
            notes       TEXT,
            resolved_date TEXT,
            created_at  TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS insights (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            date            TEXT,
            context         TEXT,               -- race / training / general
            title           TEXT NOT NULL,
            observation     TEXT,               -- was ist passiert
            suspected_cause TEXT,               -- eigene Vermutung
            activity_id     TEXT,               -- optionaler Bezug
            status          TEXT DEFAULT 'open',-- open / analyzed
            interpretation  TEXT,               -- gemeinsame Deutung (von Claude/Analyse)
            created_at      TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS kb_references (
            id              TEXT PRIMARY KEY,   -- Kurz-Key, z.B. 'seiler_2010'
            authors         TEXT,
            year            TEXT,
            title           TEXT,
            source          TEXT,               -- Journal / Plattform
            url             TEXT,
            ref_type        TEXT,               -- peer_reviewed / expert / book / practitioner
            evidence_grade  TEXT,               -- A (Meta/RCT) / B (Studie) / C (Experten-Konsens) / D (Praxis)
            summary         TEXT
        );

        CREATE TABLE IF NOT EXISTS locations (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT NOT NULL,
            kind        TEXT,            -- home / gym / outdoor / other
            is_default  INTEGER DEFAULT 0,
            notes       TEXT
        );

        CREATE TABLE IF NOT EXISTS equipment (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            location_id INTEGER,
            name        TEXT NOT NULL,   -- z.B. 'Langhantel', 'Sled', 'Wall Ball 9kg'
            category    TEXT,            -- barbell / cardio / hyrox / bodyweight / ...
            FOREIGN KEY (location_id) REFERENCES locations(id)
        );

        CREATE TABLE IF NOT EXISTS kb_principles (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            feature         TEXT,               -- Engine-Funktion, z.B. 'CTL/ATL/TSB'
            category        TEXT,               -- Last / Erholung / Periodisierung / Hyrox / Lauf
            principle       TEXT,               -- die angewandte Regel in Klartext
            implementation  TEXT,               -- wie es im Code umgesetzt ist
            confidence      TEXT,               -- Certain / Likely / Practice-based
            reference_ids   TEXT                -- kommagetrennte kb_references.id
        );
    """)

    # Migration: strava_twin_id für Stream-Analysen trotz Dedup
    try:
        cur.execute("ALTER TABLE activities ADD COLUMN strava_twin_id TEXT")
    except sqlite3.OperationalError:
        pass  # Spalte existiert schon
    # Migration: Durchschnittstemperatur (Wetter/Hitze-Kontext)
    try:
        cur.execute("ALTER TABLE activities ADD COLUMN avg_temp_c REAL")
    except sqlite3.OperationalError:
        pass
    # Migration: auto-Flag (vom Wochen-Generator erzeugte Einheiten)
    try:
        cur.execute("ALTER TABLE planned_workouts ADD COLUMN auto INTEGER DEFAULT 0")
    except sqlite3.OperationalError:
        pass
    # Migration: Garmin-Metriken (Training Readiness/Recovery/Status)
    for ddl in [
        "ALTER TABLE daily_metrics ADD COLUMN training_readiness INTEGER",
        "ALTER TABLE daily_metrics ADD COLUMN recovery_min INTEGER",
        "ALTER TABLE daily_metrics ADD COLUMN training_status TEXT",
    ]:
        try:
            cur.execute(ddl)
        except sqlite3.OperationalError:
            pass
    # Migration: Mehrziel-Verknüpfung & Fokus für geplante Workouts
    for col, ddl in [("goal_codes", "ALTER TABLE planned_workouts ADD COLUMN goal_codes TEXT"),
                     ("focus", "ALTER TABLE planned_workouts ADD COLUMN focus TEXT")]:
        try:
            cur.execute(ddl)
        except sqlite3.OperationalError:
            pass
    # Migration: stabiler Kurz-Code für Ziele (für Workout-Verknüpfung)
    try:
        cur.execute("ALTER TABLE goals ADD COLUMN code TEXT")
    except sqlite3.OperationalError:
        pass
    # Migration: Kalender-Felder für geplante Workouts
    for ddl in [
        "ALTER TABLE planned_workouts ADD COLUMN location TEXT",
        "ALTER TABLE planned_workouts ADD COLUMN locked INTEGER DEFAULT 0",
        "ALTER TABLE planned_workouts ADD COLUMN event_type TEXT DEFAULT 'training'",  # training/blocked/note
        "ALTER TABLE planned_workouts ADD COLUMN steps_json TEXT",  # strukturierte Schritte (Intervalle/Runden)
        "ALTER TABLE planned_workouts ADD COLUMN actuals_json TEXT",  # Soll-Ist je Intervall
        "ALTER TABLE planned_workouts ADD COLUMN plan_reason TEXT",  # „Warum diese Einheit?" (Planer-Begründung)
    ]:
        try:
            cur.execute(ddl)
        except sqlite3.OperationalError:
            pass

    conn.commit()
    conn.close()
    print(f"✓ Datenbank bereit: {DB_PATH}")


def _epoch(start_date: str) -> int:
    """ISO-Zeitstempel → Unix-Sekunden. Beide Quellen speichern Lokalzeit
    ('2026-06-03 06:57:38' bzw. '2026-06-03T06:57:38Z')."""
    s = (start_date or "").replace("T", " ").rstrip("Z")[:19]
    return int(datetime.strptime(s, "%Y-%m-%d %H:%M:%S").timestamp())


def find_cross_source_twins(conn, activity: dict) -> list:
    """
    Findet Aktivitäten der JEWEILS ANDEREN Quelle, deren Zeitintervall
    sich mit der gegebenen Aktivität überlappt (>50% der kürzeren Dauer).
    Deckt auch Garmin-MultiSport vs. mehrere Strava-Teilaktivitäten ab.
    """
    other = "strava" if activity["source"] == "garmin" else "garmin"
    try:
        a_start = _epoch(activity["start_date"])
    except (ValueError, TypeError):
        return []
    a_end = a_start + int(activity.get("duration_sec") or 0)

    # Kandidaten: gleicher Tag ±1 (Performance), dann Intervall-Check in Python
    day = activity["start_date"][:10]
    rows = conn.execute("""
        SELECT id, start_date, duration_sec FROM activities
        WHERE source = ? AND substr(replace(start_date,'T',' '),1,10) BETWEEN date(?,'-1 day') AND date(?,'+1 day')
    """, (other, day, day)).fetchall()

    twins = []
    for r in rows:
        try:
            b_start = _epoch(r["start_date"])
        except (ValueError, TypeError):
            continue
        b_end   = b_start + int(r["duration_sec"] or 0)
        overlap = min(a_end, b_end) - max(a_start, b_start)
        shorter = max(1, min(a_end - a_start, b_end - b_start))
        if overlap > 0.5 * shorter:
            twins.append(r["id"])
    return twins


def upsert_activity(activity: dict):
    """
    Fügt eine Aktivität ein oder aktualisiert sie.
    Dedup-Regel: Garmin ist Primärquelle.
      - Neue Strava-Aktivität, die ein Garmin-Pendant hat → wird übersprungen.
      - Neue Garmin-Aktivität löscht überlappende Strava-Duplikate.
    Gibt True zurück wenn neu, False wenn bereits vorhanden/Duplikat.
    """
    conn = get_connection()
    cur = conn.cursor()

    existing = cur.execute(
        "SELECT id FROM activities WHERE id = ?", (activity["id"],)
    ).fetchone()

    if existing:
        conn.close()
        return False  # Bereits importiert

    twins = find_cross_source_twins(conn, activity)
    if twins:
        if activity["source"] == "strava":
            conn.close()
            return False  # Garmin-Version existiert schon → Strava verwerfen
        else:
            # Garmin gewinnt → Strava-Duplikate entfernen, Twin-ID merken
            activity = dict(activity)
            activity["strava_twin_id"] = twins[0]
            cur.executemany("DELETE FROM activities WHERE id = ?",
                            [(t,) for t in twins])

    activity = dict(activity)
    activity.setdefault("strava_twin_id", None)
    activity.setdefault("avg_temp_c", None)
    cur.execute("""
        INSERT INTO activities
            (id, source, name, sport_type, start_date, duration_sec,
             distance_m, elevation_m, avg_hr, max_hr, avg_pace_sec,
             avg_power_w, calories, tss, raw_json, strava_twin_id, avg_temp_c)
        VALUES
            (:id, :source, :name, :sport_type, :start_date, :duration_sec,
             :distance_m, :elevation_m, :avg_hr, :max_hr, :avg_pace_sec,
             :avg_power_w, :calories, :tss, :raw_json, :strava_twin_id, :avg_temp_c)
    """, activity)

    conn.commit()
    conn.close()
    return True  # Neu eingefügt


def set_activity_temp(activity_id: str, temp_c: float):
    """Durchschnittstemperatur nachtragen (z.B. aus Strava-Streams)."""
    if temp_c is None:
        return
    conn = get_connection()
    conn.execute("UPDATE activities SET avg_temp_c=? WHERE id=? AND avg_temp_c IS NULL",
                 (temp_c, activity_id))
    conn.commit(); conn.close()


def upsert_daily_metrics(metrics: dict):
    """Tages-Metriken (HRV, Schlaf etc.) einfügen oder aktualisieren."""
    metrics = dict(metrics)
    for k in ("training_readiness", "recovery_min", "training_status"):
        metrics.setdefault(k, None)
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        INSERT INTO daily_metrics
            (date, resting_hr, hrv_rmssd, hrv_status, sleep_hours,
             sleep_score, stress_avg, body_battery, weight_kg, steps,
             training_readiness, recovery_min, training_status, source)
        VALUES
            (:date, :resting_hr, :hrv_rmssd, :hrv_status, :sleep_hours,
             :sleep_score, :stress_avg, :body_battery, :weight_kg, :steps,
             :training_readiness, :recovery_min, :training_status, :source)
        ON CONFLICT(date) DO UPDATE SET
            resting_hr   = COALESCE(excluded.resting_hr,   resting_hr),
            hrv_rmssd    = COALESCE(excluded.hrv_rmssd,    hrv_rmssd),
            hrv_status   = COALESCE(excluded.hrv_status,   hrv_status),
            sleep_hours  = COALESCE(excluded.sleep_hours,  sleep_hours),
            sleep_score  = COALESCE(excluded.sleep_score,  sleep_score),
            stress_avg   = COALESCE(excluded.stress_avg,   stress_avg),
            body_battery = COALESCE(excluded.body_battery, body_battery),
            weight_kg    = COALESCE(excluded.weight_kg,    weight_kg),
            steps        = COALESCE(excluded.steps,        steps),
            training_readiness = COALESCE(excluded.training_readiness, training_readiness),
            recovery_min       = COALESCE(excluded.recovery_min,       recovery_min),
            training_status    = COALESCE(excluded.training_status,    training_status),
            imported_at  = datetime('now')
    """, metrics)

    conn.commit()
    conn.close()


def get_recent_activities(days: int = 30, sport_type: str = None) -> list:
    """Letzte N Tage an Aktivitäten, optional nach Sportart gefiltert."""
    conn = get_connection()
    cur = conn.cursor()

    query = """
        SELECT * FROM activities
        WHERE start_date >= datetime('now', ?)
        {}
        ORDER BY start_date DESC
    """.format("AND sport_type = ?" if sport_type else "")

    params = [f"-{days} days"]
    if sport_type:
        params.append(sport_type)

    rows = cur.execute(query, params).fetchall()
    conn.close()

    return [dict(row) for row in rows]


def get_weekly_summary() -> dict:
    """Zusammenfassung der aktuellen Woche für den Coach."""
    conn = get_connection()
    cur = conn.cursor()

    activities = cur.execute("""
        SELECT sport_type, COUNT(*) as count,
               SUM(duration_sec)/3600.0 as total_hours,
               SUM(distance_m)/1000.0 as total_km,
               AVG(avg_hr) as avg_hr
        FROM activities
        WHERE start_date >= datetime('now', '-7 days')
        GROUP BY sport_type
    """).fetchall()

    metrics = cur.execute("""
        SELECT AVG(hrv_rmssd) as avg_hrv,
               AVG(sleep_hours) as avg_sleep,
               AVG(resting_hr) as avg_resting_hr,
               MIN(body_battery) as min_battery,
               MAX(body_battery) as max_battery
        FROM daily_metrics
        WHERE date >= date('now', '-7 days')
    """).fetchone()

    conn.close()

    return {
        "activities": [dict(a) for a in activities],
        "wellness": dict(metrics) if metrics else {}
    }


def get_setting(key: str, default=None):
    """Athleten-Einstellung lesen (JSON-codiert)."""
    conn = get_connection()
    row = conn.execute("SELECT value FROM athlete_settings WHERE key = ?", (key,)).fetchone()
    conn.close()
    return json.loads(row["value"]) if row else default


def set_setting(key: str, value):
    """Athleten-Einstellung schreiben (JSON-codiert)."""
    conn = get_connection()
    conn.execute("""
        INSERT INTO athlete_settings (key, value, updated_at)
        VALUES (?, ?, datetime('now'))
        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = datetime('now')
    """, (key, json.dumps(value)))
    conn.commit()
    conn.close()


def get_goals(status: str = "active") -> list:
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM goals WHERE status = ? ORDER BY target_date", (status,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── Session-Feedback ──────────────────────────────────────────────────────────

def upsert_feedback(fb: dict):
    """Speichert/aktualisiert das Feedback zu einer Aktivität."""
    conn = get_connection()
    conn.execute("""
        INSERT INTO session_feedback
            (activity_id, planned_id, date, rpe, goal_met, continuity, limiters, notes)
        VALUES (:activity_id,:planned_id,:date,:rpe,:goal_met,:continuity,:limiters,:notes)
        ON CONFLICT(activity_id) DO UPDATE SET
            planned_id=excluded.planned_id, date=excluded.date, rpe=excluded.rpe,
            goal_met=excluded.goal_met, continuity=excluded.continuity,
            limiters=excluded.limiters, notes=excluded.notes
    """, {**{k: None for k in ("planned_id","date","rpe","goal_met","continuity","limiters","notes")}, **fb})
    conn.commit(); conn.close()


def get_feedback(activity_id: str):
    conn = get_connection()
    row = conn.execute("SELECT * FROM session_feedback WHERE activity_id=?", (activity_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def recent_feedback(days: int = 28) -> list:
    conn = get_connection()
    rows = conn.execute("""
        SELECT f.*, a.sport_type, a.name, a.start_date
        FROM session_feedback f LEFT JOIN activities a ON a.id = f.activity_id
        WHERE COALESCE(f.date, a.start_date) >= date('now', ?) ORDER BY f.date DESC
    """, (f"-{days} days",)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── Erkenntnisse / Insights ───────────────────────────────────────────────────

def add_insight(d: dict) -> int:
    conn = get_connection()
    cur = conn.execute("""
        INSERT INTO insights (date, context, title, observation, suspected_cause, activity_id, status, interpretation)
        VALUES (:date,:context,:title,:observation,:suspected_cause,:activity_id,
                COALESCE(:status,'open'),:interpretation)
    """, {**{k: None for k in ("date","context","observation","suspected_cause","activity_id","status","interpretation")}, **d})
    conn.commit(); iid = cur.lastrowid; conn.close()
    return iid


def update_insight(iid: int, fields: dict):
    allowed = {"date","context","title","observation","suspected_cause","activity_id","status","interpretation"}
    f = {k: v for k, v in fields.items() if k in allowed}
    if not f: return
    conn = get_connection()
    conn.execute(f"UPDATE insights SET {', '.join(k+'=?' for k in f)} WHERE id=?", (*f.values(), iid))
    conn.commit(); conn.close()


def add_perf(d: dict) -> int:
    conn = get_connection()
    cur = conn.execute("""
        INSERT INTO performance_log (metric, date, value_num, value_text, unit, source, activity_id, note)
        VALUES (:metric,:date,:value_num,:value_text,:unit,:source,:activity_id,:note)
    """, {**{k: None for k in ("date","value_num","value_text","unit","source","activity_id","note")}, **d})
    conn.commit(); pid = cur.lastrowid; conn.close()
    return pid


def perf_exists(metric: str, activity_id: str) -> bool:
    conn = get_connection()
    row = conn.execute("SELECT 1 FROM performance_log WHERE metric=? AND activity_id=?",
                       (metric, activity_id)).fetchone()
    conn.close()
    return row is not None


def list_perf(metric: str = None, include_deleted: bool = False) -> list:
    conn = get_connection()
    q = "SELECT * FROM performance_log WHERE 1=1"
    p = []
    if metric: q += " AND metric=?"; p.append(metric)
    if not include_deleted: q += " AND deleted=0"
    q += " ORDER BY date DESC, id DESC"
    rows = conn.execute(q, p).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def set_perf_deleted(pid: int, deleted: int = 1):
    conn = get_connection()
    conn.execute("UPDATE performance_log SET deleted=? WHERE id=?", (deleted, pid))
    conn.commit(); conn.close()


def update_perf(pid: int, fields: dict):
    allowed = {"metric","date","value_num","value_text","unit","source","note","deleted"}
    f = {k: v for k, v in fields.items() if k in allowed}
    if not f: return
    conn = get_connection()
    conn.execute(f"UPDATE performance_log SET {', '.join(k+'=?' for k in f)} WHERE id=?",
                 (*f.values(), pid))
    conn.commit(); conn.close()


def get_insights(status: str = None) -> list:
    conn = get_connection()
    if status:
        rows = conn.execute("SELECT * FROM insights WHERE status=? ORDER BY date DESC, id DESC", (status,)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM insights ORDER BY date DESC, id DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_plan(start: str, end: str) -> list:
    """Geplante Workouts im Zeitraum, mit Auto-Abgleich gegen Aktivitäten."""
    conn = get_connection()
    plans = [dict(r) for r in conn.execute(
        "SELECT * FROM planned_workouts WHERE date BETWEEN ? AND ? ORDER BY date", (start, end))]
    acts = conn.execute(
        "SELECT id, sport_type, substr(replace(start_date,'T',' '),1,10) as d FROM activities WHERE d BETWEEN ? AND ?",
        (start, end)).fetchall()
    by_day = {}
    for a in acts:
        by_day.setdefault(a["d"], []).append(a)

    for p in plans:
        if p["status"] == "planned" and p["intensity"] != "rest":
            for a in by_day.get(p["date"], []):
                if a["sport_type"] == p["sport_type"]:
                    p["status"] = "done"
                    p["matched_activity_id"] = a["id"]
                    conn.execute("UPDATE planned_workouts SET status='done', matched_activity_id=? WHERE id=?",
                                 (a["id"], p["id"]))
                    break
    conn.commit()
    conn.close()
    return plans


def get_current_phase() -> dict:
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM plan_phases WHERE date('now') BETWEEN start_date AND end_date LIMIT 1").fetchone()
    conn.close()
    return dict(row) if row else {}


def log_import(source: str, status: str, new: int = 0, skip: int = 0, message: str = ""):
    """Import-Lauf protokollieren."""
    conn = get_connection()
    conn.execute("""
        INSERT INTO import_log (source, status, activities_new, activities_skip, message)
        VALUES (?, ?, ?, ?, ?)
    """, (source, status, new, skip, message))
    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()


def get_references() -> list:
    conn = get_connection()
    rows = conn.execute("SELECT * FROM kb_references ORDER BY year DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_principles() -> list:
    conn = get_connection()
    rows = conn.execute("SELECT * FROM kb_principles ORDER BY category, id").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_goals_with_progress(status: str = "active") -> list:
    """Ziele inkl. Wochenbeitrag: Sessions & Last der letzten 7 Tage, deren
    Workout-goal_codes das Ziel referenzieren ODER deren Sportart passt."""
    from datetime import date, timedelta
    conn = get_connection()
    goals = [dict(r) for r in conn.execute(
        "SELECT * FROM goals WHERE status=? ORDER BY CASE priority WHEN 'A' THEN 1 WHEN 'B' THEN 2 ELSE 3 END, target_date",
        (status,))]

    week_start = (date.today() - timedelta(days=7)).isoformat()
    # absolvierte Aktivitäten der Woche
    acts = conn.execute("""
        SELECT sport_type, duration_sec, distance_m,
               substr(replace(start_date,'T',' '),1,10) AS d
        FROM activities WHERE d >= ?""", (week_start,)).fetchall()
    # erledigte geplante Workouts der Woche (für goal_codes-Zuordnung)
    done = conn.execute("""
        SELECT sport_type, goal_codes FROM planned_workouts
        WHERE date >= ? AND status='done'""", (week_start,)).fetchall()
    conn.close()

    for g in goals:
        code = g.get("code")
        n_sessions = 0
        # 1) explizit getaggte erledigte Workouts
        tagged_sports = []
        for d in done:
            codes = (d["goal_codes"] or "").split(",")
            if code and code in [c.strip() for c in codes]:
                n_sessions += 1
                tagged_sports.append(d["sport_type"])
        # 2) Fallback: Aktivitäten gleicher Sportart (wenn keine Tags genutzt)
        if n_sessions == 0 and g.get("sport_type"):
            n_sessions = sum(1 for a in acts if a["sport_type"] == g["sport_type"])
        g["week_sessions"] = n_sessions
        if g.get("target_date"):
            try:
                from datetime import datetime
                g["days_left"] = (datetime.strptime(g["target_date"], "%Y-%m-%d").date() - date.today()).days
            except ValueError:
                g["days_left"] = None
    return goals


# ── Kalender-CRUD ─────────────────────────────────────────────────────────────

def add_planned(w: dict) -> int:
    conn = get_connection()
    cur = conn.execute("""
        INSERT INTO planned_workouts
            (date, sport_type, title, description, duration_min, intensity,
             focus, goal_codes, location, locked, event_type, steps_json, plan_reason, auto, status)
        VALUES (:date,:sport_type,:title,:description,:duration_min,:intensity,
                :focus,:goal_codes,:location,:locked,:event_type,:steps_json,:plan_reason,:auto,'planned')
    """, {**{k: None for k in ("sport_type","description","duration_min","intensity",
              "focus","goal_codes","location","steps_json","plan_reason")},
          "locked": 0, "event_type": "training", "auto": 0, **w})
    conn.commit(); pid = cur.lastrowid; conn.close()
    return pid


def update_planned(pid: int, fields: dict):
    allowed = {"date","sport_type","title","description","duration_min","intensity",
               "focus","goal_codes","location","locked","event_type","steps_json","actuals_json","status","matched_activity_id","auto","plan_reason"}
    f = {k: v for k, v in fields.items() if k in allowed}
    if not f:
        return
    conn = get_connection()
    sets = ", ".join(f"{k}=?" for k in f)
    conn.execute(f"UPDATE planned_workouts SET {sets} WHERE id=?", (*f.values(), pid))
    conn.commit(); conn.close()


def delete_planned(pid: int):
    conn = get_connection()
    conn.execute("DELETE FROM planned_workouts WHERE id=?", (pid,))
    conn.commit(); conn.close()


def get_planned_range(start: str, end: str) -> list:
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM planned_workouts WHERE date BETWEEN ? AND ? ORDER BY date, id", (start, end)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── Orte & Equipment ──────────────────────────────────────────────────────────

def get_locations() -> list:
    conn = get_connection()
    locs = [dict(r) for r in conn.execute("SELECT * FROM locations ORDER BY is_default DESC, name")]
    for l in locs:
        l["equipment"] = [dict(r) for r in conn.execute(
            "SELECT * FROM equipment WHERE location_id=? ORDER BY category, name", (l["id"],))]
    conn.close()
    return locs


def add_location(name, kind="gym", is_default=0, notes=None) -> int:
    conn = get_connection()
    cur = conn.execute("INSERT INTO locations (name,kind,is_default,notes) VALUES (?,?,?,?)",
                       (name, kind, is_default, notes))
    conn.commit(); lid = cur.lastrowid; conn.close()
    return lid


def delete_location(lid: int):
    conn = get_connection()
    conn.execute("DELETE FROM equipment WHERE location_id=?", (lid,))
    conn.execute("DELETE FROM locations WHERE id=?", (lid,))
    conn.commit(); conn.close()


def set_equipment(location_id: int, items: list):
    """Ersetzt die Equipment-Liste eines Orts. items=[{name,category}]."""
    conn = get_connection()
    conn.execute("DELETE FROM equipment WHERE location_id=?", (location_id,))
    conn.executemany("INSERT INTO equipment (location_id,name,category) VALUES (?,?,?)",
                     [(location_id, i.get("name"), i.get("category")) for i in items])
    conn.commit(); conn.close()


# ── Übungen & Krafttraining ───────────────────────────────────────────────────

def get_exercises() -> list:
    conn = get_connection()
    rows = conn.execute("SELECT * FROM exercises ORDER BY category, name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_or_create_exercise(name: str, category: str = "accessory", unit: str = "kg") -> int:
    conn = get_connection()
    row = conn.execute("SELECT id FROM exercises WHERE name=? COLLATE NOCASE", (name,)).fetchone()
    if row:
        conn.close(); return row["id"]
    cur = conn.execute("INSERT INTO exercises (name,category,unit) VALUES (?,?,?)", (name, category, unit))
    conn.commit(); eid = cur.lastrowid; conn.close()
    return eid


def add_strength_set(d: dict) -> int:
    conn = get_connection()
    cur = conn.execute("""
        INSERT INTO strength_sets (date, activity_id, exercise_id, set_no, weight_kg, reps, rpe, is_warmup, note)
        VALUES (:date,:activity_id,:exercise_id,:set_no,:weight_kg,:reps,:rpe,:is_warmup,:note)
    """, {**{k: None for k in ("activity_id","set_no","weight_kg","reps","rpe","note")},
          "is_warmup": 0, **d})
    conn.commit(); sid = cur.lastrowid; conn.close()
    return sid


def get_strength_sets(days: int = 90, exercise_id: int = None) -> list:
    conn = get_connection()
    q = """SELECT s.*, e.name AS exercise, e.category, e.unit
           FROM strength_sets s JOIN exercises e ON e.id = s.exercise_id
           WHERE s.date >= date('now', ?)"""
    p = [f"-{days} days"]
    if exercise_id:
        q += " AND s.exercise_id=?"; p.append(exercise_id)
    q += " ORDER BY s.date DESC, s.id DESC"
    rows = conn.execute(q, p).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def delete_strength_set(sid: int):
    conn = get_connection()
    conn.execute("DELETE FROM strength_sets WHERE id=?", (sid,))
    conn.commit(); conn.close()


# ── Hyrox ─────────────────────────────────────────────────────────────────────

def add_hyrox_sim(d: dict) -> int:
    conn = get_connection()
    cur = conn.execute("""INSERT INTO hyrox_sims (date, division, total_sec, activity_id, note)
                          VALUES (:date,:division,:total_sec,:activity_id,:note)""",
                       {**{k: None for k in ("division","total_sec","activity_id","note")}, **d})
    conn.commit(); sid = cur.lastrowid; conn.close()
    return sid


def add_hyrox_split(d: dict):
    conn = get_connection()
    conn.execute("""INSERT INTO hyrox_splits (sim_id, seq, kind, name, split_sec, target_sec)
                    VALUES (:sim_id,:seq,:kind,:name,:split_sec,:target_sec)""",
                 {**{k: None for k in ("seq","kind","name","split_sec","target_sec")}, **d})
    conn.commit(); conn.close()


def get_hyrox_sims() -> list:
    conn = get_connection()
    rows = conn.execute("SELECT * FROM hyrox_sims ORDER BY date DESC, id DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_hyrox_splits(sim_id: int) -> list:
    conn = get_connection()
    rows = conn.execute("SELECT * FROM hyrox_splits WHERE sim_id=? ORDER BY seq", (sim_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def delete_hyrox_sim(sid: int):
    conn = get_connection()
    conn.execute("DELETE FROM hyrox_splits WHERE sim_id=?", (sid,))
    conn.execute("DELETE FROM hyrox_sims WHERE id=?", (sid,))
    conn.commit(); conn.close()


# ── Leistungstests ────────────────────────────────────────────────────────────

def add_test(d: dict) -> int:
    conn = get_connection()
    cur = conn.execute("""INSERT INTO fitness_tests (date, test_type, result_text, avg_hr, derived, applied, note)
                          VALUES (:date,:test_type,:result_text,:avg_hr,:derived,:applied,:note)""",
                       {**{k: None for k in ("date","result_text","avg_hr","derived","note")},
                        "applied": 0, **d})
    conn.commit(); tid = cur.lastrowid; conn.close()
    return tid


def get_tests() -> list:
    conn = get_connection()
    rows = conn.execute("SELECT * FROM fitness_tests ORDER BY date DESC, id DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def mark_test_applied(tid: int, derived_json: str = None):
    conn = get_connection()
    if derived_json is not None:
        conn.execute("UPDATE fitness_tests SET applied=1, derived=? WHERE id=?", (derived_json, tid))
    else:
        conn.execute("UPDATE fitness_tests SET applied=1 WHERE id=?", (tid,))
    conn.commit(); conn.close()


# ── Verletzungen / Niggles ────────────────────────────────────────────────────

def add_injury(d: dict) -> int:
    conn = get_connection()
    cur = conn.execute("""INSERT INTO injuries (date, area, side, severity, kind, status, load_note, notes)
        VALUES (:date,:area,:side,:severity,:kind,COALESCE(:status,'open'),:load_note,:notes)""",
        {**{k: None for k in ("date","area","side","severity","kind","status","load_note","notes")}, **d})
    conn.commit(); iid = cur.lastrowid; conn.close()
    return iid


def update_injury(iid: int, fields: dict):
    allowed = {"date","area","side","severity","kind","status","load_note","notes","resolved_date"}
    f = {k: v for k, v in fields.items() if k in allowed}
    if f.get("status") == "resolved" and "resolved_date" not in f:
        from datetime import date as _d
        f["resolved_date"] = _d.today().isoformat()
    if not f:
        return
    conn = get_connection()
    conn.execute(f"UPDATE injuries SET {', '.join(k+'=?' for k in f)} WHERE id=?", (*f.values(), iid))
    conn.commit(); conn.close()


def get_injuries(status: str = None) -> list:
    conn = get_connection()
    if status:
        rows = conn.execute("SELECT * FROM injuries WHERE status=? ORDER BY severity DESC, date DESC", (status,)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM injuries ORDER BY (status='resolved'), severity DESC, date DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── Morgen-Check (subjektive Tageswerte) ──────────────────────────────────────

def upsert_morning(m: dict):
    conn = get_connection()
    conn.execute("""
        INSERT INTO morning_check (date, soreness_legs, soreness_upper, sleep_quality, motivation, mood, stress, note)
        VALUES (:date,:soreness_legs,:soreness_upper,:sleep_quality,:motivation,:mood,:stress,:note)
        ON CONFLICT(date) DO UPDATE SET
            soreness_legs=excluded.soreness_legs, soreness_upper=excluded.soreness_upper,
            sleep_quality=excluded.sleep_quality, motivation=excluded.motivation,
            mood=excluded.mood, stress=excluded.stress, note=excluded.note
    """, {**{k: None for k in ("soreness_legs","soreness_upper","sleep_quality","motivation","mood","stress","note")}, **m})
    conn.commit(); conn.close()


def get_morning(d: str):
    conn = get_connection()
    row = conn.execute("SELECT * FROM morning_check WHERE date=?", (d,)).fetchone()
    conn.close()
    return dict(row) if row else None
