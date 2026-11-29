"""CHK-01 — time base and chronology: clock correction, grid gaps, duplicates.

Pipeline order is fixed by Stage 2 section 4: the GPS-validated clock
correction runs *before* every other check, because raw S06 timestamps would
otherwise trigger false night-bright/day-dark and GHI-envelope flags. All
modifications happen in memory; the dataset files are never written.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from config import ISSUE_CLOCK, ISSUE_DUP, ISSUE_GAP, QCConfig
from src.model import Dataset, LogicalFlag
from src.nmea import clock_offsets
from src.step import detect_level_step


def _grid_ok(trial_ns: np.ndarray, interval_ns: int, tol_ns: int = 1_000_000) -> bool:
    """Strictly increasing, and every step an exact multiple of the interval."""
    diffs = np.diff(trial_ns)
    if not np.all(diffs > 0):
        return False
    rem = np.mod(diffs, interval_ns)
    return bool(np.all((rem <= tol_ns) | (rem >= interval_ns - tol_ns)))


def correct_clocks(ds: Dataset, cfg: QCConfig,
                   claimed: set) -> list[LogicalFlag]:
    """Detect a logger-vs-GPS offset step and correct timestamps in memory.

    Boundary search runs in FILE order (the logger's receipt order): a backward
    clock jump interleaves with earlier rows once sorted, so no single cut point
    exists in time order — while in file order the jump is exactly one anomaly.
    Frames are sorted into time order at the end for downstream detectors.
    """
    flags: list[LogicalFlag] = []
    for sid in list(ds.stations):
        df = ds.weather[sid]
        nmea = ds.nmea.get(sid)
        station = ds.stations[sid]
        interval_ns = int(station.interval_min * 60 * 1_000_000_000)

        if nmea is not None and not nmea.empty:
            for _ in range(cfg.clock_max_iterations):
                offs = clock_offsets(nmea)
                if len(offs) < 8:
                    break
                step = detect_level_step(
                    offs["logger_ts"], offs["offset_s"],
                    theta=cfg.clock_theta_s,
                    pre_window=cfg.clock_pre_window,
                    post_window=cfg.clock_post_window,
                    guard=cfg.clock_guard, sustain=cfg.clock_sustain,
                    sustain_frac=cfg.step_sustain_frac,
                )
                if step is None:
                    break
                correction = -step.magnitude

                good = np.abs(offs["offset_s"] - step.pre_median) <= cfg.clock_tolerance_s
                bad = np.abs(offs["offset_s"] - step.post_median) <= cfg.clock_tolerance_s
                if int(bad.sum()) < 4:
                    break

                # --- pin the boundary in file order -----------------------
                stamps = df["ts"].to_numpy(dtype="datetime64[ns]").astype("int64")
                diffs = np.diff(stamps)
                candidates = np.where(
                    (diffs <= 0) | (np.abs(diffs - interval_ns) > 1_000_000))[0] + 1
                boundary_idx: int | None = None
                last_good = offs.loc[good, "logger_ts"].max() if good.any() else pd.NaT
                first_bad = offs.loc[bad, "logger_ts"].min() if bad.any() else pd.NaT
                for idx in candidates:
                    trial = stamps.copy()
                    trial[idx:] += int(round(correction * 1_000_000_000))
                    if not _grid_ok(trial, interval_ns):
                        continue
                    if correction < 0 and pd.notna(last_good) and pd.notna(first_bad):
                        # Forward jump: raw stamps stay ordered, so the boundary
                        # must fall between the last good and first bad receipts.
                        raw = df["ts"].iloc[idx]
                        if not (last_good < raw <= first_bad):
                            continue
                    boundary_idx = int(idx)
                    break
                if boundary_idx is None:
                    break  # cannot pin a boundary safely -> leave data untouched

                boundary = df["ts"].iloc[boundary_idx] + pd.Timedelta(
                    seconds=correction)   # corrected stamp of the first affected row
                df.loc[df.index >= df.index[boundary_idx], "ts"] = \
                    df.loc[df.index >= df.index[boundary_idx], "ts"] + pd.Timedelta(
                        seconds=correction)
                # Align the NMEA receipt clock too (in memory): bad sentences get
                # the same correction so re-detection converges.
                bad_rows = offs.index[bad]
                nmea.loc[bad_rows, "logger_ts"] = nmea.loc[bad_rows, "logger_ts"] \
                    + pd.Timedelta(seconds=correction)

                flags.append(LogicalFlag(
                    station_id=sid, channel="timestamp", issue=ISSUE_CLOCK,
                    action="correct", windows=[(boundary, df["ts"].iloc[-1])],
                    note=(f"logger clock step {correction:+.0f} s vs GPS "
                          f"(offset {step.pre_median:+.1f} s -> {step.post_median:+.1f} s, "
                          f"{int(bad.sum())} fixes); timestamps from {boundary} onward "
                          f"corrected in memory, source files untouched"),
                    envelope_ok=False,
                ))
            # end for iterations

        # Time order for every downstream detector (stable: keeps file order
        # within equal stamps, so byte-identical duplicate copies stay paired).
        ds.weather[sid] = (df.sort_values("ts", kind="stable")
                           .reset_index(drop=True))
    return flags


def find_gaps(ds: Dataset, cfg: QCConfig, claimed: set) -> list[LogicalFlag]:
    """Missing intervals against the network time envelope (post-correction)."""
    flags: list[LogicalFlag] = []
    all_starts, all_ends = [], []
    for sid, df in ds.weather.items():
        if len(df):
            all_starts.append(df["ts"].iloc[0])
            all_ends.append(df["ts"].iloc[-1])
    if not all_starts:
        return flags
    network_start = min(all_starts)
    network_end = max(all_ends)

    for sid, df in ds.weather.items():
        if len(df) < 2:
            continue
        station = ds.stations[sid]
        freq = pd.Timedelta(minutes=station.interval_min)
        start = df["ts"].iloc[0]
        # A station installed later legitimately starts later.
        if station.installed:
            try:
                installed = pd.Timestamp(station.installed)
                start = max(start, installed)
            except ValueError:
                pass
        expected = pd.date_range(start, network_end, freq=freq)
        present = pd.DatetimeIndex(df["ts"])
        missing = expected.difference(present)
        if len(missing) == 0:
            continue
        # Contiguous runs of missing stamps.
        gaps: list[list[pd.Timestamp]] = [[missing[0]]]
        for t in missing[1:]:
            if t - gaps[-1][-1] <= freq:
                gaps[-1].append(t)
            else:
                gaps.append([t])
        for run in gaps:
            if len(run) < cfg.gap_min_intervals:
                continue
            first, last = run[0], run[-1]
            note = (f"{len(run)} intervals missing "
                    f"({first} -> {last}, {len(run) * station.interval_min} min)")
            nmea = ds.nmea.get(sid)
            if nmea is not None and len(nmea):
                in_gap = nmea[(nmea["logger_ts"] >= first - freq) &
                              (nmea["logger_ts"] <= last + freq)]
                if len(in_gap) == 0:
                    note += "; GPS also silent over the same window"
            flags.append(LogicalFlag(
                station_id=sid, channel="all", issue=ISSUE_GAP,
                action="exclude", windows=[(first, last)], note=note,
                envelope_ok=False,
            ))
    return flags


def find_duplicates(ds: Dataset, cfg: QCConfig, claimed: set) -> list[LogicalFlag]:
    """Duplicate timestamps AFTER clock correction.

    Byte-identical copies are redundant (keep-first); the flag wording makes
    clear the observations themselves stay valid (Stage 2 final review, point 2).
    """
    flags: list[LogicalFlag] = []
    for sid, df in ds.weather.items():
        dup_mask = df["ts"].duplicated(keep="first")
        if not dup_mask.any():
            continue
        value_cols = [c for c in df.columns if c not in ("ts",)]
        dup_stamps = df.loc[dup_mask, "ts"]
        # Classify each duplicated stamp: identical copies vs conflicting values.
        identical_stamps, conflicting_stamps = [], []
        for t, group in df[df["ts"].duplicated(keep=False)].groupby("ts", sort=True):
            values = group[value_cols]
            if values.drop_duplicates().shape[0] == 1:
                identical_stamps.append(t)
            else:
                conflicting_stamps.append(t)

        # One window per contiguous run of duplicated stamps.
        stamps = pd.DatetimeIndex(sorted(set(dup_stamps)))
        runs: list[list[pd.Timestamp]] = [[stamps[0]]]
        freq = pd.Timedelta(minutes=ds.stations[sid].interval_min)
        for t in stamps[1:]:
            if t - runs[-1][-1] <= freq:
                runs[-1].append(t)
            else:
                runs.append([t])

        for run in runs:
            n = len(run)
            if identical_stamps and not conflicting_stamps:
                note = (f"{n} redundant byte-identical duplicate copies removed "
                        f"(keep-first); all {n} observations of this window remain "
                        f"valid, one copy each - no valid observation excluded")
            elif conflicting_stamps and not identical_stamps:
                note = (f"{n} timestamps carry conflicting duplicate rows; "
                        f"first copy retained, {n} extra rows excluded")
            else:
                note = (f"{n} duplicated timestamps ({len(identical_stamps)} "
                        f"identical, {len(conflicting_stamps)} conflicting); "
                        f"first copy retained")
            flags.append(LogicalFlag(
                station_id=sid, channel="all", issue=ISSUE_DUP,
                action="exclude", windows=[(run[0], run[-1])],
                rows=list(run), note=note, envelope_ok=True,
            ))
    return flags
