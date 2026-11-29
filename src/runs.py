"""Contiguous run helpers shared by the detectors."""
from __future__ import annotations

import numpy as np
import pandas as pd


def contiguous_runs(mask, ts, max_gap: pd.Timedelta) -> list[tuple[int, int]]:
    """Positional ``[start, end]`` (inclusive) ranges of True values.

    A run breaks when a masked row is not positionally adjacent to the previous
    one, or when the time gap between them exceeds ``max_gap`` (a missing
    interval therefore terminates a run rather than silently bridging it).
    """
    idx = np.where(np.asarray(mask, dtype=bool))[0]
    if len(idx) == 0:
        return []
    t = pd.DatetimeIndex(ts)
    runs: list[tuple[int, int]] = []
    start = prev = int(idx[0])
    for i in idx[1:]:
        i = int(i)
        if i == prev + 1 and (t[i] - t[prev]) <= max_gap:
            prev = i
        else:
            runs.append((start, prev))
            start = prev = i
    runs.append((start, prev))
    return runs
