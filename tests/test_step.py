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


def test_full_history_gate_rejects_dataset_start_step():
    ts, v = _series()
    v = v + 7.5
    i0 = 30                       # < one pre-window after the series start
    v[i0:] += 8.0
    kw = dict(theta=4.0, pre_window="12h", post_window="12h",
              sustain="6h", guard="0h", sustain_frac=0.9)
    found = detect_level_step(ts, v, **kw)
    assert found is not None and ts[found.index] == ts[i0]
    # without a complete pre-window the pre-step level cannot be established
    assert detect_level_step(ts, v, require_full_history=True, **kw) is None


def test_full_sustain_gate_rejects_series_end_step():
    ts, v = _series()
    v = v + 7.5
    i0 = len(v) - 10              # sustain window runs past the data
    v[i0:] += 8.0
    kw = dict(theta=4.0, pre_window="12h", post_window="12h",
              sustain="6h", guard="0h", sustain_frac=0.9)
    found = detect_level_step(ts, v, **kw)
    assert found is not None and ts[found.index] == ts[i0]
    assert detect_level_step(ts, v, require_full_sustain=True, **kw) is None


def test_sharp_gate_rejects_ramp_but_accepts_jump():
    ts, v = _series()
    kw = dict(theta=4.0, pre_window="24h", post_window="24h",
              sustain="6h", guard="0h", sustain_frac=0.9,
              sharp_frac_min=0.5)
    # A gradual ramp has window medians that look like a level change, but
    # no single-interval jump near any candidate boundary.
    gradual = v + np.linspace(0, 60, len(v))
    assert detect_level_step(ts, gradual, **kw) is None
    # The same gate lets a genuine single-interval jump through.
    jumped = v.copy()
    i0 = ts.get_loc(pd.Timestamp("2024-06-03 12:00"))
    jumped[i0:] += 12.0
    res = detect_level_step(ts, jumped, **kw)
    assert res is not None
    assert ts[res.index] == pd.Timestamp("2024-06-03 12:00")


def test_hold_gate_rejects_transient_dip_and_its_recovery():
    ts, v = _series(days=12)
    v = v + 7.5
    i0 = ts.get_loc(pd.Timestamp("2024-06-04 00:00"))
    i1 = ts.get_loc(pd.Timestamp("2024-06-06 00:00"))
    v[i0:i1] -= 10.0              # a two-day dip that fully recovers
    kw = dict(theta=4.0, pre_window="12h", post_window="12h",
              sustain="6h", guard="0h", sustain_frac=0.9)
    res = detect_level_step(ts, v, **kw)
    assert res is not None and ts[res.index] == pd.Timestamp("2024-06-04 00:00")
    # Neither the dip nor its recovery is an instrument change: the level
    # does not hold after the dip, and the old level did not hold before
    # the recovery.
    assert detect_level_step(ts, v, hold_window="7D", **kw) is None
