"""Solar geometry (Stage 2: day/night from computed elevation, never fixed hours).

Declination + equation-of-time approximation, validated during Stage 2: night
fractions and GHI envelopes matched the evidence on all eight stations, and the
same formula drives the S04 sunshine check. Timestamps are UTC.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def solar_elevation(ts: pd.DatetimeIndex, lat: float, lon: float) -> np.ndarray:
    """Solar elevation angle in degrees for each UTC timestamp at (lat, lon)."""
    ts = pd.DatetimeIndex(ts)
    doy = ts.day_of_year.to_numpy(dtype=float)
    frac = (ts.hour + ts.minute / 60.0 + ts.second / 3600.0).to_numpy(dtype=float) / 24.0

    decl = np.radians(23.45 * np.sin(np.radians(360.0 * (284.0 + doy) / 365.0)))
    b = np.radians(360.0 * (doy - 81.0) / 364.0)
    eot_min = 9.87 * np.sin(2 * b) - 7.53 * np.cos(b) - 1.5 * np.sin(b)  # minutes
    solar_time_h = frac * 24.0 + lon / 15.0 + eot_min / 60.0
    hour_angle = np.radians(15.0 * (solar_time_h - 12.0))

    lat_r = np.radians(lat)
    el = np.arcsin(
        np.sin(lat_r) * np.sin(decl)
        + np.cos(lat_r) * np.cos(decl) * np.cos(hour_angle)
    )
    return np.degrees(el)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in kilometres."""
    r = 6371.0
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp = np.radians(lat2 - lat1)
    dl = np.radians(lon2 - lon1)
    a = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return float(2 * r * np.arcsin(np.sqrt(a)))
