"""
import_all.py – Führt alle Importe aus (Strava + Garmin)
Verwendung:
  python import_all.py              # Letzte 7 Tage
  python import_all.py --days 90   # Letzte 90 Tage (Erstimport)
  python import_all.py --strava    # Nur Strava
  python import_all.py --garmin    # Nur Garmin
"""

import argparse
import sys
# Windows-Konsole nutzt teils cp1252 → Unicode (✓, Emojis) crasht beim print.
# Ausgabe auf UTF-8 umstellen (mit Ersatzzeichen statt Absturz).
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from database import init_db
from applog import RunLogger


def main():
    parser = argparse.ArgumentParser(description="Training Daten importieren")
    parser.add_argument("--days",   type=int, default=7, help="Letzte N Tage (default: 7)")
    parser.add_argument("--strava", action="store_true", help="Nur Strava")
    parser.add_argument("--garmin", action="store_true", help="Nur Garmin")
    args = parser.parse_args()

    # Wenn keine Option angegeben: beides importieren
    run_strava = args.strava or (not args.strava and not args.garmin)
    run_garmin = args.garmin or (not args.strava and not args.garmin)

    print(f"\n{'='*50}")
    print(f"  ATHLETE.AI Import – letzte {args.days} Tage")
    print(f"{'='*50}")

    init_db()

    results = {}

    if run_strava:
        with RunLogger(f"import:strava days={args.days}") as log:
            try:
                from strava_import import import_strava
                results["strava"] = import_strava(days=args.days)
                log.line(f"Strava: {results['strava']['new']} neu, {results['strava']['skipped']} vorhanden")
                log.ok(new=results["strava"]["new"], skip=results["strava"]["skipped"])
            except Exception as e:
                print(f"  Strava übersprungen: {e}")
                results["strava"] = {"error": str(e)}
                log.fail(str(e))

    if run_garmin:
        with RunLogger(f"import:garmin days={args.days}") as log:
            try:
                from garmin_import import import_garmin
                results["garmin"] = import_garmin(days=args.days)
                log.line(f"Garmin: {results['garmin']['new']} neu, {results['garmin']['skipped']} vorhanden")
                log.ok(new=results["garmin"]["new"], skip=results["garmin"]["skipped"])
            except Exception as e:
                print(f"  Garmin übersprungen: {e}")
                results["garmin"] = {"error": str(e)}
                log.fail(str(e))

    # Wettkampf-Ergebnisse automatisch aus Aktivitäten ableiten
    try:
        from performance import autocapture
        pc = autocapture()
        if pc.get("new_race_results"):
            print(f"  Leistung: {pc['new_race_results']} neue Wettkampf-Ergebnisse erkannt")
    except Exception as e:
        print(f"  Leistungs-Autoerfassung übersprungen: {e}")

    # Geplante Einheiten automatisch mit Aktivitäten verknüpfen (status=done)
    try:
        from matcher import auto_match
        mm = auto_match()
        if mm.get("matched"):
            print(f"  Plan-Abgleich: {mm['matched']} Einheit(en) als erledigt verknüpft")
    except Exception as e:
        print(f"  Plan-Abgleich übersprungen: {e}")

    print(f"\n{'='*50}")
    print("  Import abgeschlossen!")
    for source, result in results.items():
        if "error" not in result:
            print(f"  {source.capitalize()}: {result['new']} neu, {result['skipped']} vorhanden")
    print(f"{'='*50}\n")


if __name__ == "__main__":
    main()
