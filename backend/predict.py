# -*- coding: utf-8 -*-
"""
predict.py – Renn-Prognosen aus vorhandenen Bestzeiten (Riegel-Formel).

Riegel:  T2 = T1 * (D2 / D1) ^ 1.06
Sagt aus einer bekannten Wettkampfzeit die zu erwartenden Zeiten über andere
Distanzen vorher. Plus Abgleich mit Zielen (z.B. Marathon sub 4:00) und eine
einfache Hyrox-Bestcase-Projektion aus den Stations-Bestwerten.
"""

from database import list_perf, get_hyrox_sims, get_hyrox_splits, get_goals

DIST = {"race_5k": 5000, "race_10k": 10000, "race_hm": 21097, "race_marathon": 42195}
LABEL = {"race_5k": "5 km", "race_10k": "10 km", "race_hm": "Halbmarathon", "race_marathon": "Marathon"}
RIEGEL = 1.06


def fmt(sec):
    if sec is None: return "–"
    sec = int(round(sec)); h = sec//3600; m = (sec % 3600)//60; s = sec % 60
    return (f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}")


def _best_efforts() -> dict:
    """Beste reale Zeit je Distanz."""
    best = {}
    for m, d in DIST.items():
        rows = [r for r in list_perf(m) if r.get("value_num")]
        if rows:
            best[m] = min(r["value_num"] for r in rows)
    return best


def predict_races() -> dict:
    best = _best_efforts()
    if not best:
        return {"have_data": False, "predictions": {}, "basis": None}
    # Basis: bevorzugt die längste vorhandene Bestzeit (stabiler für längere Prognosen)
    basis_metric = max(best, key=lambda m: DIST[m])
    t1, d1 = best[basis_metric], DIST[basis_metric]

    preds = {}
    for m, d2 in DIST.items():
        if m in best:
            preds[m] = {"sec": best[m], "actual": True, "label": LABEL[m]}
        else:
            preds[m] = {"sec": round(t1 * (d2 / d1) ** RIEGEL), "actual": False, "label": LABEL[m]}
    return {"have_data": True, "basis": {"metric": basis_metric, "label": LABEL[basis_metric],
            "time": fmt(t1)}, "predictions": preds}


def goal_check() -> list:
    """Vergleicht Ziel-Zeiten (aus goals.target_value) mit der Prognose."""
    pr = predict_races()
    if not pr["have_data"]:
        return []
    out = []
    sport_to_metric = {"marathon": "race_marathon", "halbmarathon": "race_hm",
                       "hm": "race_hm", "10k": "race_10k", "5k": "race_5k"}
    for g in get_goals("active"):
        tv = (g.get("target_value") or "").lower()
        title = (g.get("title") or "").lower()
        metric = None
        for kw, m in sport_to_metric.items():
            if kw in tv or kw in title:
                metric = m; break
        if not metric or metric not in pr["predictions"]:
            continue
        target_sec = _parse_target(tv)
        pred = pr["predictions"][metric]["sec"]
        out.append({"goal": g["title"], "metric": LABEL[metric],
                    "predicted": fmt(pred), "target": fmt(target_sec) if target_sec else (g.get("target_value")),
                    "on_track": (target_sec is not None and pred <= target_sec),
                    "gap_sec": (pred - target_sec) if target_sec else None})
    return out


def _parse_target(text: str):
    """Findet eine Zeit wie '3:45' / 'sub 4:00' / '1:50:00' im Zieltext."""
    import re
    m = re.search(r"(\d{1,2}):(\d{2})(?::(\d{2}))?", text)
    if not m:
        # 'sub 4' / 'unter 4' Stunden?
        m2 = re.search(r"(?:sub|unter)\s*(\d)\b", text)
        if m2 and "marathon" in text:
            return int(m2.group(1)) * 3600
        return None
    a, b, c = m.group(1), m.group(2), m.group(3)
    if c is not None:
        return int(a)*3600 + int(b)*60 + int(c)
    # zwei Felder: bei Marathon h:mm, sonst mm:ss heuristisch
    if int(a) <= 6 and ("marathon" in text or "sub" in text or "unter" in text):
        return int(a)*3600 + int(b)*60
    return int(a)*60 + int(b)


def hyrox_projection() -> dict:
    """Bestcase-Hyrox aus den besten je Segment über alle erfassten Sims."""
    sims = get_hyrox_sims()
    if not sims:
        return {"have_data": False}
    best_seg = {}
    for s in sims:
        for sp in get_hyrox_splits(s["id"]):
            key = sp["name"]
            if sp["split_sec"] and (key not in best_seg or sp["split_sec"] < best_seg[key]):
                best_seg[key] = sp["split_sec"]
    if not best_seg:
        return {"have_data": False}
    total_best = sum(best_seg.values())
    latest_total = sims[0].get("total_sec")
    return {"have_data": True, "best_case_sec": total_best, "best_case": fmt(total_best),
            "latest_sec": latest_total, "latest": fmt(latest_total),
            "potential_sec": (latest_total - total_best) if latest_total else None}


def full() -> dict:
    return {"races": predict_races(), "goals": goal_check(), "hyrox": hyrox_projection()}


if __name__ == "__main__":
    import json
    print(json.dumps(full(), indent=2, ensure_ascii=False))
