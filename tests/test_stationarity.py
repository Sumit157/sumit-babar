"""CHK-03 stationarity (flatline) tests with the Stage 2 contextual guards."""
from __future__ import annotations

import pandas as pd

from config import ISSUE_FLATLINE, QCConfig
from src.io import load_dataset
from src.stationarity import find_flatlines
from tests.helpers import set_constant_run, START


def test_clean_pack_has_no_flatlines(clean_pack):
    assert find_flatlines(load_dataset(clean_pack), QCConfig(), set()) == []


def test_stuck_temperature_while_peers_vary_is_excluded(clean_pack):
    # A multi-day run so the peer median cycles through full diurnal swings
    # (guard C needs evidence that the network was NOT stable).
    start = START + pd.Timedelta(days=2)
    set_constant_run(clean_pack, "K1", "temp_c", start, 3 * 144, 6.5)
    flags = find_flatlines(load_dataset(clean_pack), QCConfig(), set())
    assert [(f.station_id, f.channel, f.issue, f.action) for f in flags] == [
        ("K1", "temp_c", ISSUE_FLATLINE, "exclude")]
    f = flags[0]
    assert f.windows == [(start, start + pd.Timedelta(days=3)
                          - pd.Timedelta(minutes=10))]
    assert len(f.rows) == 3 * 144
    assert "432 rows constant at 6.5" in f.note
    assert "peer median std" in f.note
    assert "readings stuck" in f.note


def test_stable_environment_guard_suppresses_network_wide_run(clean_pack):
    # Guard C: every station holds the same value, so the peer median never
    # moved — calm network conditions, not a stuck sensor.
    start = START + pd.Timedelta(days=2)
    for sid in ("K1", "K2", "K3", "K4"):
        set_constant_run(clean_pack, sid, "temp_c", start, 3 * 144, 6.5)
    assert find_flatlines(load_dataset(clean_pack), QCConfig(), set()) == []


def test_nightly_ghi_zeros_are_not_flagged(clean_pack):
    # Guard A: 6 h of zero GHI in the middle of the night (at this longitude
    # in June the night runs roughly 02:00-11:45 UTC) is genuine.
    start = START + pd.Timedelta(days=1, hours=4)
    set_constant_run(clean_pack, "K1", "ghi_wm2", start, 36, 0.0)
    assert find_flatlines(load_dataset(clean_pack), QCConfig(), set()) == []
