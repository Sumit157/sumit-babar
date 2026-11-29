"""CHK-05 — solar consistency (computed elevation, never fixed clock hours).

* night_bright — GHI above zero while the sun is below the civil-twilight
  boundary: physically impossible.
* day_dark — sustained zero-ish GHI while the sun is well up: shaded or dead
  sensor (suppressed by the stationarity guard for genuine nightly zeros).
* ghi_envelope — GHI above k * S0 * sin(elevation): exceeds what the sun can
  deliver (cloud enhancement allows up to k, configured).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from config import (ISSUE_DAY_DARK, ISSUE_ENVELOPE, ISSUE_NIGHT_BRIGHT,
                    QCConfig)
from src.model import Dataset, LogicalFlag
from src.runs import contiguous_runs
from src.solar import solar_elevation


def find_solar(ds: Dataset, cfg: QCConfig, claimed: set) -> list[LogicalFlag]:
    flags: list[LogicalFlag] = []
    for sid, df in ds.weather.items():
        if "ghi_wm2" not in df.columns:
            continue
        station = ds.stations[sid]
        ts = pd.DatetimeIndex(df["ts"])
        ghi = pd.to_numeric(df["ghi_wm2"], errors="coerce")
        el = solar_elevation(ts, station.lat, station.lon)
        max_gap = pd.Timedelta(minutes=int(station.interval_min * 1.5))

        # --- night bright -------------------------------------------------
        nb = (el < cfg.solar_night_el_deg) & (ghi > cfg.solar_night_bright_ghi)
        nb &= ghi.notna()
        if nb.any():
            runs = contiguous_runs(nb.to_numpy(), ts, max_gap)
            flags.append(LogicalFlag(
                station_id=sid, channel="ghi_wm2", issue=ISSUE_NIGHT_BRIGHT,
                action="exclude",
                windows=[(ts[a], ts[b]) for a, b in runs],
                rows=[t for a, b in runs for t in ts[a : b + 1]],
                note=(f"{int(nb.sum())} readings with GHI up to "
                      f"{float(ghi[nb].max()):g} W/m2 while the sun is below "
                      f"{cfg.solar_night_el_deg:g} deg elevation — impossible "
                      f"daylight, excluded"),
            ))

        # --- day dark -----------------------------------------------------
        dd = (el > cfg.solar_day_el_deg) & (ghi <= cfg.solar_night_bright_ghi)
        dd &= ghi.notna()
        runs = [(a, b) for a, b in contiguous_runs(dd.to_numpy(), ts, max_gap)
                if b - a + 1 >= cfg.solar_day_dark_min_rows]
        if runs:
            flags.append(LogicalFlag(
                station_id=sid, channel="ghi_wm2", issue=ISSUE_DAY_DARK,
                action="exclude",
                windows=[(ts[a], ts[b]) for a, b in runs],
                rows=[t for a, b in runs for t in ts[a : b + 1]],
                note=(f"{len(runs)} run(s) of >= {cfg.solar_day_dark_min_rows} "
                      f"intervals with GHI <= {cfg.solar_night_bright_ghi:g} "
                      f"W/m2 while the sun is above "
                      f"{cfg.solar_day_el_deg:g} deg — sensor dark in daylight, "
                      f"excluded"),
            ))

        # --- sun-angle envelope (sun well up only, see config) -------------
        daytime = el > cfg.solar_envelope_min_el_deg
        limit = (cfg.solar_envelope_k * cfg.solar_constant
                 * np.sin(np.radians(np.clip(el, 0.0, None))))
        env = daytime & (ghi > limit) & ghi.notna()
        if env.any():
            ratio = float(np.max(ghi[env].to_numpy() / limit[env]))
            runs = contiguous_runs(env.to_numpy(), ts, max_gap)
            flags.append(LogicalFlag(
                station_id=sid, channel="ghi_wm2", issue=ISSUE_ENVELOPE,
                action="exclude",
                windows=[(ts[a], ts[b]) for a, b in runs],
                rows=[t for a, b in runs for t in ts[a : b + 1]],
                note=(f"{int(env.sum())} readings exceed the sun-angle envelope "
                      f"{cfg.solar_envelope_k:g} x {cfg.solar_constant:g} x "
                      f"sin(el) (max ratio {ratio:.2f}) — more than the sun can "
                      f"deliver, excluded"),
            ))
    return flags
