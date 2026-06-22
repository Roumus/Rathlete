# -*- coding: utf-8 -*-
"""
hyrox.py – Hyrox-Wettkampf/-Simulation auf Stationenebene.

Standard-Reihenfolge (8 Läufe à 1 km, dazwischen 8 Stationen):
  Run1, SkiErg, Run2, Sled Push, Run3, Sled Pull, Run4, Burpee Broad Jumps,
  Run5, Rowing, Run6, Farmers Carry, Run7, Sandbag Lunges, Run8, Wall Balls
Analyse vergleicht jeden Split mit Benchmark-Zielzeiten je Division und
zeigt die größten Zeitverluste (Schwachstellen).
"""

from database import add_hyrox_sim, add_hyrox_split, get_hyrox_sims, get_hyrox_splits

STATIONS = ["SkiErg", "Sled Push", "Sled Pull", "Burpee Broad Jumps",
            "Rowing", "Farmers Carry", "Sandbag Lunges", "Wall Balls"]

# Reihenfolge run/station als (kind, name)
def sequence():
    seq = []
    for i, st in enumerate(STATIONS, start=1):
        seq.append(("run", f"Run {i}"))
        seq.append(("station", st))
    return seq  # 16 Segmente

# Grobe Benchmark-Zielzeiten (Sekunden) – konservative Richtwerte, anpassbar.
# Lauf = pro 1km-Segment.
TARGETS = {
    "Pro": {"run": 270, "SkiErg": 240, "Sled Push": 150, "Sled Pull": 165,
            "Burpee Broad Jumps": 230, "Rowing": 240, "Farmers Carry": 110,
            "Sandbag Lunges": 240, "Wall Balls": 300},
    "Open": {"run": 300, "SkiErg": 270, "Sled Push": 165, "Sled Pull": 180,
             "Burpee Broad Jumps": 260, "Rowing": 270, "Farmers Carry": 120,
             "Sandbag Lunges": 270, "Wall Balls": 330},
}


def target_for(division: str, kind: str, name: str):
    t = TARGETS.get(division or "Open", TARGETS["Open"])
    return t["run"] if kind == "run" else t.get(name)


def create_sim(date: str, division: str, splits: list, note: str = None) -> int:
    """splits = [{kind,name,split_sec}] in Reihenfolge. Ziele werden ergänzt."""
    total = sum(int(s.get("split_sec") or 0) for s in splits)
    sim_id = add_hyrox_sim({"date": date, "division": division, "total_sec": total, "note": note})
    for i, s in enumerate(splits, start=1):
        add_hyrox_split({"sim_id": sim_id, "seq": i, "kind": s["kind"], "name": s["name"],
                         "split_sec": int(s.get("split_sec") or 0),
                         "target_sec": target_for(division, s["kind"], s["name"])})
    return sim_id


def analyze(sim_id: int) -> dict:
    splits = get_hyrox_splits(sim_id)
    sims = {s["id"]: s for s in get_hyrox_sims()}
    sim = sims.get(sim_id, {})
    rows, run_total, station_total, run_target, station_target = [], 0, 0, 0, 0
    for s in splits:
        delta = (s["split_sec"] or 0) - (s["target_sec"] or 0) if s["target_sec"] else None
        rows.append({**s, "delta_sec": delta})
        if s["kind"] == "run":
            run_total += s["split_sec"] or 0; run_target += s["target_sec"] or 0
        else:
            station_total += s["split_sec"] or 0; station_target += s["target_sec"] or 0
    # größte Zeitverluste (nur Stationen + Läufe mit positivem Delta)
    weak = sorted([r for r in rows if r["delta_sec"] is not None and r["delta_sec"] > 0],
                  key=lambda r: r["delta_sec"], reverse=True)[:4]
    return {
        "sim": sim, "rows": rows,
        "run_total": run_total, "station_total": station_total,
        "run_vs_target": run_total - run_target if run_target else None,
        "station_vs_target": station_total - station_target if station_target else None,
        "weakest": weak,
    }


if __name__ == "__main__":
    print("Reihenfolge:", [n for _, n in sequence()])
