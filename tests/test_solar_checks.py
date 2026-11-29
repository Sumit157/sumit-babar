"""CHK-05 solar-consistency tests (computed elevation, never clock hours)."""
from __future__ import annotations

import pandas as pd

from config import ISSUE_DAY_DARK, ISSUE_ENVELOPE, ISSUE_NIGHT_BRIGHT, QCConfig
from src.io import load_dataset
from src.solar import solar_elevation
from src.solar_checks import find_solar
from tests.helpers import read_weather, set_constant_run, write_weather, START


def _first_stamp_at(root, predicate) -> pd.Timestamp:
    """First timestamp whose computed solar elevation matches ``predicate``."""
    cfg = QCConfig()
    ds = load_dataset(root, cfg)
    st = ds.stations["K1"]
    ts = pd.DatetimeIndex(ds.weather["K1"]["ts"])
    el = solar_elevation(ts, st.lat, st.lon)
    hits = ts[predicate(el)]
    assert len(hits), "no timestamp matches the elevation predicate"
    return hits[0]


def test_clean_pack_has_no_solar_flags(clean_pack):
    assert find_solar(load_dataset(clean_pack), QCConfig(), set()) == []


def test_bright_reading_in_full_night_is_excluded(clean_pack):
    t = _first_stamp_at(clean_pack, lambda el: el < -6.0)
    df = read_weather(clean_pack, "K1")
    df.loc[df["ts"] == t, "ghi_wm2"] = 300.0
    write_weather(clean_pack, "K1", df)
    flags = find_solar(load_dataset(clean_pack), QCConfig(), set())
    assert [(f.station_id, f.channel, f.issue, f.action) for f in flags] == [
        ("K1", "ghi_wm2", ISSUE_NIGHT_BRIGHT, "exclude")]
    assert "impossible daylight" in flags[0].note


def test_sustained_darkness_in_daylight_is_excluded(clean_pack):
    cfg = QCConfig()
    ds = load_dataset(clean_pack, cfg)
    st = ds.stations["K1"]
    ts = pd.DatetimeIndex(ds.weather["K1"]["ts"])
    el = solar_elevation(ts, st.lat, st.lon)
    day = ts[el > cfg.solar_day_el_deg]
    assert len(day) > 60, "synthetic day block too short"
    start = day[30]                    # well inside the daylight block
    set_constant_run(clean_pack, "K1", "ghi_wm2", start, 14, 0.0)
    flags = find_solar(load_dataset(clean_pack, cfg), cfg, set())
    assert [(f.station_id, f.channel, f.issue, f.action) for f in flags] == [
        ("K1", "ghi_wm2", ISSUE_DAY_DARK, "exclude")]
    assert "sensor dark in daylight" in flags[0].note


def test_ghi_above_sun_angle_envelope_is_excluded(clean_pack):
    # A stamp where the sun is well up but far from its peak: 1400 W/m2 is
    # inside the physical bounds yet above 1.5 x 1361 x sin(el).
    t = _first_stamp_at(clean_pack, lambda el: (el > 20.0) & (el < 40.0))
    df = read_weather(clean_pack, "K1")
    df.loc[df["ts"] == t, "ghi_wm2"] = 1400.0
    write_weather(clean_pack, "K1", df)
    flags = find_solar(load_dataset(clean_pack), QCConfig(), set())
    assert [(f.station_id, f.channel, f.issue, f.action) for f in flags] == [
        ("K1", "ghi_wm2", ISSUE_ENVELOPE, "exclude")]
    assert "more than the sun can deliver" in flags[0].note
