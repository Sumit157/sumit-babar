"""Peer (network) comparison helpers.

Network-relative evidence is *context*: per the Stage 2 governing principle it
never alone justifies ``exclude``/``correct`` — detectors here pair it with
physical or structural corroboration.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def channel_series(df: pd.DataFrame, channel: str) -> pd.Series:
    """A channel as a Series indexed by its (possibly duplicated) timestamps."""
    ts = pd.DatetimeIndex(df["ts"])
    return pd.Series(pd.to_numeric(df[channel], errors="coerce").to_numpy(),
                     index=ts)


def peer_median_of(series_map: dict[str, pd.Series], sid: str,
                   target_ts: pd.DatetimeIndex) -> pd.Series:
    """Median of every station's series except ``sid``, at ``target_ts``."""
    frames = []
    for other, s in series_map.items():
        if other == sid:
            continue
        frames.append(s[~s.index.duplicated(keep="first")])
    if not frames:
        return pd.Series(np.nan, index=target_ts)
    wide = pd.concat(frames, axis=1, sort=False)
    wide = wide.reindex(target_ts)          # duplicate target labels are fine
    return wide.median(axis=1)


def peer_median(ds, sid: str, channel: str) -> pd.Series:
    """Peer median of ``channel`` aligned to station ``sid``'s timestamps."""
    target_ts = pd.DatetimeIndex(ds.weather[sid]["ts"])
    series_map = {
        other: channel_series(odf, channel)
        for other, odf in ds.weather.items()
        if other != sid and channel in odf.columns
    }
    return peer_median_of(series_map, sid, target_ts)
