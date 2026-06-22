# -*- coding: utf-8 -*-
"""
Pytest-Konfiguration: isolierte Test-Datenbank in einem temporären Ordner.

Setzt ATHLETE_DATA_DIR VOR dem Import der Backend-Module, damit keine echten
Nutzerdaten angefasst werden. Legt das Backend-Verzeichnis auf den Importpfad.
"""

import os
import sys
import tempfile
from pathlib import Path

import pytest

# Backend importierbar machen
ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

# Isolierten Datenordner setzen, bevor irgendein Backend-Modul importiert wird
_TMP = tempfile.mkdtemp(prefix="athleteai_test_")
os.environ["ATHLETE_DATA_DIR"] = _TMP


@pytest.fixture(scope="session", autouse=True)
def _init_db():
    """Frische Test-DB für die gesamte Session."""
    import database
    database.init_db()
    yield


@pytest.fixture()
def clean_db():
    """Leert die wichtigsten Tabellen vor einem Test, der DB-Zustand braucht."""
    import database
    conn = database.get_connection()
    for t in ("activities", "performance_log", "goals", "strength_sets"):
        try:
            conn.execute(f"DELETE FROM {t}")
        except Exception:
            pass
    conn.commit()
    conn.close()
    yield
