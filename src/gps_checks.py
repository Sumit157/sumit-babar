"""CHK-08 — GPS position integrity.

The recorded GPS track is compared against the metadata coordinate. A large
mismatch excludes the *position only* — weather observations are untouched and
no replacement coordinate is invented (D5: there is no third reference to
arbitrate the true position).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from config import ISSUE_GPS, QCConfig
from src.model import Dataset, LogicalFlag
from src.solar import haversine_km


def _median_position(nmea: pd.DataFrame) -> tuple[float, float, int]:
    fixes = nmea[(nmea["kind"] == "RMC") & nmea["ck_ok"]
                 & (nmea["status"] == "A") & nmea["lat"].notna()
                 & nmea["lon"].notna()]
    if fixes.empty:
        return np.nan, np.nan, 0
    return (float(fixes["lat"].median()), float(fixes["lon"].median()),
            len(fixes))


def find_gps(ds: Dataset, cfg: QCConfig, claimed: set) -> list[LogicalFlag]:
    flags: list[LogicalFlag] = []
    positions: dict[str, tuple[float, float, int]] = {}
    for sid, nmea in ds.nmea.items():
        if nmea is None or nmea.empty or sid not in ds.weather:
            continue
        positions[sid] = _median_position(nmea)

    for sid, (lat, lon, n_fixes) in positions.items():
        if n_fixes == 0:
            continue
        station = ds.stations[sid]
        dist = haversine_km(lat, lon, station.lat, station.lon)
        if dist <= cfg.gps_max_dist_km:
            continue
        df = ds.weather[sid]
        note = (
            f"median GPS position over {n_fixes} fixes "
            f"({lat:.5f}, {lon:.5f}) lies {dist:.1f} km from the stations.csv "
            f"coordinate ({station.lat:.5f}, {station.lon:.5f}); GPS position "
            f"excluded only — weather observations unaffected and no "
            f"replacement coordinate invented"
        )
        # Corroboration: another station's track sitting on top of this one.
        for other, (olat, olon, on) in positions.items():
            if other == sid or on == 0:
                continue
            d_m = haversine_km(lat, lon, olat, olon) * 1000.0
            if d_m <= cfg.gps_copy_max_dist_m:
                note += (f"; coincides with {other}'s GPS track "
                         f"({d_m:.1f} m apart)")
        df_ts = pd.DatetimeIndex(df["ts"])
        flags.append(LogicalFlag(
            station_id=sid, channel="gps_position", issue=ISSUE_GPS,
            action="exclude", windows=[(df_ts[0], df_ts[-1])], note=note,
        ))
    return flags
