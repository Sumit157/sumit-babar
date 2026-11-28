"""Generic step-detector tests."""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.step import detect_level_step

KW = dict(theta=4.0, pre_window="12h", post_window="12h",
          sustain="6h", guard="0h", sustain_frac=0.9)


def _series(days=6, interval="10min", seed=3):
    rng = np.random.default_rng(seed)
    ts = pd.date_range("2024-06-01", periods=days * 144, freq=interval)
    return ts, rng.normal(0, 0.4, len(ts))


def test_detects_step_at_exact_boundary():
    ts, v = _series()
    v = v + 7.5
    i0 = ts.get_loc(pd.Timestamp("2024-06-03 17:20"))
    v[i0:] += 8.0
    res = detect_level_step(ts, v, **KW)
    assert res is not None
    assert ts[res.index] == pd.Timestamp("2024-06-03 17:20")
    assert abs(res.magnitude - 8.0) < 0.5


def test_no_step_returns_none():
    ts, v = _series()
    assert detect_level_step(ts, v, **KW) is None


def test_small_bump_is_not_a_step():
    ts, v = _series()
    i0 = ts.get_loc(pd.Timestamp("2024-06-03 12:00"))
    v[i0:i0 + 12] += 3.0          # a 2-hour bump below theta over the window
    assert detect_level_step(ts, v, **KW) is None


def test_step_to_lower_level():
    ts, v = _series()
    v = v + 1.0
    i0 = ts.get_loc(pd.Timestamp("2024-06-04 00:00"))
    v[i0:] -= 1.5
    res = detect_level_step(ts, v, theta=0.5, pre_window="24h",
                            post_window="24h", sustain="6h", guard="0h")
    assert res is not None
    assert ts[res.index] == pd.Timestamp("2024-06-04 00:00")
    assert res.magnitude < 0


def test_guard_window_keeps_boundary_away_from_noise():
    ts, v = _series()
    i0 = ts.get_loc(pd.Timestamp("2024-06-03 12:00"))
    v[i0:] += 20.0
    res = detect_level_step(ts, v, theta=4.0, pre_window="48h",
                            post_window="48h", sustain="6h", guard="6h")
    assert res is not None
    # The reported index is the first row of the new level, which for a
    # guarded window is exactly the true boundary.
    assert ts[res.index] == pd.Timestamp("2024-06-03 12:00")
