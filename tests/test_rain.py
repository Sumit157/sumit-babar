"""CHK-06 rain-gauge tests: D7 two-peer corroboration and release bursts."""
from __future__ import annotations

import pandas as pd

from config import ISSUE_RAIN_BURST, ISSUE_RAIN_ZERO, QCConfig
from src.io import load_dataset
from src.rain import find_rain
from tests.helpers import set_values, START


def _rain(root):
    return find_rain(load_dataset(root, QCConfig()), QCConfig(), set())


def _wet_stamps():
    # five 2.0 mm readings spread over one morning = 10 mm per peer
    return [START + pd.Timedelta(days=2, minutes=10 * k)
            for k in (0, 10, 20, 30, 40)]


def test_clean_pack_has_no_rain_flags(clean_pack):
    assert _rain(clean_pack) == []


def test_zero_run_with_every_peer_wet_is_excluded(clean_pack):
    stamps = _wet_stamps()
    for sid in ("K2", "K3", "K4"):
        set_values(clean_pack, sid, "rain_mm", {t: 2.0 for t in stamps})
    flags = _rain(clean_pack)
    assert [(f.station_id, f.issue, f.action) for f in flags] == [
        ("K1", ISSUE_RAIN_ZERO, "exclude")]
    f = flags[0]
    # K1 stays dry all week, so the corroborated run spans the whole series
    assert len(f.rows) == 7 * 144
    assert all(sid in f.note for sid in ("K2", "K3", "K4"))
    assert "every peer recorded >= 5 mm" in f.note
    assert "no replacement values invented" in f.note


def test_two_wet_peers_of_three_are_not_enough(clean_pack):
    # D7 + peer_frac=1.0: a lone dry neighbour must suppress the flag
    # (spatial intermittency is normal; only a wholly wet network is proof).
    stamps = _wet_stamps()
    for sid in ("K2", "K3"):
        set_values(clean_pack, sid, "rain_mm", {t: 2.0 for t in stamps})
    assert _rain(clean_pack) == []


def test_isolated_deluge_while_peers_stay_dry_is_excluded(clean_pack):
    t = START + pd.Timedelta(days=3, hours=12)
    set_values(clean_pack, "K1", "rain_mm", {t: 11.0})
    flags = _rain(clean_pack)
    assert [(f.station_id, f.issue, f.action) for f in flags] == [
        ("K1", ISSUE_RAIN_BURST, "exclude")]
    assert flags[0].windows == [(t, t)]
    assert "release burst" in flags[0].note
    assert "no peer recorded more than 1 mm" in flags[0].note


def test_deluge_with_wet_peers_is_a_real_event(clean_pack):
    t = START + pd.Timedelta(days=3, hours=12)
    set_values(clean_pack, "K1", "rain_mm", {t: 11.0})
    set_values(clean_pack, "K2", "rain_mm", {t: 6.0})   # network rained too
    assert _rain(clean_pack) == []
