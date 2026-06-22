# -*- coding: utf-8 -*-
"""
interference.py – Belastung getrennt nach Disziplin (Interferenz-Sicht).

Zeigt, ob sich Lauf- und Kraft-/Hyrox-Last gegenseitig verdrängen:
- wöchentliche Last je Disziplin (Run / Strength / Hyrox / Bike / Sonstiges)
- getrennte "Fitness"-Kurven (42-Tage-CTL) pro Disziplin
- Verteilung der letzten 4 Wochen (Lauf-Anteil vs. Kraft+Hyrox)

So erkennst du, ob der Marathonaufbau den Kraftreiz erstickt – oder umgekehrt.
"""

from datetime import date, datetime, timedelta
from database import get_connection
from metrics import activity_load

GROUPS = {"Run": "run", "Track Running": "run",
          "Strength": "strength",
          "Hyrox": "hyrox", "Crossfit": "hyrox",
          "Ride": "bike", "Virtual Ride": "bike"}


def _group(sport):
    return GROUPS.get(sport, "other")


def daily_by_discipline() -> dict:
    """{date: {group: load}}."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT sport_type, start_date, duration_sec, avg_hr, avg_power_w, tss FROM activities"
    ).fetchall()
    conn.close()
    out = {}
    for r in rows:
        d = (r["start_date"] or "")[:10]
        if not d:
            continue
        g = _group(r["sport_type"])
        out.setdefault(d, {}).setdefault(g, 0.0)
        out[d][g] += activity_load(dict(r))
    return out


def weekly_breakdown(weeks: int = 16) -> list:
    daily = daily_by_discipline()
    today = date.today()
    start = today - timedelta(days=weeks * 7)
    buckets = {}
    for d, gl in daily.items():
        try:
            dt = datetime.strptime(d, "%Y-%m-%d").date()
        except ValueError:
            continue
        if dt < start:
            continue
        wk = (dt - timedelta(days=dt.weekday())).isoformat()
        b = buckets.setdefault(wk, {"run": 0, "strength": 0, "hyrox": 0, "bike": 0, "other": 0})
        for g, v in gl.items():
            b[g] = round(b.get(g, 0) + v)
    return [{"week": k, **v} for k, v in sorted(buckets.items())]


def discipline_ctl() -> dict:
    """Getrennte 42-Tage-CTL je Disziplin (Zeitreihe)."""
    daily = daily_by_discipline()
    if not daily:
        return {"series": [], "current": {}}
    start = datetime.strptime(min(daily), "%Y-%m-%d").date()
    today = date.today()
    groups = ["run", "strength", "hyrox", "bike"]
    ctl = {g: 0.0 for g in groups}
    series = []
    d = start
    while d <= today:
        gl = daily.get(d.isoformat(), {})
        for g in groups:
            ctl[g] += (gl.get(g, 0.0) - ctl[g]) / 42.0
        series.append({"date": d.isoformat(), **{g: round(ctl[g], 1) for g in groups}})
        d += timedelta(days=1)
    return {"series": series, "current": series[-1] if series else {}}


def summary() -> dict:
    wk = weekly_breakdown()
    ctl = discipline_ctl()
    # Verteilung letzte 4 Wochen
    last4 = wk[-4:]
    tot = {"run": 0, "strength": 0, "hyrox": 0, "bike": 0, "other": 0}
    for w in last4:
        for g in tot:
            tot[g] += w.get(g, 0)
    grand = sum(tot.values()) or 1
    dist = {g: round(100 * tot[g] / grand) for g in tot}
    return {"weekly": wk, "ctl": ctl, "distribution_4w": dist,
            "run_share": dist["run"], "strength_hyrox_share": dist["strength"] + dist["hyrox"]}


if __name__ == "__main__":
    import json
    s = summary()
    print("Verteilung 4 Wo:", s["distribution_4w"])
    print("Aktuelle CTL je Disziplin:", s["ctl"]["current"])
    print("Wochen:", len(s["weekly"]))
