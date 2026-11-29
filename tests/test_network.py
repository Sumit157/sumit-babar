"""CHK-07 network-consistency tests (steps, excursion, direction evidence)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from config import ISSUE_P_EXCURSION, ISSUE_P_STEP, ISSUE_WIND_STEP, QCConfig
from src.io import load_dataset
from src.network import find_network
from tests.helpers import read_weather, write_weather, START

# The step gates need a full pre-window, a 6 h sustain and a 7 d hold, so
# these tests use a longer synthetic pack than the default one.
DAYS = 21
BOUNDARY = START + pd.Timedelta(days=10)


def _network(root):
    return find_network(load_dataset(root, QCConfig()), QCConfig(), set())


def _inject(root, sid, channel, transform, start=BOUNDARY, end=None):
    df = read_weather(root, sid)
    mask = df["ts"] >= start
    if end is not None:
        mask &= df["ts"] < end
    df.loc[mask, channel] = transform(df.loc[mask, channel])
    write_weather(root, sid, df)


def test_clean_pack_has_no_network_flags(dataset_factory):
    assert _network(dataset_factory(days=DAYS)) == []


def test_pure_pressure_offset_is_corrected(dataset_factory):
    root = dataset_factory(days=DAYS)
    _inject(root, "K1", "pressure_hpa", lambda s: s + 10.0)
    flags = _network(root)
    assert [(f.station_id, f.issue, f.action) for f in flags] == [
        ("K1", ISSUE_P_STEP, "correct")]
    assert flags[0].windows[0][0] == BOUNDARY
    assert "variability unchanged" in flags[0].note
    assert "source files untouched" in flags[0].note


def test_pressure_step_without_pure_offset_is_only_kept(dataset_factory):
    # A step whose post-step spread blows up has no pure-offset corroboration:
    # per the governing principle it must not be auto-corrected.
    root = dataset_factory(days=DAYS)
    df = read_weather(root, "K1")
    post = df["ts"] >= BOUNDARY
    n = int(post.sum())
    wobble = 3.0 * np.sin(np.arange(n) * 2 * np.pi / 12.0)   # std ~2.1 hPa
    df.loc[post, "pressure_hpa"] = (
        df.loc[post, "pressure_hpa"].to_numpy() + 10.0 + wobble)
    write_weather(root, "K1", df)
    flags = _network(root)
    assert [(f.station_id, f.issue, f.action) for f in flags] == [
        ("K1", ISSUE_P_STEP, "keep")]
    assert "no pure-offset corroboration" in flags[0].note


def test_two_day_pressure_excursion_is_kept_for_investigation(dataset_factory):
    root = dataset_factory(days=DAYS)
    _inject(root, "K1", "pressure_hpa", lambda s: s - 3.0,
            start=START + pd.Timedelta(days=5),
            end=START + pd.Timedelta(days=7))
    flags = _network(root)
    assert [(f.station_id, f.issue, f.action) for f in flags] == [
        ("K1", ISSUE_P_EXCURSION, "keep")]
    f = flags[0]
    assert f.windows == [(START + pd.Timedelta(days=5),
                          START + pd.Timedelta(days=7)
                          - pd.Timedelta(minutes=10))]
    assert "2 consecutive day(s)" in f.note
    assert "no automatic correction" in f.note


def test_wind_scale_step_with_unchanged_direction_is_excluded(dataset_factory):
    root = dataset_factory(days=DAYS)
    _inject(root, "K1", "wind_kmh", lambda s: (s * 0.2).round(1))
    flags = _network(root)
    assert [(f.station_id, f.issue, f.action) for f in flags] == [
        ("K1", ISSUE_WIND_STEP, "exclude")]
    assert flags[0].windows[0][0] == BOUNDARY
    assert "speed-only scale change" in flags[0].note
    assert "anemometer swap" in flags[0].note


def test_wind_step_without_direction_corroboration_is_kept(dataset_factory):
    # Speed drops AND direction stops tracking the network: that is only
    # network-relative evidence, so the rows are retained for review.
    root = dataset_factory(days=DAYS)
    _inject(root, "K1", "wind_kmh", lambda s: (s * 0.2).round(1))
    _inject(root, "K1", "wind_dir_deg", lambda s: (s + 180.0) % 360.0)
    flags = _network(root)
    assert [(f.station_id, f.issue, f.action) for f in flags] == [
        ("K1", ISSUE_WIND_STEP, "keep")]
    assert "no independent corroboration" in flags[0].note
