"""CHK-01 chronology tests: clock correction, grid gaps, duplicates."""
from __future__ import annotations

import numpy as np
import pandas as pd

from config import ISSUE_CLOCK, ISSUE_DUP, ISSUE_GAP, QCConfig
from src.chronology import correct_clocks, find_duplicates, find_gaps
from src.io import load_dataset
from tests.helpers import (drop_rows, duplicate_rows, file_snapshot,
                           shift_clock, START)


def _chronology(root, cfg=None):
    cfg = cfg or QCConfig()
    ds = load_dataset(root, cfg)
    claimed: set = set()
    flags = (correct_clocks(ds, cfg, claimed)
             + find_gaps(ds, cfg, claimed)
             + find_duplicates(ds, cfg, claimed))
    return ds, flags


def test_clean_pack_has_no_chronology_flags(clean_pack):
    _, flags = _chronology(clean_pack)
    assert flags == []


def test_missing_intervals_are_one_exclude_window(clean_pack):
    stamps = [START + pd.Timedelta(days=1, minutes=10 * k) for k in range(4)]
    drop_rows(clean_pack, "K2", stamps)
    _, flags = _chronology(clean_pack)
    assert [(f.station_id, f.issue, f.action) for f in flags] == [
        ("K2", ISSUE_GAP, "exclude")]
    f = flags[0]
    assert f.windows == [(stamps[0], stamps[-1])]
    assert "4 intervals missing" in f.note


def test_short_missing_run_is_below_threshold(clean_pack):
    stamps = [START + pd.Timedelta(days=1, minutes=10 * k) for k in range(2)]
    drop_rows(clean_pack, "K2", stamps)
    _, flags = _chronology(clean_pack)
    assert flags == []


def test_duplicate_rows_are_reported_keep_first(clean_pack):
    stamps = [START + pd.Timedelta(days=2, minutes=10 * k) for k in range(2)]
    duplicate_rows(clean_pack, "K3", stamps)
    ds, flags = _chronology(clean_pack)
    assert [(f.station_id, f.issue, f.action) for f in flags] == [
        ("K3", ISSUE_DUP, "exclude")]
    f = flags[0]
    assert f.windows == [(stamps[0], stamps[-1])]
    assert "byte-identical" in f.note and "keep-first" in f.note
    assert "remain valid" in f.note
    # both copies are still present in memory: keep-first is a reporting
    # stance, the detector itself never deletes observations
    assert int(ds.weather["K3"]["ts"].duplicated().sum()) == 2


def test_clock_jump_is_corrected_in_memory_only(clean_pack):
    before = file_snapshot(clean_pack)
    from_ts = START + pd.Timedelta(days=3)
    shift_clock(clean_pack, "K1", from_ts, pd.Timedelta(hours=6))
    after_shift = file_snapshot(clean_pack)

    ds, flags = _chronology(clean_pack)
    assert [(f.station_id, f.issue, f.action) for f in flags] == [
        ("K1", ISSUE_CLOCK, "correct")]
    assert flags[0].windows[0][0] == from_ts
    assert "source files untouched" in flags[0].note

    # the in-memory frame is back on the exact 10-minute grid, in order
    ts = pd.DatetimeIndex(ds.weather["K1"]["ts"])
    ns = ts.to_numpy(dtype="datetime64[ns]").astype("int64")
    assert np.all(np.diff(ns) == 10 * 60 * 1_000_000_000)
    assert not ts.duplicated().any()

    # detection runs never write: files are exactly as the shift left them
    assert file_snapshot(clean_pack) == after_shift
    assert before != after_shift
