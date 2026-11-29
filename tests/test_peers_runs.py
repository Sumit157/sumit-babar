"""Unit tests for the shared run/peer helpers."""
from __future__ import annotations

import pandas as pd

from src.peers import peer_median_of
from src.runs import contiguous_runs

MAX_GAP = pd.Timedelta(minutes=15)


def test_contiguous_runs_split_on_time_gaps():
    ts = pd.DatetimeIndex(["2024-06-01 00:00", "2024-06-01 00:10",
                           "2024-06-01 00:20", "2024-06-01 01:00",
                           "2024-06-01 01:10"])
    runs = contiguous_runs([True] * 5, ts, MAX_GAP)
    # a missing interval terminates the run rather than bridging it
    assert runs == [(0, 2), (3, 4)]


def test_contiguous_runs_handles_empty_mask():
    ts = pd.date_range("2024-06-01", periods=5, freq="10min")
    assert contiguous_runs([False] * 5, ts, MAX_GAP) == []


def test_contiguous_runs_reports_masked_positions_only():
    ts = pd.date_range("2024-06-01", periods=6, freq="10min")
    runs = contiguous_runs([False, True, True, False, True, False], ts, MAX_GAP)
    assert runs == [(1, 2), (4, 4)]


def test_peer_median_excludes_the_target_station():
    ts = pd.date_range("2024-06-01", periods=4, freq="10min")
    a = pd.Series([1.0, 2.0, 3.0, 4.0], index=ts)
    b = pd.Series([3.0, 4.0, 5.0, 6.0], index=ts)
    own = pd.Series([99.0, 99.0, 99.0, 99.0], index=ts)
    out = peer_median_of({"A": a, "B": b, "OWN": own}, "OWN", ts)
    assert list(out) == [2.0, 3.0, 4.0, 5.0]


def test_peer_median_tolerates_duplicate_labels_in_peers():
    ts = pd.date_range("2024-06-01", periods=3, freq="10min")
    a = pd.Series([1.0, 2.0, 3.0], index=ts)
    dup = pd.concat([a, a.iloc[[0]]])          # same label appears twice
    assert dup.index.has_duplicates
    out = peer_median_of({"A": a, "B": dup}, "X", ts)
    # dedupe keeps the first copy, so the median equals the plain series
    assert list(out) == [1.0, 2.0, 3.0]
