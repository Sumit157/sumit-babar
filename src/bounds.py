"""CHK-02 — physical bounds.

Rows already claimed by a local-spike report are skipped so a single impossible
reading is reported once (the spike row), not twice.
"""
from __future__ import annotations

import pandas as pd

from config import ISSUE_BOUNDS, QCConfig
from src.model import Dataset, LogicalFlag
from src.runs import contiguous_runs


def find_bounds(ds: Dataset, cfg: QCConfig, claimed: set) -> list[LogicalFlag]:
    flags: list[LogicalFlag] = []
    for sid, df in ds.weather.items():
        station = ds.stations[sid]
        max_gap = pd.Timedelta(minutes=int(station.interval_min * 1.5))
        ts = pd.DatetimeIndex(df["ts"])
        for channel, (lo, hi) in cfg.bounds.items():
            if channel not in df.columns:
                continue
            v = pd.to_numeric(df[channel], errors="coerce")
            viol = ((v < lo) | (v > hi)) & v.notna()
            for i in df.index[viol]:
                if (sid, channel, df.at[i, "ts"]) in claimed:
                    viol.at[i] = False          # already reported as a spike
            if not viol.any():
                continue

            windows: list[tuple[pd.Timestamp, pd.Timestamp]] = []
            rows: list[pd.Timestamp] = []
            for a, b in contiguous_runs(viol.to_numpy(), ts, max_gap):
                windows.append((ts[a], ts[b]))
                rows.extend(ts[a : b + 1])

            vals = v[viol]
            n_hi = int((v > hi).sum())
            n_lo = int((v < lo).sum())
            n_eq = int((v == hi).sum())
            note = (
                f"{len(rows)} readings outside the physical range "
                f"[{lo:g}, {hi:g}] ({n_hi} above {hi:g}, {n_lo} below {lo:g}; "
                f"observed min {vals.min():g}, max {vals.max():g})"
            )
            if n_eq:
                note += (f"; {n_eq} readings exactly at {hi:g} are valid and "
                         f"retained")
            note += "; physically impossible values, excluded"
            flags.append(LogicalFlag(
                station_id=sid, channel=channel, issue=ISSUE_BOUNDS,
                action="exclude", windows=windows, note=note, rows=rows,
            ))
    return flags
