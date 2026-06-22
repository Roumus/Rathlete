# -*- coding: utf-8 -*-
"""
telegram_bot.py – Befehlsbasierter Coach-Bot OHNE KI (kostenlos).

Liefert die regelbasierten Auswertungen aus der App per Telegram-Befehl.
Keine Anthropic-API nötig – nur ein (kostenloser) Telegram-Bot-Token.

EINRICHTUNG:
1. In Telegram @BotFather → /newbot → Token kopieren.
2. .env:  TELEGRAM_BOT_TOKEN=123456:ABC...
   Optional privat:  TELEGRAM_ALLOWED_CHAT=<deine chat_id>
3. Starten:  python telegram_bot.py   (läuft, solange das Fenster offen ist)

Befehle: /heute /form /readiness /plan /woche /pr /diagnose /ziele /hilfe
"""

import os
import json
import time
import urllib.request
import urllib.parse
from datetime import date, timedelta
from pathlib import Path

try:
    from dotenv import load_dotenv
    import appdata
    load_dotenv(appdata.ENV_PATH)
except Exception:
    pass

TOKEN   = os.getenv("TELEGRAM_BOT_TOKEN")
ALLOWED = os.getenv("TELEGRAM_ALLOWED_CHAT")
API     = f"https://api.telegram.org/bot{TOKEN}"

HELP = ("🏃 Coach-Bot (befehlsbasiert)\n"
        "/heute – Tagesvorschlag\n"
        "/form – CTL/ATL/TSB + Readiness\n"
        "/readiness – Bereitschaft heute\n"
        "/plan – nächste 7 Tage\n"
        "/woche – Wochenreport\n"
        "/pr – Bestzeiten & VO2max\n"
        "/diagnose – letzte Einheit auswerten\n"
        "/kraft – Kraft-Bestwerte (e1RM)\n"
        "/hyrox – letzte Hyrox-Analyse\n"
        "/test – letzter Leistungstest\n"
        "/ziele – Ziele & Countdown")


def _call(method, params):
    data = urllib.parse.urlencode(params).encode("utf-8")
    with urllib.request.urlopen(urllib.request.Request(f"{API}/{method}", data=data), timeout=70) as r:
        return json.loads(r.read().decode("utf-8"))


def send(chat_id, text):
    for i in range(0, len(text), 3900):
        _call("sendMessage", {"chat_id": chat_id, "text": text[i:i+3900]})


# ── Befehls-Handler (regelbasiert, kein LLM) ──

def cmd_heute():
    from planner import suggest_workout
    s = suggest_workout(date.today().isoformat())
    if s.get("blocked"):
        return "🚫 Heute ist als blockiert markiert."
    w = s["suggestion"]
    out = [f"💡 Heute: {w['title']} · {w.get('duration_min','?')}min · {w.get('intensity','')}",
           w.get("description", "")]
    out += ["", f"Phase: {s.get('phase','–')} · Readiness: {s.get('readiness','?')}"]
    out += [f"• {r}" for r in s.get("reasons", [])]
    return "\n".join(out)


def cmd_form():
    from metrics import current_form, readiness
    f = current_form(); r = readiness()
    return (f"📊 Form\nCTL {f.get('ctl')} | ATL {f.get('atl')} | TSB {f.get('tsb')}\n"
            f"Readiness: {r.get('level','?').upper()} – {r.get('advice','')}")


def cmd_readiness():
    from metrics import readiness
    r = readiness()
    lines = [f"🟢 Readiness: {r.get('level','?').upper()}", r.get("advice", "")]
    lines += [f"• {fl}" for fl in r.get("flags", [])]
    return "\n".join(lines)


def cmd_plan():
    from database import get_plan
    pl = get_plan(date.today().isoformat(), (date.today()+timedelta(days=7)).isoformat())
    if not pl:
        return "Keine geplanten Einheiten in den nächsten 7 Tagen."
    out = ["🗓 Nächste 7 Tage:"]
    for p in pl:
        mark = "✅" if p.get("status") == "done" else ("🚫" if p.get("event_type") == "blocked" else "")
        out.append(f"{p['date'][5:]}: {p['title']} {mark}")
    return "\n".join(out)


def cmd_woche():
    from analysis import weekly_report
    r = weekly_report(0); t = r["totals"]; p = r["prev_totals"]
    def d(a, b): return f"{'+' if a>=b else ''}{round((a/b-1)*100) if b else 0}%"
    out = [f"📈 Woche {r['week']}",
           f"Einheiten {t['sessions']} | {t['hours']}h | {t['km']}km | Last {round(t['load'])}",
           f"vs. Vorwoche: Dauer {d(t['hours'],p['hours'])} · km {d(t['km'],p['km'])} · Last {d(t['load'],p['load'])}"]
    for s, v in (r.get("by_sport") or {}).items():
        out.append(f"  {s}: {v['n']}× · {v['hours']}h · {v['km']}km")
    return "\n".join(out)


def cmd_pr():
    from performance import summary, fmt_time
    s = summary()
    if not s:
        return "Noch keine Leistungswerte erfasst."
    out = ["🏅 Bestwerte & Verlauf:"]
    for m, v in s.items():
        cur = v["current"]; best = v["best"]
        if v["is_time"]:
            cv = fmt_time(cur["value_num"]); bv = fmt_time(best["value_num"])
            extra = f" [{cur.get('value_text')}]" if cur.get("value_text") and cur["value_text"] != "?" else ""
            out.append(f"{v['label']}: best {bv} · zuletzt {cv}{extra} ({(cur.get('date') or '')[:10]})")
        else:
            out.append(f"{v['label']}: {cur['value_num']} ({(cur.get('date') or '')[:10]})")
    return "\n".join(out)


def cmd_diagnose():
    from database import get_connection
    conn = get_connection()
    a = conn.execute("SELECT id, name FROM activities ORDER BY start_date DESC LIMIT 1").fetchone()
    conn.close()
    if not a:
        return "Keine Aktivität gefunden."
    from diagnose import diagnose
    d = diagnose(a["id"]); o = d.get("objective", {})
    out = [f"⌕ {a['name']}"]
    kv = [f"Decoupling {o['decoupling_pct']}%" if o.get("decoupling_pct") is not None else "",
          f"Pace-Zerfall {o['pace_decay_pct']}%" if o.get("pace_decay_pct") is not None else "",
          f"HF-Erholung {o['hrr60_best']}bpm/60s" if o.get("hrr60_best") is not None else ""]
    kv = [x for x in kv if x]
    if kv: out.append(" · ".join(kv))
    for h in d.get("hypotheses", [])[:3]:
        out.append(f"• [{h['confidence']}] {h['label']}")
    for q in d.get("questions", [])[:2]:
        out.append(f"❓ {q}")
    if len(out) == 1:
        out.append("Keine Stream-Daten – bitte im Dashboard mit ★ bewerten.")
    return "\n".join(out)


def cmd_ziele():
    from database import get_goals_with_progress
    gs = get_goals_with_progress()
    if not gs:
        return "Keine aktiven Ziele."
    out = ["🎯 Ziele:"]
    for g in gs:
        dl = g.get("days_left")
        out.append(f"[{g['priority']}] {g['title']} – {g.get('target_value') or ''} "
                   f"({'in '+str(dl)+'T' if dl is not None and dl>=0 else 'vorbei'})")
    return "\n".join(out)


def cmd_kraft():
    import strength as st
    st.seed_default_exercises()
    s = st.summary()
    if not s:
        return "Noch keine Kraftsätze erfasst. Im Dashboard unter 'Kraft' eintragen."
    out = ["💪 Kraft – beste e1RM:"]
    for r in s[:8]:
        tr = f" (Trend {'+' if (r['trend_e1rm'] or 0)>=0 else ''}{r['trend_e1rm']})" if r.get("trend_e1rm") is not None else ""
        out.append(f"{r['exercise']}: {r['best_e1rm']}kg{tr} · zuletzt {r['last_top']}")
    return "\n".join(out)


def cmd_hyrox():
    import hyrox as hx
    from database import get_hyrox_sims
    sims = get_hyrox_sims()
    if not sims:
        return "Keine Hyrox-Simulation erfasst. Im Dashboard unter 'Leistung' anlegen."
    a = hx.analyze(sims[0]["id"]); sim = a["sim"]
    def f(s):
        s=int(s or 0); m=s//60; x=s%60; return f"{m}:{x:02d}"
    out = [f"🏋️ Hyrox {sim.get('division','')} {(sim.get('date') or '')[:10]} – Gesamt {f(sim.get('total_sec'))}",
           f"Läufe {f(a['run_total'])} (vs Ziel {'+' if (a['run_vs_target'] or 0)>=0 else ''}{a['run_vs_target']}s) · "
           f"Stationen {f(a['station_total'])} ({'+' if (a['station_vs_target'] or 0)>=0 else ''}{a['station_vs_target']}s)"]
    if a["weakest"]:
        out.append("Größte Verluste:")
        for w in a["weakest"]:
            out.append(f"  • {w['name']}: +{w['delta_sec']}s")
    return "\n".join(out)


def cmd_test():
    from database import get_tests
    import json
    ts = get_tests()
    if not ts:
        return "Keine Tests erfasst. Im Dashboard unter 'Leistung' → Tests."
    t = ts[0]
    d = {}
    try: d = json.loads(t.get("derived") or "{}")
    except Exception: pass
    out = [f"🧪 Letzter Test: {t['test_type']} ({(t.get('date') or '')[:10]}) = {t.get('result_text')}"]
    for k, v in d.items():
        if k != "applied_to": out.append(f"  {k}: {v}")
    if d.get("applied_to"): out.append("Angewandt auf: " + ", ".join(d["applied_to"]))
    return "\n".join(out)


HANDLERS = {
    "/heute": cmd_heute, "/form": cmd_form, "/readiness": cmd_readiness,
    "/plan": cmd_plan, "/woche": cmd_woche, "/pr": cmd_pr, "/bestzeiten": cmd_pr,
    "/diagnose": cmd_diagnose, "/ziele": cmd_ziele,
    "/kraft": cmd_kraft, "/hyrox": cmd_hyrox, "/test": cmd_test, "/tests": cmd_test,
}


def handle(chat_id, text):
    cmd = text.strip().split()[0].lower().split("@")[0]
    if cmd in ("/start", "/hilfe", "/help"):
        send(chat_id, HELP + f"\n\n(chat_id: {chat_id})"); return
    fn = HANDLERS.get(cmd)
    if not fn:
        send(chat_id, "Unbekannter Befehl. /hilfe zeigt alle."); return
    try:
        send(chat_id, fn() or "(keine Daten)")
    except Exception as e:
        send(chat_id, f"⚠ Fehler: {e}")


def selftest():
    """Prüft Token + Erreichbarkeit (getMe) und schickt – falls ALLOWED gesetzt –
    eine Testnachricht. So lässt sich 'rein/raus' in einem Schritt verifizieren."""
    if not TOKEN:
        print("FEHLER: TELEGRAM_BOT_TOKEN fehlt in der .env"); return
    try:
        me = _call("getMe", {})
    except Exception as e:
        print(f"✗ Keine Verbindung zu Telegram: {e}"); return
    if not me.get("ok"):
        print(f"✗ Token ungültig? Antwort: {me}"); return
    u = me["result"]
    print(f"✓ Bot verbunden: @{u.get('username')} (id {u.get('id')})")
    if ALLOWED:
        try:
            send(ALLOWED, "✅ Athlete.AI Telegram-Bot funktioniert. Schick /hilfe für alle Befehle.")
            print(f"✓ Testnachricht an chat_id {ALLOWED} gesendet – schau in Telegram.")
        except Exception as e:
            print(f"✗ Senden fehlgeschlagen: {e}")
    else:
        print("ℹ TELEGRAM_ALLOWED_CHAT nicht gesetzt. Schreib dem Bot in Telegram /start –")
        print("  er antwortet dann mit deiner chat_id, die du in die .env eintragen kannst.")
    # Eingehende Updates anzeigen (zeigt, ob Nachrichten ankommen)
    try:
        res = _call("getUpdates", {"timeout": 0})
        n = len(res.get("result", []))
        print(f"ℹ Wartende eingehende Nachrichten: {n}")
    except Exception:
        pass


def main():
    if not TOKEN:
        print("FEHLER: TELEGRAM_BOT_TOKEN fehlt in der .env"); return
    print("Befehls-Bot läuft. Strg+C zum Beenden.")
    offset = None
    while True:
        try:
            params = {"timeout": 60}
            if offset:
                params["offset"] = offset
            res = _call("getUpdates", params)
            for upd in res.get("result", []):
                offset = upd["update_id"] + 1
                msg = upd.get("message") or upd.get("edited_message")
                if not msg or "text" not in msg:
                    continue
                cid = msg["chat"]["id"]
                if ALLOWED and str(cid) != str(ALLOWED):
                    send(cid, "Dieser Bot ist privat."); continue
                handle(cid, msg["text"])
        except KeyboardInterrupt:
            print("\nBeendet."); break
        except Exception as e:
            print("Poll-Fehler:", e); time.sleep(5)


if __name__ == "__main__":
    import sys
    if "--test" in sys.argv:
        selftest()
    else:
        main()
