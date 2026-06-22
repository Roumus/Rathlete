# -*- coding: utf-8 -*-
"""
app.py – Athlete.AI als echtes Desktop-App-Fenster (statt Browser-Tab).

Startet den Flask-Server im Hintergrund und öffnet ein natives Fenster.
Fühlt sich an wie eine eigenständige App (eigenes Fenster, Taskleisten-Eintrag).

EINMALIG installieren:
    venv\\Scripts\\pip install pywebview

STARTEN:
    venv\\Scripts\\python app.py
(oder per Doppelklick auf start_app.bat)
"""

import threading
import time

from api_server import app, init_db, export_coach_snapshot

try:
    import webview  # pip install pywebview
except ImportError:
    webview = None


def _run_server():
    # use_reloader=False, sonst startet Flask den Prozess doppelt
    app.run(port=5000, debug=False, use_reloader=False)


def main():
    init_db()
    export_coach_snapshot()
    threading.Thread(target=_run_server, daemon=True).start()
    time.sleep(1.5)
    if webview is None:
        # Fallback ohne pywebview: einfach Browser öffnen
        import webbrowser
        print("pywebview nicht installiert – öffne stattdessen den Browser.")
        print("Für das App-Fenster:  venv\\Scripts\\pip install pywebview")
        webbrowser.open("http://localhost:5000")
        # Server am Leben halten
        while True:
            time.sleep(3600)
    else:
        webview.create_window("Athlete.AI", "http://localhost:5000",
                              width=1200, height=860, min_size=(900, 600))
        webview.start()


if __name__ == "__main__":
    main()
