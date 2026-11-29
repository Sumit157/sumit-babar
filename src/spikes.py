"""CHK-04 — local outliers (rolling-median spikes).

Spike rows are claimed before CHK-02 runs so an impossible excursion is
reported exactly once, as a spike (Stage 2 pipeline order).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from config import ISSUE_SPIKE, QCConfig
from src.model import Dataset, LogicalFlag
from src.peers import peer_median_of, channel_series


def find_spikes(ds: Dataset, cfg: QCConfig, claimed: set) -> list[LogicalFlag]:
    flags: list[LogicalFlag] = []
    for sid, df in ds.weather.items():
        ts = pd.DatetimeIndex(df["ts"])
        for channel in cfg.spike_channels:
            if channel not in df.columns:
                continue
            v = pd.to_numeric(df[channel], errors="coerce")
            roll = v.rolling(cfg.spike_window,
                             min_periods=cfg.spike_min_periods,
                             center=True).median()
            dev = (v - roll).abs()
            hits = np.where((dev > cfg.spike_dev.get(channel, np.inf))
                            & dev.notna().to_numpy())[0]
            if len(hits) == 0:
                continue

            lo, hi = cfg.bounds.get(channel, (np.nan, np.nan))
            peers = peer_median_of(
                {o: channel_series(odf, channel)
                 for o, odf in ds.weather.items()
                 if o != sid and channel in odf.columns},
                sid, ts)

            for i in hits:
                i = int(i)
                stamp = ts[i]
                claimed.add((sid, channel, stamp))
                value = float(v.iloc[i])
                local = float(roll.iloc[i])
                peer = float(peers.iloc[i])
                gross = (abs(value - peer) > cfg.spike_gross_dev.get(channel, np.inf))
                impossible = (value < lo) or (value > hi)
                if impossible or gross:
                    action = "exclude"
                    reason = ("outside the physical bounds "
                              f"[{lo:g}, {hi:g}]" if impossible else
                              f"gross deviation from the peer median ({peer:g})")
                    note = (f"{channel}={value:g} isolated excursion vs local "
                            f"median {local:g} (dev {value - local:+.1f}) — "
                            f"{reason}, excluded")
                else:
                    action = "keep"
                    note = (f"{channel}={value:g} isolated excursion vs local "
                            f"median {local:g} and peer median {peer:g}; within "
                            f"bounds and not grossly divergent — retained")
                    if channel == "wind_kmh" and np.isfinite(peer):
                        note += (f" (plausible gust; network "
                                 f"{np.nanmin(peers.iloc[max(0, i - 6):i + 7]):g}–"
                                 f"{np.nanmax(peers.iloc[max(0, i - 6):i + 7]):g} "
                                f"km/h around it)")
                flags.append(LogicalFlag(
                    station_id=sid, channel=channel, issue=ISSUE_SPIKE,
                    action=action, windows=[(stamp, stamp)], note=note,
                    rows=[stamp],
                ))
    return flags
