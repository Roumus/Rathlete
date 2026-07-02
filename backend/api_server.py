"""
api_server.py – Lokaler Flask API Server
Macht die SQLite-Daten für die Browser-App verfügbar.

Starten: python api_server.py
Läuft auf: http://localhost:5000
"""

import json
import sys, os
import time
import threading as _threading
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
from datetime import datetime, timedelta, date
from flask import Flask, jsonify, request, send_from_directory
from pathlib import Path
from flask_cors import CORS
from database import (get_connection, get_recent_activities, get_weekly_summary,
                      init_db, get_goals, get_setting, set_setting,
                      get_plan, get_current_phase, get_references, get_principles,
                      get_goals_with_progress,
                      add_planned, update_planned, delete_planned, get_planned_range,
                      get_locations, add_location, delete_location, set_equipment,
                      upsert_feedback, get_feedback, recent_feedback,
                      add_insight, update_insight, get_insights)
from metrics import compute_fitness, current_form, readiness, seed_settings

app = Flask(__name__)
CORS(app)  # Browser-App darf zugreifen


# ── Helper ───────────────────────────────────────────────────────────────────

def format_duration(seconds: int) -> str:
    """Sekunden → lesbares Format (1h 23min)"""
    if not seconds:
        return "-"
    h = seconds // 3600
    m = (seconds % 3600) // 60
    if h > 0:
        return f"{h}h {m}min"
    return f"{m}min"


def format_pace(sec_per_km: int) -> str:
    """Sekunden/km → MM:SS/km"""
    if not sec_per_km:
        return "-"
    m = sec_per_km // 60
    s = sec_per_km % 60
    return f"{m}:{s:02d}/km"


# ── Endpunkte ─────────────────────────────────────────────────────────────────

def _resource_base():
    """Basisordner für gebündelte Ressourcen – funktioniert im Dev-Betrieb UND
    in der gepackten .exe (PyInstaller legt Daten unter sys._MEIPASS ab)."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent.parent


_FRONTEND = _resource_base() / "frontend"


def export_coach_snapshot():
    """Einfachste Coach-DB-Lösung: kopiert die Live-DB read-only in den (gemounteten)
    Projektordner `coach_data/`, damit geplante Claude-Coaches sie erreichen –
    ohne DB-Umzug, ohne Netzwerk. Läuft bei App-Start und nach jedem Import."""
    try:
        import appdata
        import shutil
        dest = appdata.CODE_ROOT / "coach_data"
        dest.mkdir(exist_ok=True)
        if appdata.DB_PATH.exists():
            shutil.copy2(appdata.DB_PATH, dest / "training.db")
        (dest / "README.txt").write_text(
            "Read-only Snapshot der Athlete.AI-Datenbank für geplante Coaches.\n"
            "Wird bei App-Start und nach jedem Import automatisch aktualisiert.\n"
            "NICHT hineinschreiben – Quelle ist der App-Datenordner.\n",
            encoding="utf-8")
    except Exception:
        pass

@app.route("/")
def landing():
    """Landing-Page (Scroll-Journey)."""
    return send_from_directory(_FRONTEND, "landing.html")

@app.route("/app")
def dashboard():
    """Dashboard ausliefern."""
    return send_from_directory(_FRONTEND, "dashboard.html")

@app.route("/assets/<path:fname>")
def fe_assets(fname):
    """Frontend-Module (JS/CSS) ausliefern – nur Dateinamen, kein Pfad-Traversal."""
    from flask import abort
    if "/" in fname or ".." in fname or not fname.endswith((".js", ".css")):
        abort(404)
    mt = "application/javascript" if fname.endswith(".js") else "text/css"
    return send_from_directory(_FRONTEND, fname, mimetype=mt)


@app.route("/api/health")
def health():
    """Prüft ob der Server läuft."""
    return jsonify({"status": "ok", "timestamp": datetime.now().isoformat()})


@app.route("/api/activities")
def activities():
    """
    Letzte Aktivitäten.
    Query params: days (default 30), sport_type, limit (default 20)
    """
    days       = int(request.args.get("days", 30))
    sport_type = request.args.get("sport_type")
    limit      = int(request.args.get("limit", 20))

    acts = get_recent_activities(days=days, sport_type=sport_type)[:limit]

    # Formatierung für die UI
    for a in acts:
        a["duration_formatted"] = format_duration(a.get("duration_sec"))
        a["pace_formatted"]     = format_pace(a.get("avg_pace_sec"))
        a["distance_km"]        = round(a["distance_m"] / 1000, 2) if a.get("distance_m") else None
        a["date_short"]         = a.get("start_date", "")[:10]

    return jsonify(acts)


@app.route("/api/weekly-summary")
def weekly_summary():
    """Zusammenfassung der aktuellen Woche."""
    summary = get_weekly_summary()

    # Formatierung
    for act in summary.get("activities", []):
        act["total_hours"] = round(act.get("total_hours", 0), 1)
        act["total_km"]    = round(act.get("total_km", 0), 1) if act.get("total_km") else 0

    return jsonify(summary)


@app.route("/api/wellness")
def wellness():
    """
    Wellness-Daten (HRV, Schlaf, Body Battery).
    Query params: days (default 14)
    """
    days = int(request.args.get("days", 14))
    conn = get_connection()

    rows = conn.execute("""
        SELECT * FROM daily_metrics
        WHERE date >= date('now', ?)
        ORDER BY date DESC
    """, (f"-{days} days",)).fetchall()

    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/stats")
def stats():
    """Überblick-Statistiken für das Dashboard."""
    conn = get_connection()

    # Letzte 30 Tage nach Sportart
    by_sport = conn.execute("""
        SELECT sport_type,
               COUNT(*) as sessions,
               SUM(duration_sec)/3600.0 as total_hours,
               SUM(distance_m)/1000.0 as total_km,
               AVG(avg_hr) as avg_hr
        FROM activities
        WHERE start_date >= datetime('now', '-30 days')
        GROUP BY sport_type
        ORDER BY total_hours DESC
    """).fetchall()

    # Letzte HRV
    latest_hrv = conn.execute("""
        SELECT date, hrv_rmssd, hrv_status, sleep_hours, body_battery, resting_hr
        FROM daily_metrics
        WHERE hrv_rmssd IS NOT NULL
        ORDER BY date DESC
        LIMIT 7
    """).fetchall()

    # Monatsvolumen
    monthly = conn.execute("""
        SELECT strftime('%Y-%m', start_date) as month,
               SUM(duration_sec)/3600.0 as hours,
               COUNT(*) as sessions
        FROM activities
        WHERE start_date >= datetime('now', '-6 months')
        GROUP BY month
        ORDER BY month
    """).fetchall()

    conn.close()

    return jsonify({
        "by_sport":   [dict(r) for r in by_sport],
        "hrv_trend":  [dict(r) for r in latest_hrv],
        "monthly":    [dict(r) for r in monthly],
    })


@app.route("/api/fitness")
def fitness():
    """CTL/ATL/TSB-Zeitreihe. Query param: days (default 90)."""
    days = int(request.args.get("days", 90))
    series = compute_fitness()
    return jsonify(series[-days:])


@app.route("/api/readiness")
def readiness_endpoint():
    """Trainingsbereitschaft heute (Ampel + Begründung)."""
    return jsonify(readiness())


@app.route("/api/goals", methods=["GET", "POST"])
def goals():
    if request.method == "GET":
        return jsonify(get_goals_with_progress(request.args.get("status", "active")))

    data = request.json or {}
    if not data.get("title"):
        return jsonify({"error": "title fehlt"}), 400
    conn = get_connection()
    cur = conn.execute("""
        INSERT INTO goals (title, goal_type, target_date, target_value, sport_type, priority, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (data["title"], data.get("goal_type", "race"), data.get("target_date"),
          data.get("target_value"), data.get("sport_type"),
          data.get("priority", "A"), data.get("notes")))
    conn.commit()
    goal_id = cur.lastrowid
    conn.close()
    return jsonify({"id": goal_id, "status": "created"}), 201


@app.route("/api/goals/<int:goal_id>", methods=["PATCH", "DELETE"])
def goal_detail(goal_id):
    conn = get_connection()
    if request.method == "DELETE":
        conn.execute("UPDATE goals SET status='dropped' WHERE id=?", (goal_id,))
    else:
        data = request.json or {}
        allowed = {"title", "goal_type", "target_date", "target_value",
                   "sport_type", "priority", "status", "notes"}
        fields = {k: v for k, v in data.items() if k in allowed}
        if fields:
            sets = ", ".join(f"{k}=?" for k in fields)
            conn.execute(f"UPDATE goals SET {sets} WHERE id=?",
                         (*fields.values(), goal_id))
    conn.commit()
    conn.close()
    return jsonify({"status": "ok"})


@app.route("/api/settings", methods=["GET", "POST"])
def settings():
    keys = ["max_hr", "lthr", "resting_hr", "ftp", "weight_kg", "hr_zones", "startup_sync_days",
            "hr_zone_mode", "hr_zone_method", "hr_zone_pcts", "auto_plan_mode", "onboarding_done",
            "update_check_url"]
    if request.method == "GET":
        return jsonify({k: get_setting(k) for k in keys})
    for k, v in (request.json or {}).items():
        if k in keys:
            set_setting(k, v)
    # Bei Prozent-Modus: Zonen aus max_hr/Ruhepuls/Methode neu ableiten
    try:
        from metrics import apply_hr_zone_mode
        zones = apply_hr_zone_mode()
    except Exception:
        zones = get_setting("hr_zones")
    return jsonify({"status": "ok", "hr_zones": zones})


@app.route("/api/planner-prefs", methods=["GET", "POST"])
def planner_prefs():
    """Planungs-Einstellungen (Verfügbarkeit + Anpassungs-Politik)."""
    from planner import PLANNER_DEFAULTS, prefs as _prefs
    if request.method == "GET":
        return jsonify({"defaults": PLANNER_DEFAULTS, "current": _prefs()})
    # nur bekannte Schlüssel übernehmen, leere Felder ignorieren
    incoming = request.json or {}
    merged = dict(_prefs())
    for k in PLANNER_DEFAULTS:
        if k in incoming and incoming[k] is not None:
            merged[k] = incoming[k]
    set_setting("planner_prefs", merged)
    return jsonify({"status": "ok", "current": merged})


@app.route("/api/plan")
def plan():
    """Geplante Workouts. Query: days (default 14, ab heute-1)."""
    days = int(request.args.get("days", 14))
    start = (date.today() - timedelta(days=1)).isoformat()
    end   = (date.today() + timedelta(days=days)).isoformat()
    return jsonify({"phase": get_current_phase(), "workouts": get_plan(start, end)})


@app.route("/api/plan/<int:plan_id>", methods=["PATCH"])
def plan_update(plan_id):
    data = request.json or {}
    allowed = {"status", "date", "title", "description", "duration_min", "intensity", "sport_type"}
    fields = {k: v for k, v in data.items() if k in allowed}
    if fields:
        conn = get_connection()
        sets = ", ".join(f"{k}=?" for k in fields)
        conn.execute(f"UPDATE planned_workouts SET {sets} WHERE id=?", (*fields.values(), plan_id))
        conn.commit(); conn.close()
    return jsonify({"status": "ok"})


@app.route("/api/plan.ics")
def plan_ics():
    """Trainingsplan + Wettkämpfe als iCalendar (Apple Kalender Import)."""
    conn = get_connection()
    workouts = conn.execute("""
        SELECT * FROM planned_workouts
        WHERE date >= date('now','-7 days') ORDER BY date""").fetchall()
    conn.close()
    goals = get_goals("active")

    def esc(s):
        return (s or "").replace(",", "\\,").replace(";", "\\;").replace("\n", "\\n")

    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//AthleteAI//Trainingsplan//DE",
             "X-WR-CALNAME:Athlete.AI Training"]
    for w in workouts:
        d = w["date"].replace("-", "")
        icon = {"race": "🏁", "hard": "🔥", "rest": "😴"}.get(w["intensity"], "🏃")
        lines += ["BEGIN:VEVENT",
                  f"UID:athleteai-plan-{w['id']}@local",
                  f"DTSTART;VALUE=DATE:{d}",
                  f"SUMMARY:{icon} {esc(w['title'])}" + (f" ({w['duration_min']}min)" if w["duration_min"] else ""),
                  f"DESCRIPTION:{esc(w['description'])}",
                  "END:VEVENT"]
    for g in goals:
        if not g.get("target_date"):
            continue
        d = g["target_date"].replace("-", "")
        lines += ["BEGIN:VEVENT",
                  f"UID:athleteai-goal-{g['id']}@local",
                  f"DTSTART;VALUE=DATE:{d}",
                  f"SUMMARY:🏁 [{g['priority']}] {esc(g['title'])}",
                  f"DESCRIPTION:Ziel: {esc(g.get('target_value'))}\\n{esc(g.get('notes'))}",
                  "END:VEVENT"]
    lines.append("END:VCALENDAR")
    from flask import Response
    return Response("\r\n".join(lines), mimetype="text/calendar",
                    headers={"Content-Disposition": "attachment; filename=trainingsplan.ics"})


@app.route("/api/activity/<activity_id>/analysis")
def activity_analysis(activity_id):
    from analysis import analyze_activity
    force = request.args.get("force") == "1"
    return jsonify(analyze_activity(activity_id, force=force))


@app.route("/api/activity/<activity_id>/streams")
def activity_streams(activity_id):
    """HF + Pace (geglättet) für die Overlay-Grafik."""
    from analysis import resolve_strava_id, fetch_streams, _token
    conn = get_connection()
    act = conn.execute("SELECT * FROM activities WHERE id=?", (activity_id,)).fetchone()
    conn.close()
    if not act:
        return jsonify({"error": "Aktivität nicht gefunden"})
    try:
        act = dict(act)
        aid = str(act.get("id") or activity_id)
        src = (act.get("source") or "").lower()
        s = None
        # 1) HF-Verlauf bevorzugt aus GARMIN (dort liegen die meisten Einheiten)
        if src == "garmin" or aid.startswith("garmin_"):
            try:
                from garmin_import import fetch_garmin_streams
                gid = aid.split("garmin_", 1)[-1]
                gs = fetch_garmin_streams(gid)
                if gs and gs.get("heartrate") and any(x is not None for x in gs["heartrate"]):
                    s = gs
            except Exception:
                s = None
        # 2) Fallback: STRAVA-Streams
        if s is None:
            token = _token()
            sid = resolve_strava_id(act, token)
            if not sid:
                return jsonify({"error": "Kein HF-Verlauf verfügbar (weder Garmin- noch Strava-Streams)."})
            s = fetch_streams(sid, token)
        t = s.get("time", []); d = s.get("distance", []); hr = s.get("heartrate", [])
        v = s.get("velocity_smooth", [])
        alt = s.get("altitude", []); temp = s.get("temp", [])
        ll = s.get("latlng", [])
        # Fallback-Zeitachse aus Sample-Index, falls der Stream keine Zeit liefert
        if not t:
            n0 = max(len(hr), len(v), len(alt))
            if n0:
                t = list(range(n0))
        # auf ~200 Punkte ausdünnen (feinere Kurven)
        n = len(t); step = max(1, n // 200)
        idx = list(range(0, n, step))
        def pace(vel):  # m/s -> sec/km
            return round(1000 / vel) if vel and vel > 0.3 else None
        tvals = [x for x in temp if x is not None]
        # GPS-Track etwas dichter (~300 Punkte) für eine glatte Linie
        route = None
        if ll:
            lstep = max(1, len(ll) // 300)
            route = [[round(p[0], 5), round(p[1], 5)] for p in ll[::lstep]
                     if isinstance(p, (list, tuple)) and len(p) == 2]
        return jsonify({
            "t":   [round(t[i] / 60, 1) for i in idx],
            "km":  [round(d[i] / 1000, 2) if i < len(d) else None for i in idx],
            "hr":  [hr[i] if i < len(hr) else None for i in idx],
            "pace":[pace(v[i]) if i < len(v) else None for i in idx],
            "alt": [round(alt[i], 1) if i < len(alt) else None for i in idx] if alt else None,
            "temp":[temp[i] if i < len(temp) else None for i in idx] if temp else None,
            "avg_temp": round(sum(tvals) / len(tvals), 1) if tvals else None,
            "elev_gain": round(sum(max(0, alt[i] - alt[i-1]) for i in range(1, len(alt)))) if alt else None,
            "route": route,
        })
    except Exception as e:
        return jsonify({"error": str(e)})


@app.route("/api/activity/<activity_id>/diagnose")
def activity_diagnose(activity_id):
    from diagnose import diagnose
    return jsonify(diagnose(activity_id))


@app.route("/api/workout/<int:wid>/fit")
def workout_fit(wid):
    """Strukturierte Einheit als Garmin-Workout (.fit) zum Laden auf die Uhr."""
    import json as _json
    from flask import Response
    conn = get_connection()
    row = conn.execute("SELECT * FROM planned_workouts WHERE id=?", (wid,)).fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "Einheit nicht gefunden"}), 404
    row = dict(row)
    from workoutinfo import blocks_for
    blocks, _from_desc = blocks_for(row)
    if not blocks:
        return jsonify({"error": "Keine strukturierten Intervalle (auch nicht aus der Beschreibung) erkennbar."}), 400

    # optionale benannte Pace-Marker des Athleten (z.B. {"MP":330,"HMP":315})
    markers = {}
    try:
        raw = get_setting("pace_markers")
        if raw:
            markers = _json.loads(raw) if isinstance(raw, str) else raw
    except Exception:
        markers = {}

    try:
        from fitexport import build_fit
        data = build_fit(row.get("title") or "Athlete.AI", row.get("sport_type") or "Run",
                         blocks, markers)
    except ImportError:
        return jsonify({"error": "fit-tool nicht installiert. Bitte 'pip install fit-tool' ausführen."}), 500
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    safe = "".join(c if c.isalnum() else "_" for c in (row.get("title") or "workout"))[:40]
    fname = f"{(row.get('date') or '')[:10]}_{safe or 'workout'}.fit"
    return Response(data, mimetype="application/octet-stream",
                    headers={"Content-Disposition": f"attachment; filename={fname}"})


@app.route("/api/workout/<int:wid>/garmin-upload", methods=["POST"])
def workout_garmin_upload(wid):
    """Strukturierte Einheit direkt als Workout zu Garmin Connect hochladen."""
    import json as _json
    conn = get_connection()
    row = conn.execute("SELECT * FROM planned_workouts WHERE id=?", (wid,)).fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "Einheit nicht gefunden"}), 404
    row = dict(row)
    from workoutinfo import blocks_for
    blocks, _from_desc = blocks_for(row)
    if not blocks:
        return jsonify({"error": "Keine strukturierten Intervalle (auch nicht aus der Beschreibung) erkennbar."}), 400

    markers = {}
    try:
        raw = get_setting("pace_markers")
        if raw:
            markers = _json.loads(raw) if isinstance(raw, str) else raw
    except Exception:
        markers = {}

    try:
        from fitexport import build_garmin_workout_json
        payload = build_garmin_workout_json(row.get("title") or "Athlete.AI",
                                            row.get("sport_type") or "Run", blocks, markers)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    try:
        from garmin_import import get_client
        client = get_client()
        result = client.upload_workout(payload)
    except RuntimeError as e:
        if "GARMIN_LOGIN_REQUIRED" in str(e):
            # Dashboard öffnet daraufhin den bestehenden Garmin-Login-/MFA-Dialog
            return jsonify({"login_required": True}), 401
        return jsonify({"error": str(e)}), 500
    except Exception as e:
        return jsonify({"error": f"Upload fehlgeschlagen: {e}"}), 500

    wo_id = None
    if isinstance(result, dict):
        wo_id = result.get("workoutId") or result.get("workoutid")
    return jsonify({"ok": True, "workout_id": wo_id,
                    "message": "Workout an Garmin Connect gesendet. Auf der Uhr synchronisieren."})


@app.route("/api/workout/<int:wid>/detail")
def workout_detail(wid):
    """Reichhaltige Detailansicht einer geplanten/erledigten Einheit."""
    import json as _json
    conn = get_connection()
    row = conn.execute("SELECT * FROM planned_workouts WHERE id=?", (wid,)).fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "Einheit nicht gefunden"}), 404
    row = dict(row)
    from workoutinfo import brief
    info = brief(row)
    actuals = None
    if row.get("actuals_json"):
        try:
            actuals = _json.loads(row["actuals_json"])
        except Exception:
            actuals = None

    # Verknüpfte, tatsächlich absolvierte Aktivität (Ist vs. Soll)
    activity = None
    if row.get("matched_activity_id"):
        conn = get_connection()
        a = conn.execute("SELECT * FROM activities WHERE id=?", (row["matched_activity_id"],)).fetchone()
        an = conn.execute("SELECT metrics_json FROM activity_analysis WHERE activity_id=?",
                          (row["matched_activity_id"],)).fetchone()
        conn.close()
        if a:
            a = dict(a)
            m = {}
            if an:
                try:
                    m = _json.loads(an["metrics_json"])
                except Exception:
                    m = {}
            pace = a.get("avg_pace_sec")
            activity = {
                "id": a["id"], "name": a.get("name"), "source": a.get("source"),
                "distance_km": round(a["distance_m"] / 1000, 2) if a.get("distance_m") else None,
                "duration_min": round((a.get("duration_sec") or 0) / 60),
                "avg_hr": a.get("avg_hr"), "max_hr": a.get("max_hr"),
                "avg_pace": (f"{pace // 60}:{pace % 60:02d}" if pace else None),
                "elevation_m": round(a["elevation_m"]) if a.get("elevation_m") is not None else None,
                "avg_temp_c": a.get("avg_temp_c"),
                "decoupling_pct": m.get("decoupling_pct"),
                "pace_decay_pct": m.get("pace_decay_pct"),
            }

    return jsonify({"workout": row, "info": info, "actuals": actuals, "activity": activity,
                    "has_steps": bool(info.get("segments"))})


@app.route("/api/workout/<int:wid>/strava-note")
def workout_strava_note(wid):
    """Vereinfachte Beschreibung zum Kopieren in die Strava-Aktivität."""
    conn = get_connection()
    row = conn.execute("SELECT * FROM planned_workouts WHERE id=?", (wid,)).fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "Einheit nicht gefunden"}), 404
    from workoutinfo import strava_note
    return jsonify({"note": strava_note(dict(row))})


@app.route("/api/match", methods=["POST"])
def match_now():
    """Geplante Einheiten manuell mit Aktivitäten verknüpfen (sonst beim Import)."""
    from matcher import auto_match
    days = int((request.json or {}).get("days", 21))
    return jsonify(auto_match(days))


@app.route("/api/landing")
def landing_data():
    """Aggregierte Live-Infos für die Startseite: Form, nächstes Training,
    aktuelle Schwächen, Prognose, Datenaktualität."""
    from datetime import datetime as _dt
    from metrics import readiness
    from diagnose import LIMITER_LABEL
    today = date.today().isoformat()

    r = readiness()
    form = r.get("form", {})

    conn = get_connection()
    # Datenaktualität: neueste Aktivität
    newest = conn.execute("SELECT MAX(substr(replace(start_date,'T',' '),1,10)) FROM activities").fetchone()[0]
    age_days = None
    if newest:
        try:
            age_days = (date.today() - _dt.strptime(newest, "%Y-%m-%d").date()).days
        except Exception:
            age_days = None

    # nächste geplante Einheit
    nw = conn.execute("""
        SELECT * FROM planned_workouts
        WHERE event_type='training' AND date >= ? AND (status IS NULL OR status != 'done')
        ORDER BY date LIMIT 1""", (today,)).fetchone()
    next_workout = dict(nw) if nw else None

    # Schwächen: häufigste Limiter-Tags der letzten 8 Wochen
    eight_w = (date.today() - timedelta(weeks=8)).isoformat()
    rows = conn.execute("SELECT limiters FROM session_feedback WHERE date >= ?", (eight_w,)).fetchall()
    counts = {}
    for row in rows:
        for tag in (row[0] or "").split(","):
            tag = tag.strip()
            if tag:
                counts[tag] = counts.get(tag, 0) + 1
    top_tags = sorted(counts, key=counts.get, reverse=True)[:3]
    weaknesses = [{"label": LIMITER_LABEL.get(t, t), "count": counts[t], "tag": t} for t in top_tags]

    # offene Erkenntnisse als Fallback/Ergänzung
    open_ins = [dict(x) for x in conn.execute(
        "SELECT title, suspected_cause FROM insights WHERE status='open' ORDER BY date DESC LIMIT 3")]

    # Datenfrische: letzter erfolgreicher Import (run_at ist UTC)
    li = conn.execute("SELECT MAX(run_at) FROM import_log WHERE status='success'").fetchone()[0]
    last_import_min = None
    if li:
        try:
            last_import_min = int((_dt.utcnow() - _dt.strptime(li[:19], "%Y-%m-%d %H:%M:%S")).total_seconds() // 60)
            last_import_min = max(0, last_import_min)
        except Exception:
            last_import_min = None

    # Diese-Woche-Bilanz (für Erfolge)
    wk = (date.today() - timedelta(days=7)).isoformat()
    wkrow = conn.execute("""SELECT COUNT(*), COALESCE(SUM(distance_m),0), COALESCE(SUM(duration_sec),0)
        FROM activities WHERE substr(replace(start_date,'T',' '),1,10) >= ?""", (wk,)).fetchone()
    week_sessions, week_m, week_sec = wkrow[0], wkrow[1], wkrow[2]

    # jüngste erfasste Wettkampfzeit
    rr = conn.execute("""SELECT metric, value_text FROM performance_log
        WHERE metric LIKE 'race_%' AND (deleted IS NULL OR deleted=0) AND value_text IS NOT NULL
        ORDER BY date DESC LIMIT 1""").fetchone()

    # HF-Drift der analysierten Einheiten (für Stärke)
    import json as _j
    decs = []
    for x in conn.execute("SELECT metrics_json FROM activity_analysis").fetchall():
        try:
            v = _j.loads(x[0]).get("decoupling_pct")
            if v is not None:
                decs.append(v)
        except Exception:
            pass
    conn.close()

    # Marathon-Prognose
    pred = None
    try:
        from predict import predict_races
        pr = predict_races()
        m = pr.get("predictions", {}).get("race_marathon") if pr.get("have_data") else None
        if m:
            pred = {"sec": m["sec"], "actual": m.get("actual", False)}
    except Exception:
        pass

    # Stärken (datenbasiert, best effort)
    strengths = []
    if len(decs) >= 3 and (sum(decs) / len(decs)) < 5:
        strengths.append("Stabile aerobe Ausdauer – geringe HF-Drift")
    if week_sessions >= 5:
        strengths.append(f"Hohe Konstanz – {week_sessions} Einheiten/Woche")
    try:
        import strength as _st
        if any((s.get("trend_e1rm") or 0) > 0 for s in _st.summary()):
            strengths.append("Kraft im Aufbau – e1RM steigt")
    except Exception:
        pass

    # Erfolge
    achievements = []
    if week_sessions:
        achievements.append(f"Diese Woche: {week_sessions} Einheiten · {round(week_m/1000)} km · {round(week_sec/3600,1)} h")
    try:
        from metrics import compute_fitness
        ctls = [p.get("ctl") for p in compute_fitness() if p.get("ctl") is not None]
        if ctls and form.get("ctl") is not None and round(form["ctl"]) >= round(max(ctls)):
            achievements.append(f"Form auf Saisonhoch (CTL {round(form['ctl'])})")
    except Exception:
        pass
    if rr and rr[1]:
        lbl = {"race_5k": "5 km", "race_10k": "10 km", "race_hm": "Halbmarathon",
               "race_marathon": "Marathon", "hyrox": "Hyrox"}.get(rr[0], rr[0])
        achievements.append(f"Letzte Wettkampfzeit {lbl}: {rr[1]}")

    return jsonify({
        "ctl": round(form["ctl"]) if form.get("ctl") is not None else None,
        "tsb": round(form["tsb"]) if form.get("tsb") is not None else None,
        "readiness": r.get("level"),
        "readiness_advice": r.get("advice"),
        "next_workout": next_workout,
        "weaknesses": weaknesses,
        "strengths": strengths,
        "achievements": achievements,
        "open_insights": open_ins,
        "marathon_pred": pred,
        "newest_activity": newest,
        "data_age_days": age_days,
        "last_import_min_ago": last_import_min,
        "last_import": li,
        "startup_sync_days": get_setting("startup_sync_days") or 3,
        "today": today,
    })


@app.route("/api/feedback/<activity_id>", methods=["GET"])
def feedback_get(activity_id):
    return jsonify(get_feedback(activity_id) or {})


@app.route("/api/feedback", methods=["POST"])
def feedback_post():
    data = request.json or {}
    if not data.get("activity_id"):
        return jsonify({"error": "activity_id erforderlich"}), 400
    upsert_feedback(data)
    return jsonify({"status": "ok"})


@app.route("/api/insights", methods=["GET", "POST"])
def insights():
    if request.method == "GET":
        return jsonify(get_insights(request.args.get("status")))
    data = request.json or {}
    if not data.get("title"):
        return jsonify({"error": "title erforderlich"}), 400
    return jsonify({"id": add_insight(data)}), 201


@app.route("/api/insights/<int:iid>", methods=["PATCH"])
def insight_patch(iid):
    update_insight(iid, request.json or {})
    return jsonify({"status": "ok"})


@app.route("/api/weekly-report")
def weekly_report_endpoint():
    from analysis import weekly_report
    offset = int(request.args.get("offset", 0))
    return jsonify(weekly_report(offset))


@app.route("/api/phases")
def phases():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM plan_phases ORDER BY start_date").fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/performance", methods=["GET", "POST"])
def performance():
    from performance import summary, autocapture, parse_time, TIME_METRICS
    from database import add_perf
    if request.method == "GET":
        if request.args.get("autocapture") == "1":
            autocapture()
        return jsonify(summary())
    # POST: manueller Eintrag (Zeiten als 'mm:ss'/'h:mm:ss' erlaubt)
    data = request.json or {}
    metric = data.get("metric")
    if not metric:
        return jsonify({"error": "metric erforderlich"}), 400
    val = data.get("value")
    if metric in TIME_METRICS and isinstance(val, str) and ":" in val:
        val = parse_time(val)
    pid = add_perf({"metric": metric, "date": data.get("date"),
                    "value_num": float(val) if val not in (None, "") else None,
                    "value_text": data.get("value_text"), "unit": data.get("unit"),
                    "source": "manual", "note": data.get("note")})
    return jsonify({"id": pid}), 201


@app.route("/api/performance/<int:pid>", methods=["PATCH", "DELETE"])
def performance_item(pid):
    from database import set_perf_deleted, update_perf
    if request.method == "DELETE":
        set_perf_deleted(pid, 1)            # Soft-Delete (zurücksetzbar)
        return jsonify({"status": "deleted"})
    data = request.json or {}
    if data.get("restore"):
        set_perf_deleted(pid, 0)
        return jsonify({"status": "restored"})
    update_perf(pid, data)
    return jsonify({"status": "ok"})


@app.route("/api/performance/history/<metric>")
def performance_history(metric):
    """Voller Verlauf inkl. gelöschter Einträge (für 'zurücksetzen')."""
    from database import list_perf
    return jsonify(list_perf(metric, include_deleted=True))


@app.route("/api/exercises")
def exercises_list():
    from database import get_exercises
    from strength import seed_default_exercises
    seed_default_exercises()
    return jsonify(get_exercises())


@app.route("/api/strength", methods=["GET", "POST"])
def strength_route():
    from database import add_strength_set, get_or_create_exercise, get_strength_sets
    import strength as st
    if request.method == "GET":
        st.seed_default_exercises()
        return jsonify({"summary": st.summary(), "recent": get_strength_sets(days=21)})
    data = request.json or {}
    ex_name = (data.get("exercise") or "").strip()
    if not ex_name:
        return jsonify({"error": "exercise erforderlich"}), 400
    eid = get_or_create_exercise(ex_name, data.get("category", "accessory"), data.get("unit", "kg"))
    date_ = data.get("date")
    sets = data.get("sets")
    if not sets:  # einzelner Satz
        sets = [{"weight_kg": data.get("weight_kg"), "reps": data.get("reps"),
                 "rpe": data.get("rpe"), "is_warmup": data.get("is_warmup", 0)}]
    ids = []
    for i, s in enumerate(sets, start=1):
        ids.append(add_strength_set({"date": date_, "exercise_id": eid, "set_no": i,
                                     "weight_kg": s.get("weight_kg"), "reps": s.get("reps"),
                                     "rpe": s.get("rpe"), "is_warmup": s.get("is_warmup", 0),
                                     "note": data.get("note")}))
    return jsonify({"ids": ids, "e1rm": st.e1rm(sets[-1].get("weight_kg"), sets[-1].get("reps"))}), 201


@app.route("/api/strength/<int:sid>", methods=["DELETE"])
def strength_delete(sid):
    from database import delete_strength_set
    delete_strength_set(sid)
    return jsonify({"status": "deleted"})


@app.route("/api/strength/progression/<int:eid>")
def strength_progression(eid):
    from strength import progression
    return jsonify(progression(eid))


@app.route("/api/hyrox", methods=["GET", "POST"])
def hyrox_route():
    from database import get_hyrox_sims
    import hyrox as hx
    if request.method == "GET":
        sims = get_hyrox_sims()
        return jsonify({"sims": sims,
                        "latest": hx.analyze(sims[0]["id"]) if sims else None})
    data = request.json or {}
    sid = hx.create_sim(data.get("date"), data.get("division", "Open"),
                        data.get("splits", []), data.get("note"))
    return jsonify({"id": sid, "analysis": hx.analyze(sid)}), 201


@app.route("/api/hyrox/sequence")
def hyrox_sequence():
    import hyrox as hx
    div = request.args.get("division", "Open")
    seq = [{"kind": k, "name": n, "target_sec": hx.target_for(div, k, n)} for k, n in hx.sequence()]
    return jsonify({"division": div, "sequence": seq})


@app.route("/api/hyrox/<int:sid>", methods=["GET", "DELETE"])
def hyrox_item(sid):
    import hyrox as hx
    from database import delete_hyrox_sim
    if request.method == "DELETE":
        delete_hyrox_sim(sid)
        return jsonify({"status": "deleted"})
    return jsonify(hx.analyze(sid))


@app.route("/api/tests", methods=["GET", "POST"])
def tests_route():
    from database import add_test, get_tests, mark_test_applied
    import json as _json
    from tests import apply_test
    if request.method == "GET":
        return jsonify(get_tests())
    data = request.json or {}
    tt = data.get("test_type")
    if not tt:
        return jsonify({"error": "test_type erforderlich"}), 400
    derived = apply_test(tt, data.get("result_text"), data.get("avg_hr"), data.get("date"))
    tid = add_test({"date": data.get("date"), "test_type": tt,
                    "result_text": data.get("result_text"), "avg_hr": data.get("avg_hr"),
                    "derived": _json.dumps(derived), "applied": 1, "note": data.get("note")})
    return jsonify({"id": tid, "derived": derived}), 201


@app.route("/api/interference")
def interference_route():
    """Belastung getrennt nach Disziplin (Lauf vs. Kraft/Hyrox)."""
    from interference import summary as _isum
    return jsonify(_isum())


@app.route("/api/best-efforts", methods=["POST"])
def best_efforts_route():
    """Scannt Läufe und aktualisiert Best-Efforts (schnellste Abschnitte)."""
    from bestefforts import extract
    days = int((request.json or {}).get("days", 60))
    try:
        return jsonify(extract(days))
    except Exception as e:
        return jsonify({"error": str(e)})


@app.route("/api/morning", methods=["GET", "POST"])
def morning_route():
    from database import upsert_morning, get_morning
    if request.method == "GET":
        d = request.args.get("date", date.today().isoformat())
        return jsonify(get_morning(d) or {"date": d})
    data = request.json or {}
    data.setdefault("date", date.today().isoformat())
    upsert_morning(data)
    return jsonify({"status": "ok"})


@app.route("/api/injuries", methods=["GET", "POST"])
def injuries_route():
    from database import add_injury, get_injuries
    if request.method == "GET":
        return jsonify(get_injuries(request.args.get("status")))
    data = request.json or {}
    if not data.get("area"):
        return jsonify({"error": "area erforderlich"}), 400
    return jsonify({"id": add_injury(data)}), 201


@app.route("/api/injuries/<int:iid>", methods=["PATCH"])
def injury_patch(iid):
    from database import update_injury
    update_injury(iid, request.json or {})
    return jsonify({"status": "ok"})


@app.route("/api/trends/efficiency")
def trends_efficiency():
    """Aerobe-Effizienz-Trend (Pace bei HF über Zeit)."""
    from trends import aerobic_efficiency
    days = int(request.args.get("days", 120))
    return jsonify(aerobic_efficiency(days))


@app.route("/api/predict")
def predict_route():
    """Renn-Prognosen (Riegel) + Ziel-Abgleich + Hyrox-Projektion."""
    from predict import full
    return jsonify(full())


@app.route("/api/env", methods=["GET", "POST"])
def env_route():
    """Zugangsdaten (.env) anzeigen/bearbeiten. Secrets werden maskiert."""
    import appdata
    if request.method == "GET":
        return jsonify({"keys": appdata.read_env_masked(), "path": str(appdata.ENV_PATH)})
    data = request.json or {}
    # leere Strings bei Secrets = unverändert lassen (None überspringt write)
    updates = {}
    for k, v in data.items():
        if k in appdata.SECRET_KEYS and (v is None or v == ""):
            continue
        updates[k] = v
    appdata.write_env(updates)
    return jsonify({"status": "ok"})


@app.route("/api/env/import", methods=["POST"])
def env_import():
    """Komplette .env aus eingefügtem Text übernehmen."""
    import appdata
    n = appdata.import_env_text((request.json or {}).get("text", ""))
    return jsonify({"status": "ok", "imported": n})


@app.route("/api/db/info")
def db_info():
    import appdata, os as _os
    p = appdata.DB_PATH
    return jsonify({"path": str(p), "exists": p.exists(),
                    "size_kb": round(p.stat().st_size/1024) if p.exists() else 0,
                    "data_dir": str(appdata.DATA_DIR)})


@app.route("/api/db/export")
def db_export():
    """Aktuelle Datenbank zum Download (Backup / Übertragung auf anderes System)."""
    from flask import send_file
    import appdata
    from datetime import datetime as _dt
    if not appdata.DB_PATH.exists():
        return jsonify({"error": "keine Datenbank"}), 404
    name = "athlete_training_%s.db" % _dt.now().strftime("%Y%m%d")
    return send_file(str(appdata.DB_PATH), as_attachment=True, download_name=name)


@app.route("/api/db/import", methods=["POST"])
def db_import():
    """Datenbank von einem anderen System übernehmen (mit Auto-Backup)."""
    import appdata, sqlite3, shutil
    from datetime import datetime as _dt
    f = request.files.get("file")
    if not f:
        return jsonify({"error": "keine Datei hochgeladen"}), 400
    tmp = appdata.DATA_DIR / "_upload.tmp"
    f.save(str(tmp))
    # validieren: echte SQLite + erwartete Tabelle vorhanden
    try:
        con = sqlite3.connect(f"file:{tmp}?mode=ro", uri=True)
        has = con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='activities'").fetchone()
        con.close()
        if not has:
            tmp.unlink(missing_ok=True)
            return jsonify({"error": "Datei ist keine gültige Athlete.AI-Datenbank (Tabelle 'activities' fehlt)"}), 400
    except Exception as e:
        tmp.unlink(missing_ok=True)
        return jsonify({"error": f"keine gültige SQLite-Datei: {e}"}), 400
    # aktuelle DB sichern, dann ersetzen
    if appdata.DB_PATH.exists():
        bak = appdata.DATA_DIR / ("training.backup-%s.db" % _dt.now().strftime("%Y%m%d-%H%M%S"))
        try: shutil.copy2(appdata.DB_PATH, bak)
        except Exception: pass
    shutil.move(str(tmp), str(appdata.DB_PATH))
    # Schema sicherstellen (neue Spalten/Tabellen ergänzen)
    try: init_db()
    except Exception: pass
    return jsonify({"status": "ok"})


@app.route("/api/explain")
def explain():
    """Kontextuelle Erklärungen je Element aus den aktuellen Werten."""
    from explain import build_explanations
    return jsonify(build_explanations())


@app.route("/api/knowledge")
def knowledge():
    """Wissensbasis: Prinzipien je Engine-Feature + Quellen."""
    refs = {r["id"]: r for r in get_references()}
    principles = get_principles()
    for p in principles:
        ids = [i.strip() for i in (p.get("reference_ids") or "").split(",") if i.strip()]
        p["references"] = [refs[i] for i in ids if i in refs]
    return jsonify({"principles": principles, "references": list(refs.values())})


@app.route("/api/calendar")
def calendar():
    """Alle Plan-Einträge in einem Zeitraum (für Kalenderansicht)."""
    start = request.args.get("start")
    end   = request.args.get("end")
    if not (start and end):
        start = (date.today() - timedelta(days=date.today().weekday())).isoformat()
        end   = (date.today() + timedelta(days=35)).isoformat()
    return jsonify(get_planned_range(start, end))


@app.route("/api/activities-range")
def activities_range():
    """Absolvierte (importierte) Aktivitäten in einem Zeitraum – für die Ist-Anzeige
    im Kalender. Enthält 'matched' (ob mit einer Plan-Einheit verknüpft)."""
    start = request.args.get("start"); end = request.args.get("end")
    if not (start and end):
        return jsonify([])
    conn = get_connection()
    rows = conn.execute("""
        SELECT * FROM activities
        WHERE substr(replace(start_date,'T',' '),1,10) BETWEEN ? AND ?
        ORDER BY start_date""", (start, end)).fetchall()
    matched_ids = set(r[0] for r in conn.execute(
        "SELECT matched_activity_id FROM planned_workouts WHERE matched_activity_id IS NOT NULL").fetchall())
    conn.close()
    out = []
    for r in rows:
        a = dict(r)
        pace = a.get("avg_pace_sec")
        out.append({
            "id": a["id"], "name": a.get("name"), "sport_type": a.get("sport_type"),
            "source": a.get("source"), "date": (a.get("start_date") or "")[:10],
            "distance_km": round(a["distance_m"] / 1000, 2) if a.get("distance_m") else None,
            "duration_formatted": format_duration(a.get("duration_sec")),
            "pace_formatted": format_pace(pace), "avg_hr": a.get("avg_hr"),
            "elevation_m": a.get("elevation_m"), "avg_temp_c": a.get("avg_temp_c"),
            "matched": a["id"] in matched_ids,
        })
    return jsonify(out)


@app.route("/api/day-constraint", methods=["GET", "POST"])
def day_constraint():
    """Verfügbarkeit/Ort je Tag (nur Laufen / nur Studio / frei, Ort, Zeitbudget)."""
    cons = get_setting("day_constraints") or {}
    if not isinstance(cons, dict):
        cons = {}
    if request.method == "GET":
        return jsonify(cons)
    data = request.json or {}
    d = data.get("date")
    if not d:
        return jsonify({"error": "date erforderlich"}), 400
    if data.get("clear"):
        cons.pop(d, None)
    else:
        cons[d] = {"mode": data.get("mode"), "location": data.get("location"),
                   "minutes": data.get("minutes")}
    set_setting("day_constraints", cons)
    return jsonify({"ok": True, "constraints": cons})


@app.route("/api/workout", methods=["POST"])
def workout_create():
    data = request.json or {}
    if not data.get("date") or not data.get("title"):
        return jsonify({"error": "date und title erforderlich"}), 400
    pid = add_planned(data)
    return jsonify({"id": pid, "status": "created"}), 201


@app.route("/api/workout/<int:pid>", methods=["PATCH", "DELETE"])
def workout_modify(pid):
    if request.method == "DELETE":
        delete_planned(pid)
        return jsonify({"status": "deleted"})
    update_planned(pid, request.json or {})
    return jsonify({"status": "ok"})


@app.route("/api/block-day", methods=["POST"])
def block_day():
    """Tag blockieren (Arbeit/Termin). Legt einen 'blocked'-Eintrag an."""
    data = request.json or {}
    if not data.get("date"):
        return jsonify({"error": "date erforderlich"}), 400
    pid = add_planned({"date": data["date"], "title": data.get("title", "Blockiert"),
                       "event_type": "blocked", "intensity": "rest", "sport_type": "Blocked",
                       "description": data.get("description", ""), "locked": 1})
    return jsonify({"id": pid, "status": "blocked"}), 201


@app.route("/api/auto-plan", methods=["GET", "POST"])
def auto_plan_ep():
    """Auto-Regelkreis: POST = einmal pro Woche generieren+anwenden (force erzwingt).
    GET = Modus + offene Hinweise (für Boot/Badge)."""
    if request.method == "POST":
        from planner import auto_plan
        force = bool((request.json or {}).get("force"))
        return jsonify(auto_plan(force=force))
    return jsonify({"mode": get_setting("auto_plan_mode", "on"),
                    "pending": get_setting("auto_plan_pending")})


@app.route("/api/auto-plan/undo", methods=["POST"])
def auto_plan_undo():
    """Macht die zuletzt automatisch generierten Einheiten rückgängig (Transparenz-Undo)."""
    pend = get_setting("auto_plan_pending") or {}
    ids = pend.get("created_ids") or []
    removed = 0
    for wid in ids:
        try:
            delete_planned(wid); removed += 1
        except Exception:
            pass
    set_setting("auto_plan_pending", None)
    return jsonify({"ok": True, "removed": removed})


@app.route("/api/auto-plan/dismiss", methods=["POST"])
def auto_plan_dismiss():
    """Blendet den Auto-Plan-Hinweis aus (behält die generierten Einheiten)."""
    set_setting("auto_plan_pending", None)
    return jsonify({"ok": True})


def _oauth_result_page(title, msg, ok=True):
    """Kleine Rückkehr-Seite nach dem Strava-OAuth-Redirect (mit Auto-Zurück)."""
    color = "#34d27b" if ok else "#ff5d5d"
    return (f"""<!doctype html><meta charset="utf-8">
<title>{title}</title>
<body style="font-family:system-ui,sans-serif;background:#0d0f12;color:#e6e8ea;
display:flex;min-height:100vh;align-items:center;justify-content:center;text-align:center">
<div><div style="font-size:2.4rem;margin-bottom:10px;color:{color}">{'✅' if ok else '⚠'}</div>
<h2 style="margin:.2rem 0">{title}</h2><p style="color:#9aa0a6">{msg}</p>
<p style="margin-top:18px"><a href="/app" style="color:#7aa2ff">← Zurück zur App</a></p>
<script>setTimeout(()=>location.href="/app",2500)</script></div></body>""")


# Kanonische Update-Quelle (kann per Setting `update_check_url` überschrieben werden)
DEFAULT_UPDATE_URL = "https://raw.githubusercontent.com/Roumus/Rathlete/main/VERSION"


def _read_version():
    try:
        return (_resource_base() / "VERSION").read_text(encoding="utf-8").strip()
    except Exception:
        return "?"


@app.route("/api/version")
def version_info():
    """Lokale Version + Abgleich gegen die entfernte VERSION-Datei auf GitHub.
    Quelle = Setting `update_check_url` oder DEFAULT_UPDATE_URL."""
    local = _read_version()
    url = get_setting("update_check_url") or DEFAULT_UPDATE_URL
    remote, update = None, False
    try:
        import urllib.request
        with urllib.request.urlopen(url, timeout=4) as r:
            remote = r.read().decode("utf-8").strip()
        update = bool(remote and remote != local)
    except Exception:
        pass
    frozen = bool(getattr(sys, "frozen", False))
    import shutil as _sh
    return jsonify({"local": local, "remote": remote, "update_available": update,
                    "can_self_update": (not frozen) and bool(_sh.which("git"))
                                       and (_resource_base() / ".git").exists()})


@app.route("/api/update/run", methods=["POST"])
def update_run():
    """Aktualisiert die Installation per `git pull` + `pip install` (nur Quell-/Git-Setup).
    In der .exe nicht möglich → klare Meldung."""
    import subprocess
    root = _resource_base()
    if getattr(sys, "frozen", False):
        return jsonify({"ok": False, "output": "",
                        "msg": "Im .exe-Modus nicht möglich – bitte die neue AthleteAI.exe laden."})
    if not (root / ".git").exists():
        return jsonify({"ok": False, "output": "",
                        "msg": "Kein git-Repo – Update nur über neue Datei/ZIP. (Mit GitHub: einmal `git clone`.)"})
    try:
        git = subprocess.run(["git", "-C", str(root), "pull", "--rebase"],
                             capture_output=True, text=True, timeout=120)
        out = (git.stdout or "") + (git.stderr or "")
        ok = git.returncode == 0
        if ok:
            try:
                pip = subprocess.run([sys.executable, "-m", "pip", "install", "-r",
                                      str(root / "requirements.txt")],
                                     capture_output=True, text=True, timeout=600)
                out += "\n\n[pip]\n" + ((pip.stdout or "")[-1200:] + (pip.stderr or "")[-600:])
            except Exception as e:
                out += f"\n[pip übersprungen: {e}]"
        return jsonify({"ok": ok, "output": out[-4000:],
                        "msg": "Aktualisiert – bitte App neu starten." if ok else "git pull fehlgeschlagen."})
    except FileNotFoundError:
        return jsonify({"ok": False, "output": "", "msg": "Git ist nicht installiert."})
    except Exception as e:
        return jsonify({"ok": False, "output": "", "msg": f"Update-Fehler: {e}"})


@app.route("/api/strava/config", methods=["GET", "POST"])
def strava_config():
    """Strava Client-ID/Secret speichern bzw. Verbindungsstatus lesen."""
    import appdata
    if request.method == "POST":
        d = request.json or {}
        upd = {}
        if d.get("client_id") is not None:
            upd["STRAVA_CLIENT_ID"] = str(d["client_id"]).strip()
        if d.get("client_secret"):
            upd["STRAVA_CLIENT_SECRET"] = str(d["client_secret"]).strip()
        if upd:
            appdata.write_env(upd)
            for k, v in upd.items():
                os.environ[k] = v
        return jsonify({"ok": True})
    env = appdata.read_env()
    return jsonify({"client_id": env.get("STRAVA_CLIENT_ID", ""),
                    "has_secret": bool(env.get("STRAVA_CLIENT_SECRET")),
                    "connected": bool(env.get("STRAVA_REFRESH_TOKEN"))})


@app.route("/api/strava/connect")
def strava_connect():
    """Leitet den Browser zur Strava-Autorisierung (OAuth) weiter."""
    import appdata
    from urllib.parse import urlencode
    from flask import redirect
    cid = appdata.read_env().get("STRAVA_CLIENT_ID") or os.getenv("STRAVA_CLIENT_ID")
    if not cid:
        return _oauth_result_page("Strava Client-ID fehlt",
                                  "Bitte zuerst in den Einstellungen Client-ID & Secret eintragen.", ok=False)
    redirect_uri = request.host_url.rstrip("/") + "/api/strava/callback"
    url = "https://www.strava.com/oauth/authorize?" + urlencode({
        "client_id": cid, "response_type": "code", "redirect_uri": redirect_uri,
        "approval_prompt": "auto", "scope": "activity:read_all"})
    return redirect(url)


@app.route("/api/strava/callback")
def strava_callback():
    """OAuth-Rückleitung von Strava: Code gegen Refresh-Token tauschen und speichern."""
    import appdata
    import requests as _rq
    code = request.args.get("code")
    err = request.args.get("error")
    if err or not code:
        return _oauth_result_page("Strava-Verbindung abgebrochen", f"Fehler: {err or 'kein Code'}.", ok=False)
    env = appdata.read_env()
    cid, sec = env.get("STRAVA_CLIENT_ID"), env.get("STRAVA_CLIENT_SECRET")
    try:
        r = _rq.post("https://www.strava.com/oauth/token", data={
            "client_id": cid, "client_secret": sec, "code": code,
            "grant_type": "authorization_code"}, timeout=20)
        r.raise_for_status()
        rt = (r.json() or {}).get("refresh_token")
        if not rt:
            raise RuntimeError("kein refresh_token erhalten")
        appdata.write_env({"STRAVA_REFRESH_TOKEN": rt})
        os.environ["STRAVA_REFRESH_TOKEN"] = rt
        if cid:
            os.environ["STRAVA_CLIENT_ID"] = cid
        if sec:
            os.environ["STRAVA_CLIENT_SECRET"] = sec
        return _oauth_result_page("Strava verbunden", "Du kannst jetzt importieren – zurück zur App.", ok=True)
    except Exception as e:
        return _oauth_result_page("Strava-Verbindung fehlgeschlagen", str(e), ok=False)


@app.route("/api/calendar-load")
def calendar_load():
    """Wochen-Last (Ist + Plan-Schätzung) für die 6 Kalenderzeilen + aktueller ACWR.
    Query: start = Montag der ersten Gitterzeile (YYYY-MM-DD)."""
    from metrics import daily_loads, acwr as _acwr
    start = request.args.get("start")
    try:
        d0 = datetime.strptime(start, "%Y-%m-%d").date()
    except Exception:
        d0 = date.today() - timedelta(days=date.today().weekday())
    dl = daily_loads() or {}
    # Plan-Schätzung je Einheit (TSS-artig: Dauer × Intensitätsfaktor)
    factor = {"easy": 40, "moderate": 60, "hard": 85, "race": 100, "rest": 0}
    end = (d0 + timedelta(days=41)).isoformat()
    planned = get_plan(d0.isoformat(), end) or []
    pl_by_day = {}
    for w in planned:
        if w.get("event_type") != "training" or w.get("status") == "done":
            continue
        mins = w.get("duration_min") or 0
        f = factor.get((w.get("intensity") or "easy"), 50)
        pl_by_day[w["date"]] = pl_by_day.get(w["date"], 0) + (mins / 60.0) * f

    weeks = []
    for wi in range(6):
        ws = d0 + timedelta(days=7 * wi)
        ist = plan = 0.0
        for i in range(7):
            ds = (ws + timedelta(days=i)).isoformat()
            ist += float(dl.get(ds) or 0)
            plan += float(pl_by_day.get(ds, 0))
        weeks.append({"week_start": ws.isoformat(), "ist": round(ist), "plan": round(plan)})
    ac = _acwr() or {}
    return jsonify({"weeks": weeks, "acwr": ac.get("acwr"),
                    "acute": ac.get("acute"), "chronic": ac.get("chronic_weekly")})


@app.route("/api/suggest")
def suggest():
    from planner import suggest_workout
    d = request.args.get("date", date.today().isoformat())
    return jsonify(suggest_workout(d, request.args.get("location")))


@app.route("/api/suggest-week")
def suggest_week():
    """Vorschläge für die nächsten N Tage – nur für freie, nicht blockierte Tage,
    unter Beachtung des Freeze-Fensters. Speichert NICHTS (Nutzer bestätigt)."""
    from planner import suggest_workout, prefs
    from datetime import datetime as _dt
    days = int(request.args.get("days", 7))
    location = request.args.get("location")
    start = request.args.get("start", date.today().isoformat())
    d0 = _dt.strptime(start, "%Y-%m-%d").date()
    p = prefs()
    freeze_h = int(p.get("freeze_next_hours", 24))
    cutoff = datetime.now() + timedelta(hours=freeze_h)

    existing = {w["date"]: w for w in get_plan(start, (d0 + timedelta(days=days)).isoformat())
                if w.get("event_type") == "training"}
    blocked = {w["date"] for w in get_plan(start, (d0 + timedelta(days=days)).isoformat())
               if w.get("event_type") == "blocked"}

    out = []
    for off in range(0, days):
        day = (d0 + timedelta(days=off)).isoformat()
        if datetime.combine(d0 + timedelta(days=off), datetime.min.time()) < cutoff:
            continue  # innerhalb Freeze-Fenster
        if day in blocked:
            out.append({"date": day, "skip": "blocked"}); continue
        if day in existing:
            out.append({"date": day, "skip": "planned", "title": existing[day]["title"]}); continue
        s = suggest_workout(day, location)
        if s.get("suggestion"):
            out.append({"date": day, "suggestion": s["suggestion"],
                        "readiness": s.get("readiness"), "reasons": s.get("reasons", [])})
    return jsonify({"start": start, "days": days, "freeze_next_hours": freeze_h, "items": out})


@app.route("/api/replan", methods=["POST"])
def replan():
    """Vorschlag zur Re-Planung bei blockiertem Tag (wendet NICHTS an)."""
    from planner import propose_replan
    data = request.json or {}
    if not data.get("date"):
        return jsonify({"error": "date erforderlich"}), 400
    return jsonify(propose_replan(data["date"]))


@app.route("/api/replan/apply", methods=["POST"])
def replan_apply():
    """Wendet bestätigte Verschiebungen an. proposals=[{workout_id,to,action}]."""
    for p in (request.json or {}).get("proposals", []):
        if p.get("action") == "move" and p.get("to"):
            update_planned(p["workout_id"], {"date": p["to"]})
        elif p.get("action") == "drop":
            update_planned(p["workout_id"], {"status": "skipped"})
        elif p.get("action") == "downgrade":
            update_planned(p["workout_id"], {"intensity": "easy", "title": "Easy Run (angepasst)",
                "description": "Auf locker angepasst (Plan-Neuausrichtung)."})
    return jsonify({"status": "applied"})


@app.route("/api/realign", methods=["POST"])
def realign():
    """Plan ab einem Datum an die tatsächliche Last/Spacing/ACWR anpassen (wendet NICHTS an)."""
    from planner import realign_from
    data = request.json or {}
    return jsonify(realign_from(data.get("date") or date.today().isoformat()))


@app.route("/api/generate-week", methods=["POST"])
def generate_week_route():
    """Balancierter Wochen-Vorschlag (Lastziel/harte Tage/Verfügbarkeit/Gewichtung). Wendet NICHTS an."""
    from planner import generate_week
    data = request.json or {}
    return jsonify(generate_week(data.get("date") or date.today().isoformat(), int(data.get("days", 7))))


@app.route("/api/generate-week/apply", methods=["POST"])
def generate_week_apply():
    """Übernimmt ausgewählte generierte Einheiten; optional vorherige Auto-Einheiten ersetzen."""
    data = request.json or {}
    if data.get("replace"):
        for wid in data.get("replaceable", []):
            try:
                delete_planned(wid)
            except Exception:
                pass
    n = 0
    for pr in data.get("proposals", []):
        s = dict(pr.get("suggestion") or {})
        s["date"] = pr.get("date"); s["auto"] = 1; s["event_type"] = "training"
        if pr.get("reason"):
            s["plan_reason"] = pr["reason"]
        if s.get("date"):
            add_planned(s); n += 1
    return jsonify({"ok": True, "added": n})


@app.route("/api/locations", methods=["GET", "POST"])
def locations():
    if request.method == "GET":
        return jsonify(get_locations())
    data = request.json or {}
    lid = add_location(data.get("name", "Neuer Ort"), data.get("kind", "gym"),
                       1 if data.get("is_default") else 0, data.get("notes"))
    return jsonify({"id": lid}), 201


@app.route("/api/locations/<int:lid>", methods=["DELETE", "PATCH"])
def location_detail(lid):
    if request.method == "DELETE":
        delete_location(lid)
        return jsonify({"status": "deleted"})
    data = request.json or {}
    if "equipment" in data:
        set_equipment(lid, data["equipment"])
    return jsonify({"status": "ok"})


@app.route("/api/coach-context")
def coach_context():
    """
    Komprimierter Kontext für den KI-Coach.
    Fasst die wichtigsten Daten zusammen damit Claude
    einen personalisierten Plan erstellen kann.
    """
    summary  = get_weekly_summary()
    conn     = get_connection()

    latest_wellness = conn.execute("""
        SELECT * FROM daily_metrics
        ORDER BY date DESC LIMIT 3
    """).fetchall()

    last_activities = conn.execute("""
        SELECT sport_type, duration_sec, distance_m, avg_hr, start_date
        FROM activities
        ORDER BY start_date DESC LIMIT 5
    """).fetchall()

    conn.close()

    form  = current_form()
    ready = readiness()
    goals = get_goals("active")
    phase = get_current_phase()
    week_plan = get_plan(date.today().isoformat(),
                         (date.today() + timedelta(days=7)).isoformat())
    feedback = recent_feedback(28)
    open_insights = get_insights("open")
    from database import get_injuries
    open_injuries = [i for i in get_injuries() if i.get("status") != "resolved"]

    context = {
        "week_summary":      summary,
        "latest_wellness":   [dict(r) for r in latest_wellness],
        "recent_activities": [dict(r) for r in last_activities],
        "form":              form,
        "readiness":         {k: ready[k] for k in ("level", "advice", "flags")},
        "goals":             goals,
        "current_phase":     phase,
        "week_plan":         week_plan,
        "recent_feedback":   feedback,
        "open_insights":     open_insights,
        "open_injuries":     open_injuries,
        "settings": {k: get_setting(k) for k in
                     ("max_hr", "lthr", "resting_hr", "ftp", "weight_kg", "hr_zones")},
        "generated_at":      datetime.now().isoformat(),
    }

    # Als lesbaren Text für Claude formatieren
    lines = ["=== TRAININGS-KONTEXT (letzte 7 Tage) ===\n"]

    for act in summary.get("activities", []):
        sport = act.get("sport_type", "?")
        hours = round(act.get("total_hours", 0), 1)
        km    = round(act.get("total_km", 0), 1)
        lines.append(f"{sport}: {act['count']}x | {hours}h | {km}km")

    if latest_wellness:
        w = dict(latest_wellness[0])
        hrv = w.get('hrv_rmssd')
        lines.append(f"\nHEUTE: HRV {str(hrv)+'ms' if hrv else 'n/a'} ({w.get('hrv_status') or 'n/a'})")
        lines.append(f"  Schlaf: {w.get('sleep_hours') or 'n/a'}h | Body Battery: {w.get('body_battery') or 'n/a'} | RHF: {w.get('resting_hr') or 'n/a'}")

    if form:
        lines.append(f"\nFORM: CTL {form['ctl']} | ATL {form['atl']} | TSB {form['tsb']}")
    lines.append(f"READINESS: {ready['level'].upper()} – {ready['advice']}")
    for f in ready["flags"]:
        lines.append(f"  - {f}")
    if phase:
        lines.append(f"\nPHASE: {phase['name']} – {phase['focus']}")
    if week_plan:
        import json as _j
        lines.append("PLAN (nächste 7 Tage):")
        for p in week_plan:
            line = f"  - {p['date']}: {p['title']} [{p['status']}]"
            if p.get("steps_json"):
                try:
                    blocks = _j.loads(p["steps_json"])
                    struct = "; ".join((f"{b.get('rounds',1)}x " if b.get('rounds',1) > 1 else "")
                                       + "(" + " · ".join(b.get("items", [])) + ")" for b in blocks)
                    line += f"  STRUKTUR: {struct}"
                except Exception:
                    pass
            lines.append(line)
    if goals:
        lines.append("\nZIELE:")
        for g in goals:
            days_left = ""
            if g.get("target_date"):
                try:
                    delta = (datetime.strptime(g["target_date"], "%Y-%m-%d").date() - date.today()).days
                    days_left = f" (in {delta} Tagen)"
                except ValueError:
                    pass
            lines.append(f"  - [{g['priority']}] {g['title']} {g.get('target_value') or ''}{days_left}")

    if feedback:
        lines.append("\nSESSION-FEEDBACK (letzte 4 Wochen):")
        for fb in feedback[:8]:
            lim = fb.get("limiters") or "-"
            lines.append(f"  - {(fb.get('date') or '')[:10]} {fb.get('sport_type') or ''}: "
                         f"RPE {fb.get('rpe') or '?'}, Ziel {fb.get('goal_met') or '?'}, "
                         f"Limiter [{lim}]" + (f" – {fb['notes']}" if fb.get('notes') else ""))
    if open_injuries:
        lines.append("\nOFFENE VERLETZUNGEN/NIGGLES:")
        for inj in open_injuries[:8]:
            lines.append(f"  - {inj.get('area','?')} ({inj.get('side') or '-'}) Schwere {inj.get('severity','?')}/5 "
                         f"[{inj.get('status')}]" + (f" – {inj['notes']}" if inj.get('notes') else ""))
    if open_insights:
        lines.append("\nOFFENE ERKENNTNISSE (zu analysieren):")
        for ins in open_insights[:10]:
            lines.append(f"  - [{ins.get('context') or '?'}] {ins['title']}: {ins.get('observation') or ''} "
                         f"(Vermutung: {ins.get('suspected_cause') or '—'})")

    context["text_summary"] = "\n".join(lines)

    return jsonify(context)


# ── Hintergrund-Import: nicht-blockierend, Status via Polling ──
_import_state = {"running": False, "done": False, "result": None, "started_at": None}
_import_lock = _threading.Lock()


def _eval_import_output(out, returncode, source, stderr):
    """Wertet die import_all-Ausgabe zum Ergebnis-Dict aus (gleiche Logik wie zuvor)."""
    garmin_login_required = "GARMIN_LOGIN_REQUIRED" in out
    imported_any = ("neu," in out) or ("neu importiert" in out)
    only_skipped = ("übersprungen" in out) and not imported_any
    success = (returncode == 0) and not only_skipped and not garmin_login_required
    return {
        "success": success, "source": source,
        "garmin_login_required": garmin_login_required,
        "strava_ok": "Strava:" in out and "Strava übersprungen" not in out,
        "output": out[-2500:], "errors": (stderr or "")[-1000:],
    }


def _run_import_job(days, source):
    """Führt den Import IN-PROCESS aus (kein Subprozess) – funktioniert dadurch auch
    in der gepackten .exe. Sammelt die Ausgabe und wertet sie wie zuvor aus."""
    import io
    import contextlib
    buf = io.StringIO()
    rc, err = 0, ""
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            from database import init_db
            init_db()
            if source in ("all", "strava"):
                try:
                    from strava_import import import_strava
                    r = import_strava(days=days)
                    print(f"Strava: {r['new']} neu, {r['skipped']} vorhanden")
                except Exception as e:
                    print(f"Strava übersprungen: {e}")
            if source in ("all", "garmin"):
                try:
                    from garmin_import import import_garmin
                    r = import_garmin(days=days)
                    print(f"Garmin: {r['new']} neu, {r['skipped']} vorhanden")
                except Exception as e:
                    print(f"Garmin übersprungen: {e}")
            try:
                from performance import autocapture
                autocapture()
            except Exception as e:
                print(f"Leistungs-Autoerfassung übersprungen: {e}")
            try:
                from matcher import auto_match
                auto_match()
            except Exception as e:
                print(f"Plan-Abgleich übersprungen: {e}")
    except Exception as ex:
        err, rc = f"Importfehler: {ex}", 1
    res = _eval_import_output(buf.getvalue(), rc, source, err)
    export_coach_snapshot()   # Coach-Snapshot mit frischen Daten aktualisieren
    with _import_lock:
        _import_state.update(running=False, done=True, result=res)


@app.route("/api/trigger-import", methods=["POST"])
def trigger_import():
    """Startet einen manuellen Import im Hintergrund-Thread und kehrt SOFORT zurück.
    Der Client pollt GET /api/import-status auf das Ergebnis. Verhindert, dass der
    Lade-Overlay am blockierenden Request hängt.

    source: 'strava', 'garmin' (braucht ggf. MFA), 'all' (beides, Default).
    """
    from pathlib import Path
    data   = request.json or {}
    days   = int(data.get("days", 7))
    source = data.get("source", "all")

    with _import_lock:
        if _import_state["running"]:
            return jsonify({"started": False, "running": True})
        _import_state.update(running=True, done=False, result=None, started_at=time.time())

    _threading.Thread(target=_run_import_job, args=(days, source), daemon=True).start()
    return jsonify({"started": True, "running": True})


@app.route("/api/import-status")
def import_status():
    """Aktueller Stand des Hintergrund-Imports (für Polling im Lade-Overlay)."""
    with _import_lock:
        st = dict(_import_state)
    return jsonify({
        "running": st["running"],
        "done":    st["done"],
        "result":  st["result"],
        "elapsed": round(time.time() - st["started_at"], 1) if st.get("started_at") else 0,
    })


@app.route("/api/garmin/status")
def garmin_status():
    from garmin_web import status
    return jsonify(status())


@app.route("/api/garmin/login", methods=["POST"])
def garmin_login():
    from garmin_web import login_start
    d = request.json or {}
    return jsonify(login_start(d.get("email"), d.get("password")))


@app.route("/api/garmin/mfa", methods=["POST"])
def garmin_mfa():
    from garmin_web import login_mfa
    return jsonify(login_mfa((request.json or {}).get("code")))


@app.route("/api/sync-google", methods=["POST"])
def sync_google():
    """Synchronisiert den Trainingsplan in den Google-Kalender."""
    days = int((request.json or {}).get("days", 120))
    try:
        from calendar_sync import sync_logged
        r = sync_logged(days)
        if "error" in r:
            return jsonify({"success": False, "error": r["error"]})
        return jsonify({"success": True, **r})
    except ImportError as e:
        return jsonify({"success": False,
                        "error": f"Google-Pakete fehlen: {e}. Bitte installieren: "
                                 "pip install google-api-python-client google-auth-httplib2 google-auth-oauthlib"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})


# ── Start ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    init_db()
    seed_settings()
    export_coach_snapshot()
    print("\n" + "="*50)
    print("  ATHLETE.AI API Server")
    print("="*50)
    print("  Dashboard:  http://localhost:5000/")
    print("  Endpunkte:")
    print("  GET  http://localhost:5000/api/health")
    print("  GET  http://localhost:5000/api/activities")
    print("  GET  http://localhost:5000/api/weekly-summary")
    print("  GET  http://localhost:5000/api/wellness")
    print("  GET  http://localhost:5000/api/stats")
    print("  GET  http://localhost:5000/api/coach-context")
    print("  POST http://localhost:5000/api/trigger-import")
    print("="*50 + "\n")

    app.run(debug=True, port=5000, threaded=True)
