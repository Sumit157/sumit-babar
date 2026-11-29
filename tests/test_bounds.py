"""CHK-02 physical-bounds tests, including spike-claim deduplication."""
from __future__ import annotations

import pandas as pd

from config import QCConfig
from src.bounds import find_bounds
from src.io import load_dataset
from tests.helpers import read_weather, write_weather, START


def test_clean_pack_has_no_bounds_violations(clean_pack):
    assert find_bounds(load_dataset(clean_pack), QCConfig(), set()) == []


def test_rh_above_100_is_excluded_but_100_is_valid(clean_pack):
    stamps = [START + pd.Timedelta(days=1, minutes=10 * k) for k in range(3)]
    at_limit = START + pd.Timedelta(days=1, hours=5)
    df = read_weather(clean_pack, "K2")
    for t, v in zip(stamps, (101.0, 103.0, 105.0)):
        df.loc[df["ts"] == t, "rh_pct"] = v
    df.loc[df["ts"] == at_limit, "rh_pct"] = 100.0
    write_weather(clean_pack, "K2", df)

    flags = find_bounds(load_dataset(clean_pack), QCConfig(), set())
    assert [(f.station_id, f.channel, f.action) for f in flags] == [
        ("K2", "rh_pct", "exclude")]
    f = flags[0]
    assert f.windows == [(stamps[0], stamps[-1])]
    assert len(f.rows) == 3                      # the ==100 row is not counted
    assert "3 readings outside the physical range [0, 100]" in f.note
    assert "observed min 101, max 105" in f.note
    assert "1 readings exactly at 100 are valid" in f.note


def test_spike_claimed_rows_are_not_double_reported(clean_pack):
    t = START + pd.Timedelta(days=2, hours=14, minutes=20)
    df = read_weather(clean_pack, "K1")
    df.loc[df["ts"] == t, "temp_c"] = 85.0      # impossible: spike AND bounds
    write_weather(clean_pack, "K1", df)
    ds = load_dataset(clean_pack)

    # without a claim the bounds checker reports the row too
    assert [f.channel for f in find_bounds(ds, QCConfig(), set())] == ["temp_c"]
    # with the spike's claim the row stays reported exactly once
    claimed = {("K1", "temp_c", t)}
    assert find_bounds(ds, QCConfig(), claimed) == []
