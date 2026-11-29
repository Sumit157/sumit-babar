"""CHK-03 — stationarity (flatlines) with the Stage 2 contextual guards.

Guard A (solar): nightly GHI zeros are genuine — only evaluate GHI runs that
reach above the configured elevation.
Guard C (stable environment): if the peer median barely moved during the run,
the whole network was calm/stable — genuine conditions, not a stuck sensor.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from config import ISSUE_FLATLINE, QCConfig
from src.model import Dataset, LogicalFlag
from src.peers import peer_median
from src.solar import solar_elevation


def find_flatlines(ds: Dataset, cfg: QCConfig, claimed: set) -> list[LogicalFlag]:
    flags: list[LogicalFlag] = []
    for sid, df in ds.weather.items():
        station = ds.stations[sid]
        ts = pd.DatetimeIndex(df["ts"])

        for channel in cfg.flatline_channels:
            if channel not in df.columns:
                continue
            v = pd.to_numeric(df[channel], errors="coerce")
            # Runs of an identical value; NaNs break a run, and so does a time
            # gap wider than 1.5 intervals (a hole is CHK-01's business).
            max_gap = pd.Timedelta(minutes=int(station.interval_min * 1.5))
            change = v.ne(v.shift())
            change |= pd.Series(ts, index=df.index).diff().gt(max_gap)
            key = change.cumsum()
            peers = peer_median(ds, sid, channel)

            windows: list[tuple[pd.Timestamp, pd.Timestamp]] = []
            window_rows: list[list[pd.Timestamp]] = []
            detail: list[str] = []

            for _, idx in key.groupby(key).groups.items():
                pos = np.asarray(list(idx), dtype=int)
                if len(pos) < cfg.flatline_min_rows:
                    continue
                vals = v.iloc[pos]
                if vals.isna().any() or vals.nunique() != 1:
                    continue
                t0, t1 = ts[pos[0]], ts[pos[-1]]

                # Guard A — GHI: skip runs that never leave the night.
                if channel == "ghi_wm2":
                    el = solar_elevation(ts[pos], station.lat, station.lon)
                    if float(np.max(el)) <= cfg.flatline_ghi_skip_below_el_deg:
                        continue

                # Guard C — stable environment: peers flat too => genuine.
                p = peers.iloc[pos].dropna()
                if p.empty:
                    continue                      # no peer evidence: be conservative
                pstd = float(p.std())
                if pstd < cfg.flatline_peer_std_min.get(channel, 0.0):
                    continue

                windows.append((t0, t1))
                window_rows.append(list(ts[pos]))
                detail.append(f"{len(pos)} rows constant at {vals.iloc[0]:g} "
                              f"({t0} -> {t1}), peer median std {pstd:.1f}")

            if not windows:
                continue
            note = ("; ".join(detail) +
                    " — readings stuck while the network varied, excluded")
            flags.append(LogicalFlag(
                station_id=sid, channel=channel, issue=ISSUE_FLATLINE,
                action="exclude", windows=windows, note=note,
                rows=[t for wr in window_rows for t in wr],
            ))
    return flags
