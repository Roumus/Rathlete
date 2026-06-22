# -*- coding: utf-8 -*-
"""
fitexport.py – Strukturierte Trainingseinheiten als Garmin-Workout (.fit) exportieren.

Wandelt die in `planned_workouts.steps_json` gespeicherten Blöcke
({"rounds":N, "rest":"2min", "items":["800m @ 5:15/km", "15 Wall Balls", ...]})
in eine FIT-Workout-Datei um, die auf eine Garmin-Uhr geladen und als
geführtes Workout abgelaufen werden kann.

Geparst werden:
  - Distanz:  "800m", "5km", "1,5km", "400 m"          -> DISTANCE-Schritt
  - Zeit:     "3min", "30s", "90sec", "2:00", "1min30" -> TIME-Schritt
  - Pace:     "@ 5:15/km", "@ 5:15-5:30/km", "@ MP"     -> SPEED-Ziel (Tempo-Fenster)
  - Herzfreq: "@ Z2", "Zone 2", "@ 150bpm", "140-150bpm"-> HR-Ziel (Zone oder bpm)
  - Reps/Kraft: "15 Wall Balls", "20 Lunges"            -> OPEN-Schritt (Lap-Taste)

Pace-Marker (optional, athletenspezifisch) können über `pace_markers` übergeben
werden, z.B. {"MP": 330, "HMP": 315} (Sekunden pro km).

Benötigt: pip install fit-tool
"""

import re

from fit_tool.fit_file_builder import FitFileBuilder
from fit_tool.profile.messages.file_id_message import FileIdMessage
from fit_tool.profile.messages.workout_message import WorkoutMessage
from fit_tool.profile.messages.workout_step_message import WorkoutStepMessage
from fit_tool.profile.profile_type import (
    FileType, Sport, Intensity, Manufacturer,
    WorkoutStepDuration as DUR, WorkoutStepTarget as TGT,
)

SPORT_MAP = {
    "Run": Sport.RUNNING, "Ride": Sport.CYCLING, "Bike": Sport.CYCLING,
    "Swim": Sport.SWIMMING, "Hyrox": Sport.TRAINING, "Strength": Sport.TRAINING,
    "Mobility": Sport.TRAINING,
}

_REST_WORDS = ("pause", "trab", "easy", "locker", "ruhe", "geh", "walk",
               "recovery", "rest", "erholung", "p:")


# ── Parser ────────────────────────────────────────────────────────────────────

def parse_duration(text: str):
    """-> (DUR-Typ, roh-Wert) oder None. roh: Zeit=Sek*1000, Distanz=Meter*100."""
    t = text.lower().replace(",", ".")

    # Distanz: 5km / 1.5km / 800m / 400 m
    m = re.search(r"(\d+(?:\.\d+)?)\s*(km|m)\b", t)
    if m:
        val = float(m.group(1))
        meters = val * 1000 if m.group(2) == "km" else val
        if meters >= 50:  # unter 50 m ist eher eine Wiederholungszahl/Schritt
            return (DUR.DISTANCE, int(round(meters * 100)))

    # Zeit: 1min30 / 1min30s / 3min / 90sec / 30s  (VOR m:ss, damit '3min @ 4:15/km'
    # nicht die Pace 4:15 als Dauer nimmt)
    m = re.search(r"(\d+)\s*min(?:\s*(\d+)\s*s?)?", t)
    if m:
        sec = int(m.group(1)) * 60 + (int(m.group(2)) if m.group(2) else 0)
        return (DUR.TIME, sec * 1000)
    m = re.search(r"(\d+)\s*s(?:ec)?\b", t)
    if m:
        return (DUR.TIME, int(m.group(1)) * 1000)

    # Zeit als m:ss – nur wenn VOR einem '@' (sonst wäre es die Pace, z.B. '@ 4:15/km')
    at = t.find("@")
    for mm in re.finditer(r"\b(\d+):(\d{2})\b", t):
        if at < 0 or mm.start() < at:
            return (DUR.TIME, (int(mm.group(1)) * 60 + int(mm.group(2))) * 1000)

    return None


def _pace_to_speed_raw(sec_per_km: float) -> int:
    """Sekunden/km -> Geschwindigkeit als mm/s (m/s * 1000)."""
    if sec_per_km <= 0:
        return 0
    return int(round((1000.0 / sec_per_km) * 1000))


def _parse_pace_sec(token: str):
    """'5:15' -> 315 Sekunden."""
    m = re.match(r"(\d+):(\d{2})$", token.strip())
    if m:
        return int(m.group(1)) * 60 + int(m.group(2))
    return None


def parse_pace_target(text: str, pace_markers: dict = None):
    """-> (speed_low_raw, speed_high_raw) für ein SPEED-Ziel, oder None.
    low = langsamere Grenze (kleinere Geschwindigkeit)."""
    t = text.lower()

    # benannte Marker: @ MP, @ HMP …
    if pace_markers:
        for key, sec in pace_markers.items():
            if re.search(r"@\s*" + re.escape(key.lower()) + r"\b", t):
                window = 5  # ±5 s/km
                return (_pace_to_speed_raw(sec + window), _pace_to_speed_raw(sec - window))

    # @ 5:15/km oder @ 5:15-5:30/km  (das /km ist optional)
    m = re.search(r"@\s*(\d+:\d{2})\s*(?:-\s*(\d+:\d{2}))?\s*(?:/?\s*km)?", t)
    if m:
        p1 = _parse_pace_sec(m.group(1))
        if p1 is None:
            return None
        if m.group(2):
            p2 = _parse_pace_sec(m.group(2))
            slow, fast = max(p1, p2), min(p1, p2)
        else:
            slow, fast = p1 + 4, p1 - 4  # ±4 s/km Fenster
        return (_pace_to_speed_raw(slow), _pace_to_speed_raw(fast))

    return None


def parse_hr_target(text: str):
    """-> ('zone', n) | ('bpm', lo, hi) | None."""
    t = text.lower()
    m = re.search(r"(?:@\s*)?z(?:one)?\s*([1-5])\b", t)
    if m:
        return ("zone", int(m.group(1)))
    m = re.search(r"(\d{2,3})\s*-\s*(\d{2,3})\s*bpm", t)
    if m:
        return ("bpm", int(m.group(1)), int(m.group(2)))
    m = re.search(r"@\s*(\d{2,3})\s*bpm", t)
    if m:
        v = int(m.group(1))
        return ("bpm", v - 3, v + 3)
    return None


def _is_rest(text: str) -> bool:
    return any(w in text.lower() for w in _REST_WORDS)


def make_step(text: str, pace_markers: dict = None) -> dict:
    """Ein freier Intervall-Text -> Schritt-Beschreibung (noch ohne message_index)."""
    dur = parse_duration(text) or (DUR.OPEN, 0)
    step = {"name": text.strip()[:48], "duration": dur,
            "intensity": Intensity.REST if _is_rest(text) else Intensity.ACTIVE,
            "target": (TGT.OPEN, 0, None, None)}

    pace = parse_pace_target(text, pace_markers)
    if pace:
        step["target"] = (TGT.SPEED, 0, pace[0], pace[1])
        return step
    hr = parse_hr_target(text)
    if hr:
        if hr[0] == "zone":
            step["target"] = (TGT.HEART_RATE, hr[1], None, None)
        else:  # absolute bpm: FIT-Konvention bpm+100
            step["target"] = (TGT.HEART_RATE, 0, hr[1] + 100, hr[2] + 100)
    return step


def blocks_to_steps(blocks: list, pace_markers: dict = None) -> list:
    """steps_json-Blöcke -> flache Schrittliste inkl. Repeat-Schritten (mit message_index)."""
    out = []

    def emit(step):
        step["message_index"] = len(out)
        out.append(step)

    for b in (blocks or []):
        rounds = int(b.get("rounds", 1) or 1)
        items = b.get("items", []) or []
        rest = b.get("rest")
        group_start = len(out)
        group_count = 0
        for it in items:
            emit(make_step(it, pace_markers)); group_count += 1
        if rest:
            rdur = parse_duration(rest)
            if rdur:
                emit({"name": ("Pause " + rest)[:48], "duration": rdur,
                      "intensity": Intensity.REST, "target": (TGT.OPEN, 0, None, None)})
                group_count += 1
        if rounds > 1 and group_count > 0:
            # Repeat-Schritt: kehre zu group_start zurück, insgesamt `rounds` Durchgänge
            out.append({"message_index": len(out), "repeat": True,
                        "from_index": group_start, "count": rounds})
    return out


# ── FIT-Datei bauen ────────────────────────────────────────────────────────────

def build_fit(name: str, sport_type: str, blocks: list, pace_markers: dict = None) -> bytes:
    steps = blocks_to_steps(blocks, pace_markers)
    if not steps:
        raise ValueError("Keine strukturierten Schritte vorhanden.")

    builder = FitFileBuilder(auto_define=True)

    fid = FileIdMessage()
    fid.type = FileType.WORKOUT
    fid.manufacturer = Manufacturer.DEVELOPMENT.value
    fid.product = 0
    fid.serial_number = 0x10000000
    import datetime
    fid.time_created = round(datetime.datetime.now().timestamp() * 1000)
    builder.add(fid)

    wkt = WorkoutMessage()
    wkt.workout_name = (name or "Athlete.AI")[:60]
    wkt.sport = SPORT_MAP.get(sport_type, Sport.TRAINING)
    wkt.num_valid_steps = len(steps)
    builder.add(wkt)

    for s in steps:
        msg = WorkoutStepMessage()
        msg.message_index = s["message_index"]
        if s.get("repeat"):
            msg.duration_type = DUR.REPEAT_UNTIL_STEPS_CMPLT
            msg.duration_value = s["from_index"]
            msg.target_type = TGT.OPEN
            msg.target_value = s["count"]
        else:
            msg.workout_step_name = s["name"]
            msg.intensity = s["intensity"]
            dtype, dval = s["duration"]
            msg.duration_type = dtype
            msg.duration_value = dval
            ttype, tval, lo, hi = s["target"]
            msg.target_type = ttype
            msg.target_value = tval
            if lo is not None:
                msg.custom_target_value_low = lo
            if hi is not None:
                msg.custom_target_value_high = hi
        builder.add(msg)

    return builder.build().to_bytes()


# ── Garmin-Connect-Workout-JSON (für direkten Upload via API) ───────────────────
# Garmin Connect nutzt für strukturierte Workouts ein eigenes JSON-Schema (nicht .fit).
# Einheiten hier: Zeit in SEKUNDEN, Distanz in METERN, Pace-Ziel in m/s.

_GC_SPORT = {
    "Run": ("running", 1), "Ride": ("cycling", 2), "Bike": ("cycling", 2),
    "Swim": ("lap_swimming", 4), "Hyrox": ("cardio_training", 8),
    "Strength": ("strength_training", 5), "Mobility": ("cardio_training", 8),
}


def _gc_target(text, pace_markers=None):
    """-> (targetType-dict, valueOne, valueTwo, zoneNumber)."""
    pace = parse_pace_target(text, pace_markers)
    if pace:
        return ({"workoutTargetTypeId": 6, "workoutTargetTypeKey": "pace.zone"},
                round(pace[0] / 1000.0, 3), round(pace[1] / 1000.0, 3), None)  # m/s slow, fast
    hr = parse_hr_target(text)
    if hr:
        if hr[0] == "zone":
            return ({"workoutTargetTypeId": 4, "workoutTargetTypeKey": "heart.rate.zone"},
                    None, None, hr[1])
        return ({"workoutTargetTypeId": 4, "workoutTargetTypeKey": "heart.rate.zone"},
                hr[1], hr[2], None)  # bpm low/high
    return ({"workoutTargetTypeId": 1, "workoutTargetTypeKey": "no.target"}, None, None, None)


def _gc_exec_step(order, text, pace_markers=None, force_rest=False):
    dur = parse_duration(text)
    if dur is None:
        cond = {"conditionTypeId": 1, "conditionTypeKey": "lap.button"}
        cval = None
    elif dur[0] == DUR.TIME:
        cond = {"conditionTypeId": 2, "conditionTypeKey": "time"}
        cval = round(dur[1] / 1000.0, 1)        # Sekunden
    else:
        cond = {"conditionTypeId": 3, "conditionTypeKey": "distance"}
        cval = round(dur[1] / 100.0, 1)         # Meter
    rest = force_rest or _is_rest(text)
    tt, v1, v2, zone = _gc_target(text, pace_markers)
    step = {
        "type": "ExecutableStepDTO", "stepOrder": order,
        "stepType": ({"stepTypeId": 5, "stepTypeKey": "rest"} if rest
                     else {"stepTypeId": 3, "stepTypeKey": "interval"}),
        "endCondition": cond, "endConditionValue": cval,
        "targetType": tt, "targetValueOne": v1, "targetValueTwo": v2,
        "description": text.strip()[:512],
    }
    if zone is not None:
        step["zoneNumber"] = zone
    return step


def build_garmin_workout_json(name: str, sport_type: str, blocks: list,
                              pace_markers: dict = None) -> dict:
    """Blöcke -> Garmin-Connect-Workout-JSON (für client.upload_workout)."""
    skey, sid = _GC_SPORT.get(sport_type, ("running", 1))
    sport = {"sportTypeId": sid, "sportTypeKey": skey}

    order = [0]

    def nxt():
        order[0] += 1
        return order[0]

    steps = []
    for b in (blocks or []):
        rounds = int(b.get("rounds", 1) or 1)
        items = b.get("items", []) or []
        rest = b.get("rest")
        has_rest = bool(rest and parse_duration(rest))
        if not items and not has_rest:
            continue
        if rounds > 1:
            # Repeat-Gruppe wird VOR ihren Kind-Schritten nummeriert (Dokumentreihenfolge)
            grp_order = nxt()
            children = [_gc_exec_step(nxt(), it, pace_markers) for it in items]
            if has_rest:
                children.append(_gc_exec_step(nxt(), "Pause " + rest, pace_markers, force_rest=True))
            steps.append({
                "type": "RepeatGroupDTO", "stepOrder": grp_order,
                "stepType": {"stepTypeId": 6, "stepTypeKey": "repeat"},
                "numberOfIterations": rounds, "smartRepeat": False,
                "endCondition": {"conditionTypeId": 7, "conditionTypeKey": "iterations"},
                "workoutSteps": children,
            })
        else:
            for it in items:
                steps.append(_gc_exec_step(nxt(), it, pace_markers))
            if has_rest:
                steps.append(_gc_exec_step(nxt(), "Pause " + rest, pace_markers, force_rest=True))

    if not steps:
        raise ValueError("Keine strukturierten Schritte vorhanden.")

    return {
        "workoutName": (name or "Athlete.AI")[:80],
        "sportType": sport,
        "workoutSegments": [{
            "segmentOrder": 1, "sportType": sport, "workoutSteps": steps,
        }],
    }


if __name__ == "__main__":
    demo = [
        {"rounds": 1, "items": ["15min @ Z2"], "rest": ""},
        {"rounds": 5, "items": ["800m @ 4:15-4:30/km"], "rest": "2min"},
        {"rounds": 3, "items": ["15 Wall Balls", "20 Lunges", "10 Burpees"], "rest": "1min"},
        {"rounds": 1, "items": ["10min @ Z1"], "rest": ""},
    ]
    data = build_fit("Demo Hyrox-Intervalle", "Run", demo, {"MP": 330})
    with open("demo.fit", "wb") as f:
        f.write(data)
    print(f"OK – {len(data)} Bytes geschrieben (demo.fit)")
