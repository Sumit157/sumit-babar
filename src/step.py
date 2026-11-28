"""Generic sustained level-step detection.

Used by three detectors that share the same shape of evidence:
  * logger-vs-GPS clock offset (CHK-01): a step of hours = clock jump,
  * sea-level pressure vs peer median (CHK-07): a step of hPa = board swap,
  * wind-speed ratio vs peer median (CHK-07): a factor step = anemometer swap.

A step at index i is accepted when:
  1. |post - pre| > theta, where pre/post are window medians around i,
  2. the first row of the sustain segment already sits on the new side
     (onset alignment — this pins the boundary to the first affected sample),
  3. at least ``sustain_frac`` of the sustain segment sits on the new side.
The first accepted i is returned (earliest boundary).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class StepResult:
    index: int          # first row of the new level
    magnitude: float    # post - pre
    pre_median: float
    post_median: float


def detect_level_step(
    times,
    values,
    *,
    theta: float,
    pre_window: str,
    post_window: str,
    sustain: str,
    guard: str = "0h",
    sustain_frac: float = 0.9,
) -> StepResult | None:
    t = pd.DatetimeIndex(times)
    if len(t) < 8:
        return None
    # Normalise to nanoseconds explicitly: pandas may index in us/ms/ns units
    # while Timedelta.value is ns — mixing them silently corrupts windows.
    t_i8 = t.to_numpy(dtype="datetime64[ns]").astype("int64")
    v = np.asarray(values, dtype=float)
    n = len(v)

    def _ns(window: str) -> int:
        return int(pd.Timedelta(window).to_numpy()
                   .astype("timedelta64[ns]").astype("int64"))

    pre_d = _ns(pre_window)
    post_d = _ns(post_window)
    guard_d = _ns(guard)
    sus_d = _ns(sustain)

    deltas = np.diff(t_i8)
    delta = int(np.median(deltas)) if len(deltas) else 0
    if delta <= 0:
        return None
    sus_n = max(2, int(round(sus_d / delta)))

    for i in range(n):
        pre_hi = int(np.searchsorted(t_i8, t_i8[i] - guard_d)) if guard_d else i
        pre_lo = int(np.searchsorted(t_i8, t_i8[i] - pre_d))
        if pre_hi - pre_lo < 2:
            continue
        seg0 = int(np.searchsorted(t_i8, t_i8[i] + guard_d)) if guard_d else i
        seg1 = min(n, seg0 + sus_n)
        post_hi = int(np.searchsorted(t_i8, t_i8[i] + post_d))
        if seg1 - seg0 < 2 or post_hi - seg0 < 2:
            continue
        pre = float(np.nanmedian(v[pre_lo:pre_hi]))
        post = float(np.nanmedian(v[seg0:post_hi]))
        if not np.isfinite(pre) or not np.isfinite(post):
            continue
        if abs(post - pre) <= theta:
            continue
        seg = v[seg0:seg1]
        if np.isnan(seg).any():
            continue
        mid = (pre + post) / 2.0
        side = 1.0 if post > pre else -1.0
        on = (seg - mid) * side > 0
        if not on[0]:          # onset alignment: boundary = first affected sample
            continue
        if float(on.mean()) < sustain_frac:
            continue
        # Report the first row of the new level (post window start): with a
        # guard > 0 that is i + guard, which is the true boundary.
        return StepResult(index=seg0, magnitude=post - pre,
                          pre_median=pre, post_median=post)
    return None
