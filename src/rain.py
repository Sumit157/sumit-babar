"""CHK-06 — rain-gauge integrity.

* rain_zero_run — a long stretch of 0.0 mm while the network rained: the
  blocked-funnel signature (D7 two-peer rule: >= 2 peers each accumulating the
  configured minimum inside the run). No rainfall value is ever invented.
* rain_burst — a single-interval deluge while every peer stayed dry: the
  release burst that follows a cleared blockage.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from config import ISSUE_RAIN_BURST, ISSUE_RAIN_ZERO, QCConfig
from src.model import Dataset, LogicalFlag
from src.peers import channel_series
from src.runs import contiguous_runs


def find_rain(ds: Dataset, cfg: QCConfig, claimed: set) -> list[LogicalFlag]:
    flags: list[LogicalFlag] = []
    for sid, df in ds.weather.items():
        if "rain_mm" not in df.columns:
            continue
        station = ds.stations[sid]
        ts = pd.DatetimeIndex(df["ts"])
        rain = pd.to_numeric(df["rain_mm"], errors="coerce")
        max_gap = pd.Timedelta(minutes=int(station.interval_min * 1.5))
        peer_rain = {
            o: channel_series(odf, "rain_mm")
            for o, odf in ds.weather.items()
            if o != sid and "rain_mm" in odf.columns
        }

        # --- zero runs with network corroboration (D7) --------------------
        zero = rain.eq(0.0) & rain.notna()
        n_peers = len(peer_rain)
        required = max(cfg.rain_corroboration_peers,
                       int(np.ceil(cfg.rain_corroboration_peer_frac * n_peers)))
        for a, b in contiguous_runs(zero.to_numpy(), ts, max_gap):
            n = b - a + 1
            if n < cfg.rain_zero_min_rows:
                continue
            t0, t1 = ts[a], ts[b]
            sums = {}
            for other, s in peer_rain.items():
                window = s[(s.index >= t0) & (s.index <= t1)]
                sums[other] = float(window.sum()) if len(window) else np.nan
            corroborating = [o for o, tot in sums.items()
                             if np.isfinite(tot)
                             and tot >= cfg.rain_corroboration_mm]
            if len(corroborating) < required:
                continue                        # not network-wide => genuine
            peer_txt = ", ".join(f"{o} {sums[o]:g} mm"
                                 for o in sorted(sums) if np.isfinite(sums[o]))
            flags.append(LogicalFlag(
                station_id=sid, channel="rain_mm", issue=ISSUE_RAIN_ZERO,
                action="exclude", windows=[(t0, t1)],
                rows=list(ts[a : b + 1]),
                note=(f"{n} consecutive 0.0 mm readings ({t0} -> {t1}) while "
                      f"every peer recorded >= "
                      f"{cfg.rain_corroboration_mm:g} mm ({peer_txt}) — gauge "
                      f"under-recording through the whole event (blocked "
                      f"funnel); readings unreliable, no replacement values "
                      f"invented, excluded"),
            ))

        # --- release burst: deluge while peers stay dry -------------------
        for i in np.where((rain > cfg.rain_burst_mm) & rain.notna().to_numpy())[0]:
            i = int(i)
            vals = []
            for s in peer_rain.values():
                s2 = s[~s.index.duplicated(keep="first")]
                r = float(s2.reindex([ts[i]]).iloc[0])
                if np.isfinite(r):
                    vals.append(r)
            if not vals:
                continue                        # no peer evidence
            if max(vals) >= cfg.rain_burst_peer_max_mm:
                continue                        # network rained as well
            flags.append(LogicalFlag(
                station_id=sid, channel="rain_mm", issue=ISSUE_RAIN_BURST,
                action="exclude", windows=[(ts[i], ts[i])], rows=[ts[i]],
                note=(f"{float(rain.iloc[i]):g} mm in one interval at {ts[i]} "
                      f"while no peer recorded more than "
                      f"{cfg.rain_burst_peer_max_mm:g} mm (peer median "
                      f"{float(np.median(vals)):g} mm) — release burst of "
                      f"previously trapped water, excluded"),
            ))
    return flags
