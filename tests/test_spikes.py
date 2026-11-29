"""CHK-04 local-outlier (spike) tests: exclude vs keep decision rules."""
from __future__ import annotations

import pandas as pd

from config import ISSUE_SPIKE, QCConfig
from src.io import load_dataset
from src.spikes import find_spikes
from tests.helpers import read_weather, write_weather, START


def _spikes(root, claimed=None):
    return find_spikes(load_dataset(root, QCConfig()), QCConfig(),
                       claimed if claimed is not None else set())


def test_clean_pack_has_no_spikes(clean_pack):
    assert _spikes(clean_pack) == []


def test_impossible_temperature_is_excluded(clean_pack):
    t = START + pd.Timedelta(days=2, hours=14, minutes=20)
    df = read_weather(clean_pack, "K1")
    df.loc[df["ts"] == t, "temp_c"] = 85.0
    write_weather(clean_pack, "K1", df)
    claimed: set = set()
    flags = _spikes(clean_pack, claimed)
    assert [(f.station_id, f.channel, f.issue, f.action) for f in flags] == [
        ("K1", "temp_c", ISSUE_SPIKE, "exclude")]
    assert "outside the physical bounds" in flags[0].note
    # the row is claimed so CHK-02 will not report it a second time
    assert ("K1", "temp_c", t) in claimed


def test_gross_but_in_bounds_temperature_is_excluded(clean_pack):
    t = START + pd.Timedelta(days=2, hours=4)
    df = read_weather(clean_pack, "K1")
    df.loc[df["ts"] == t, "temp_c"] = -40.0
    write_weather(clean_pack, "K1", df)
    flags = _spikes(clean_pack)
    assert [(f.station_id, f.channel, f.action) for f in flags] == [
        ("K1", "temp_c", "exclude")]
    assert "gross deviation from the peer median" in flags[0].note


def test_moderate_local_excursion_is_kept(clean_pack):
    t = START + pd.Timedelta(days=2, hours=4)
    df = read_weather(clean_pack, "K1")
    df.loc[df["ts"] == t, "temp_c"] += 12.0
    write_weather(clean_pack, "K1", df)
    flags = _spikes(clean_pack)
    assert [(f.station_id, f.channel, f.action) for f in flags] == [
        ("K1", "temp_c", "keep")]
    assert "retained" in flags[0].note


def test_plausible_wind_gust_is_kept_with_context(clean_pack):
    t = START + pd.Timedelta(days=2, hours=12)
    df = read_weather(clean_pack, "K1")
    df.loc[df["ts"] == t, "wind_kmh"] = 40.0
    write_weather(clean_pack, "K1", df)
    flags = _spikes(clean_pack)
    assert [(f.station_id, f.channel, f.action) for f in flags] == [
        ("K1", "wind_kmh", "keep")]
    note = flags[0].note
    assert "plausible gust" in note
    assert "within bounds" in note
