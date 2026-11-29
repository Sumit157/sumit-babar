"""Generic sustained level-step detection.

Used by three detectors that share the same shape of evidence:
  * logger-vs-GPS clock offset (CHK-01): a step of hours = clock jump,
  * sea-level pressure vs peer median (CHK-07): a step of hPa = board swap,
  * wind-speed ratio vs peer median (CHK-07): a factor step = anemometer swap.

A step at index i is accepted when:
  1. |post - pre| > theta, where pre/post are window medians around i,
  2. the first row of the sustain segment already sits on the new side
     (onset alignment — this pins the boundary to the first affected sample),
  3. at least ``sustain_frac`` of the sustain segment sits on the new side,
  4. optionally, the pre-window lies fully inside the series (a truncated
     pre-window cannot establish the pre-step level: dataset-start transients),
  5. optionally, the change is *sharp* — the largest single-interval change
     near the boundary is at least ``sharp_frac_min`` of the step magnitude
     (a level step jumps; a slow wander ramps),
  6. optionally, the new level *holds*: the median over ``hold_window`` after
     the boundary must still differ from the pre-level by > theta, and the
     level before the boundary must have been stable too (a transient dip
     recovers within days and its recovery is a return to baseline; an
     instrument change is permanent on both sides).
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
    require_full_history: bool = False,
    require_full_sustain: bool = False,
    sharp_frac_min: float | None = None,
    sharp_window: int = 2,
    hold_window: str | None = None,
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
    hold_d = _ns(hold_window) if hold_window is not None else 0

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
        if require_full_history and t_i8[i] - pre_d - guard_d < t_i8[0]:
            continue        # no complete pre-window: level unknown
        seg0 = int(np.searchsorted(t_i8, t_i8[i] + guard_d)) if guard_d else i
        seg1 = min(n, seg0 + sus_n)
        post_hi = int(np.searchsorted(t_i8, t_i8[i] + post_d))
        if seg1 - seg0 < 2 or post_hi - seg0 < 2:
            continue
        if require_full_sustain and seg0 + sus_n > n:
            continue        # sustain window runs past the data: cannot verify
        pre = float(np.nanmedian(v[pre_lo:pre_hi]))
        post = float(np.nanmedian(v[seg0:post_hi]))
        if not np.isfinite(pre) or not np.isfinite(post):
            continue
        mag = abs(post - pre)
        if mag <= theta:
            continue
        if sharp_frac_min is not None:
            # measured at the boundary (seg0), where the change occurs —
            # with a guard the candidate i itself sits in pre-step noise
            lo = max(1, seg0 - sharp_window)
            hi = min(n, seg0 + sharp_window + 1)
            d = np.abs(np.diff(v[lo - 1:hi]))
            d = d[np.isfinite(d)]
            sharp = float(d.max()) if len(d) else 0.0
            if sharp / mag < sharp_frac_min:
                continue    # ramp, not a step: slow wander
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
        if hold_window is not None:
            hold_hi = int(np.searchsorted(t_i8, t_i8[i] + hold_d))
            if hold_hi - seg0 >= 2:
                held = float(np.nanmedian(v[seg0:hold_hi]))
                if not np.isfinite(held) or abs(held - pre) <= theta:
                    continue    # transient dip: level recovered within days
            # The OLD level must also have held: recovering from a transient
            # leaves a stable level further back that differs from ``pre`` —
            # that is a return to baseline, not an instrument change.
            hold_lo = int(np.searchsorted(t_i8, t_i8[i] - hold_d))
            if pre_hi - hold_lo >= 2:
                old = float(np.nanmedian(v[hold_lo:pre_hi]))
                if np.isfinite(old) and abs(old - pre) > theta:
                    continue
        # Report the first row of the new level (post window start): with a
        # guard > 0 that is i + guard, which is the true boundary.
        return StepResult(index=seg0, magnitude=post - pre,
                          pre_median=pre, post_median=post)
    return None
