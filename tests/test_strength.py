# -*- coding: utf-8 -*-
"""Tests für strength.py (e1RM nach Epley)."""

import strength


def test_e1rm_epley_known_values():
    # Epley: 1RM = w * (1 + reps/30)
    assert strength.e1rm(100, 1) == 103.3
    assert strength.e1rm(100, 0) == 0.0   # ohne reps -> 0
    assert strength.e1rm(0, 5) == 0.0     # ohne Gewicht -> 0
    assert strength.e1rm(60, 10) == 80.0  # 60*(1+10/30)=80


def test_e1rm_monotonic_in_reps():
    base = strength.e1rm(80, 1)
    more = strength.e1rm(80, 8)
    assert more > base


def test_e1rm_monotonic_in_weight():
    assert strength.e1rm(100, 5) > strength.e1rm(80, 5)
