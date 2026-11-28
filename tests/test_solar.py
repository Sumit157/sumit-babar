"""Solar geometry and geo tests."""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.solar import haversine_km, solar_elevation


def test_noon_solstice_mid_latitude():
    ts = pd.DatetimeIndex(["2024-06-21 19:00"])  # ~solar noon at 105W in June
    el = solar_elevation(ts, lat=40.0, lon=-105.0)
    assert 65.0 < el[0] < 80.0


def test_midnight_is_deep_night():
    ts = pd.DatetimeIndex(["2024-06-21 06:00"])  # ~local midnight at 105W
    el = solar_elevation(ts, lat=40.0, lon=-105.0)
    assert el[0] < -20.0


def test_equinox_equator_noon_near_overhead():
    ts = pd.DatetimeIndex(["2024-03-20 12:00"])
    el = solar_elevation(ts, lat=0.0, lon=0.0)
    assert el[0] > 85.0


def test_night_day_partition_is_sane_over_a_day():
    ts = pd.date_range("2024-06-21 00:00", periods=144, freq="10min")
    el = solar_elevation(ts, lat=40.0, lon=-105.0)
    night = (el < -6).mean()
    day = (el > 10).mean()
    assert 0.30 < night < 0.55
    assert 0.30 < day < 0.60
    assert night + day < 1.0  # twilight exists between them


def test_haversine_known_distance():
    # One degree of longitude at the equator is ~111.19 km.
    assert abs(haversine_km(0.0, 0.0, 0.0, 1.0) - 111.19) < 0.5
    assert haversine_km(40.0, -105.0, 40.0, -105.0) == 0.0
