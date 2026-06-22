# -*- coding: utf-8 -*-
"""
applog.py – Strukturiertes Logging mit klaren Run-Markern.

Jeder Vorgang (Import, Re-Planung, Vorschlag, …) wird als abgegrenzter Block
geschrieben, damit man gezielt nur die letzten 1–2 Läufe lesen kann:

  ┌──────────────────────────────────────────────
  ▶ RUN 0007 | 2026-06-11T17:30:02 | import:strava
      … Detailzeilen …
  ◀ END 0007 | status=success | 2.4s | new=3 skip=12
  └──────────────────────────────────────────────

Hilfen zum Lesen:
  python applog.py            # letzten Run anzeigen
  python applog.py 2          # letzte 2 Runs
  python applog.py --errors   # nur Runs mit status!=success
"""

import sys
import time
from datetime import datetime
from pathlib import Path

import appdata
_LOGDIR   = appdata.LOG_DIR
LOG_PATH  = _LOGDIR / "athlete.log"
RUN_START = "▶ RUN"   # ▶
RUN_END   = "◀ END"   # ◀
SEP_TOP   = "┌" + "─" * 46
SEP_BOT   = "└" + "─" * 46
COUNTER   = _LOGDIR / ".runcount"


def _next_run_id() -> str:
    COUNTER.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    if COUNTER.exists():
        try:
            n = int(COUNTER.read_text().strip() or "0")
        except ValueError:
            n = 0
    n += 1
    COUNTER.write_text(str(n))
    return f"{n:04d}"


class RunLogger:
    """Context-Manager für einen abgegrenzten Log-Block.

    with RunLogger("import:strava") as log:
        log.line("68 Aktivitäten geladen")
        log.ok(new=3, skip=12)          # setzt status=success + Kennzahlen
    """

    def __init__(self, label: str):
        self.label = label
        self.run_id = _next_run_id()
        self.t0 = time.time()
        self.status = "success"
        self.meta = {}
        self._buf = []

    def __enter__(self):
        self._buf.append(SEP_TOP)
        self._buf.append(f"{RUN_START} {self.run_id} | {datetime.now().isoformat(timespec='seconds')} | {self.label}")
        return self

    def line(self, msg: str):
        self._buf.append(f"    {msg}")
        return self

    def ok(self, **meta):
        self.status = "success"; self.meta.update(meta)

    def fail(self, msg: str = "", **meta):
        self.status = "error"; self.meta.update(meta)
        if msg:
            self._buf.append(f"    ! {msg}")

    def __exit__(self, exc_type, exc, tb):
        if exc_type is not None:
            self.status = "error"
            self._buf.append(f"    ! EXCEPTION: {exc}")
        dur = f"{time.time() - self.t0:.1f}s"
        metastr = " ".join(f"{k}={v}" for k, v in self.meta.items())
        self._buf.append(f"{RUN_END} {self.run_id} | status={self.status} | {dur}" + (f" | {metastr}" if metastr else ""))
        self._buf.append(SEP_BOT)
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write("\n".join(self._buf) + "\n")
        return False  # Exceptions nicht unterdrücken


def read_last_runs(n: int = 1, errors_only: bool = False) -> str:
    """Gibt die letzten n Run-Blöcke als Text zurück (für schnelles Lesen)."""
    if not LOG_PATH.exists():
        return "(noch kein Log vorhanden)"
    lines = LOG_PATH.read_text(encoding="utf-8").splitlines()
    # Blöcke anhand der RUN_START-Marker zerlegen
    blocks, cur = [], []
    for ln in lines:
        if ln.startswith(SEP_TOP):
            if cur:
                blocks.append(cur)
            cur = [ln]
        else:
            cur.append(ln)
    if cur:
        blocks.append(cur)
    if errors_only:
        blocks = [b for b in blocks if any("status=error" in x for x in b)]
    sel = blocks[-n:] if n > 0 else blocks
    return "\n".join("\n".join(b) for b in sel) or "(keine passenden Runs)"


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--errors" in args:
        print(read_last_runs(0, errors_only=True))
    else:
        n = next((int(a) for a in args if a.isdigit()), 1)
        print(read_last_runs(n))
