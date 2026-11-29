"""CHK-07 — network consistency.

* pressure_step — a sustained level step in sea-level pressure against the peer
  median, corroborated as a *pure offset* (variability unchanged) before any
  ``correct`` action is taken (governing principle: network-relative evidence
  alone never justifies exclude/correct).
* pressure_excursion — a shorter deviation from the network that lacks the
  step signature: reported as ``keep`` with an investigation note (D2).
* wind_scale_step — the wind-speed ratio vs peers steps by a factor while the
  direction still tracks the network: a speed-only scale change, i.e. an
  anemometer swap (S07 evidence).
Temperature vs the network is deliberately NOT a detector here (D6: contextual
evidence only).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from config import (ISSUE_P_EXCURSION, ISSUE_P_STEP, ISSUE_WIND_STEP,
                    QCConfig)
from src.model import Dataset, LogicalFlag
from src.peers import channel_series, peer_median_of
from src.runs import contiguous_runs
from src.step import detect_level_step


def _circular_diff(a, b) -> np.ndarray:
    """Signed shortest angular difference, degrees."""
    return (np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
            + 180.0) % 360.0 - 180.0


def _pressure(ds: Dataset, cfg: QCConfig, sid: str,
              flags: list[LogicalFlag]) -> None:
    df = ds.weather[sid]
    if "pressure_hpa" not in df.columns:
        return
    station = ds.stations[sid]
    ts = pd.DatetimeIndex(df["ts"])
    max_gap = pd.Timedelta(minutes=int(station.interval_min * 1.5))

    # Sea-level adjustment uses each station's own elevation, so peers at
    # different altitudes become comparable.
    slp_map = {
        o: channel_series(odf, "pressure_hpa") * float(np.exp(
            cfg.sea_level_exp_factor * ds.stations[o].elevation_m))
        for o, odf in ds.weather.items() if "pressure_hpa" in odf.columns
    }
    own = slp_map[sid]
    dev = own - peer_median_of(slp_map, sid, ts)
    dev_c = dev.copy()

    step = detect_level_step(
        ts, dev.to_numpy(), theta=cfg.step_theta_hpa,
        pre_window=cfg.step_pre_window, post_window=cfg.step_post_window,
        guard=cfg.step_guard, sustain=cfg.step_sustain,
        sustain_frac=cfg.step_sustain_frac,
        require_full_history=True,
        require_full_sustain=True,
        sharp_frac_min=cfg.pressure_step_sharp_frac_min,
        sharp_window=cfg.step_sharp_window,
        hold_window=cfg.step_hold_window,
    )
    if step is not None:
        i = step.index
        pre_m = (ts >= ts[i] - pd.Timedelta(cfg.step_pre_window)) & (ts < ts[i])
        post_m = (ts >= ts[i]) & (ts <= ts[i] + pd.Timedelta(cfg.step_post_window))
        std_pre = float(dev[pre_m].std())
        std_post = float(dev[post_m].std())
        pure = (np.isfinite(std_pre) and std_pre > 0
                and std_post <= cfg.step_post_std_ratio_max * std_pre)
        if pure:
            correction = float(step.post_median)
            dev_c.iloc[i:] = dev_c.iloc[i:] - correction
            flags.append(LogicalFlag(
                station_id=sid, channel="pressure_hpa", issue=ISSUE_P_STEP,
                action="correct", windows=[(ts[i], ts[-1])],
                note=(f"sea-level pressure vs peer median stepped "
                      f"{step.magnitude:+.1f} hPa at {ts[i]} (deviation "
                      f"{step.pre_median:+.2f} -> {step.post_median:+.2f} hPa, "
                      f"variability unchanged std {std_pre:.2f} -> "
                      f"{std_post:.2f} hPa): sustained pure offset; "
                      f"{correction:+.1f} hPa removed from rows >= {ts[i]} in "
                      f"memory, source files untouched"),
            ))
        else:
            flags.append(LogicalFlag(
                station_id=sid, channel="pressure_hpa", issue=ISSUE_P_STEP,
                action="keep", windows=[(ts[i], ts[-1])],
                note=(f"sea-level pressure vs peer median stepped "
                      f"{step.magnitude:+.1f} hPa at {ts[i]}, but variability "
                      f"also changed (std {std_pre:.2f} -> {std_post:.2f} hPa): "
                      f"no pure-offset corroboration, retained for review"),
            ))

    # --- excursion on the (possibly step-corrected) deviation --------------
    # An excursion is a *transient* departure of a station that normally
    # tracks the network. Evaluated on the aggregated (daily-median) series
    # so single-day weather wobble cannot masquerade as an excursion: the
    # deviation from the station's own rolling baseline must exceed both an
    # absolute floor (D2: 1 hPa) and a multiple of the station's own
    # deviation band (exceptional for THIS station — a chronically offset or
    # noisy station never qualifies; network-relative deviation alone is not
    # evidence), and the crossings must persist across consecutive days.
    agg = pd.Timedelta(cfg.pressure_excursion_agg)
    daily = pd.Series(dev_c.to_numpy(), index=ts).resample(
        cfg.pressure_excursion_agg).median()
    span_ns = int(pd.Timedelta(cfg.pressure_excursion_baseline_min_span).value)
    agg_ns = int(agg.value)
    min_rows = max(3, span_ns // agg_ns) if agg_ns > 0 else 3
    base = daily.rolling(cfg.pressure_excursion_baseline, center=True,
                         min_periods=min_rows).median()
    resid = (daily - base).dropna()
    if len(resid) < min_rows:
        return
    band = float(np.percentile(np.abs(resid.to_numpy()),
                               cfg.pressure_excursion_band_pct))
    limit = max(cfg.pressure_excursion_hpa,
                cfg.pressure_excursion_band_k * band)
    bad = (resid.abs() > limit).to_numpy()
    for a, b in contiguous_runs(bad, resid.index, agg):
        if resid.index[b] - resid.index[a] < pd.Timedelta(
                cfg.pressure_excursion_sustain):
            continue        # one isolated day: not sustained
        day0 = resid.index[a].normalize()
        day_end = (resid.index[b] + agg).normalize()
        rows = ts[(ts >= day0) & (ts < day_end)]
        if not len(rows):
            continue
        flags.append(LogicalFlag(
            station_id=sid, channel="pressure_hpa",
            issue=ISSUE_P_EXCURSION, action="keep",
            windows=[(rows[0], rows[-1])], rows=list(rows),
            note=(f"sea-level pressure deviates "
                  f"{float(resid.iloc[a : b + 1].median()):+.1f} hPa from the "
                  f"peer median on the daily median for {b - a + 1} consecutive "
                  f"day(s) ({day0.date()} -> {(resid.index[b]).date()}), beyond "
                  f"the {cfg.pressure_excursion_hpa:g} hPa floor and "
                  f"{cfg.pressure_excursion_band_k:g}x the station's own "
                  f"{cfg.pressure_excursion_band_pct:g}th-percentile band "
                  f"({band:.2f} hPa) — transient departure of a "
                  f"normally-conforming station, no documented cause, "
                  f"retained for investigation, no automatic correction"),
        ))


def _wind(ds: Dataset, cfg: QCConfig, sid: str,
          flags: list[LogicalFlag]) -> None:
    df = ds.weather[sid]
    if "wind_kmh" not in df.columns:
        return
    station = ds.stations[sid]
    ts = pd.DatetimeIndex(df["ts"])

    own = channel_series(df, "wind_kmh")
    peers = {
        o: channel_series(odf, "wind_kmh")
        for o, odf in ds.weather.items()
        if o != sid and "wind_kmh" in odf.columns
    }
    if not peers:
        return
    peer_wind = peer_median_of(peers, sid, ts)
    ratio = own / peer_wind.clip(lower=cfg.wind_peer_floor_kmh)
    with np.errstate(divide="ignore", invalid="ignore"):
        logr = np.log(ratio.to_numpy(dtype=float))
    logr = np.where(np.isfinite(logr), logr, np.nan)

    step = detect_level_step(
        ts, logr, theta=float(np.log(cfg.wind_step_factor)),
        pre_window=cfg.wind_step_pre_window,
        post_window=cfg.wind_step_post_window,
        guard=cfg.wind_step_guard, sustain=cfg.wind_step_sustain,
        sustain_frac=cfg.step_sustain_frac,
        require_full_history=True,
        require_full_sustain=True,
        sharp_frac_min=cfg.wind_step_sharp_frac_min,
        sharp_window=cfg.step_sharp_window,
        hold_window=cfg.step_hold_window,
    )
    if step is None:
        return
    i = step.index
    factor = float(np.exp(step.magnitude))

    # Corroboration: does the direction still track the network afterwards?
    # Measured as change in the station's direction offset vs the peers
    # (speed-only change = instrument scale; direction degraded too = a
    # different fault that needs its own evidence).
    agree_before = agree_after = np.nan
    if "wind_dir_deg" in df.columns:
        def _agree(mask) -> float:
            if not mask.any():
                return np.nan
            own_dir = channel_series(df, "wind_dir_deg").to_numpy()[mask]
            window_ts = ts[mask]
            per_peer = []
            for other, odf in ds.weather.items():
                if other == sid or "wind_dir_deg" not in odf.columns:
                    continue
                od = channel_series(odf, "wind_dir_deg")
                od = od[~od.index.duplicated(keep="first")].reindex(window_ts)
                d = np.abs(_circular_diff(own_dir, od.to_numpy()))
                if np.isfinite(d).any():
                    per_peer.append(float(np.nanmedian(d)))
            return float(np.median(per_peer)) if per_peer else np.nan

        post_w = pd.Timedelta(cfg.wind_step_post_window)
        agree_before = _agree((ts >= ts[i] - post_w) & (ts < ts[i]))
        agree_after = _agree((ts >= ts[i]) & (ts <= ts[i] + post_w))

    direction_ok = (np.isfinite(agree_before) and np.isfinite(agree_after)
                    and agree_after <= agree_before
                    + cfg.wind_dir_agreement_max_deg)
    if direction_ok:
        action = "exclude"
        note = (f"wind speed ratio vs peer median changed by a factor of "
                f"{factor:.2f} ({np.exp(step.pre_median):.2f} -> "
                f"{np.exp(step.post_median):.2f}) at {ts[i]}, sustained over "
                f"{cfg.wind_step_sustain} while direction agreement with the "
                f"network is unchanged ({agree_before:.0f} -> {agree_after:.0f} "
                f"deg): speed-only scale change consistent with an anemometer "
                f"swap; rows from {ts[i]} onward excluded")
    else:
        action = "keep"
        note = (f"wind speed ratio vs peer median changed by a factor of "
                f"{factor:.2f} at {ts[i]}, and direction agreement with the "
                f"network changed {agree_before:.0f} -> {agree_after:.0f} deg — "
                f"network-relative evidence only, no independent "
                f"corroboration, retained for review")
    flags.append(LogicalFlag(
        station_id=sid, channel="wind_kmh", issue=ISSUE_WIND_STEP,
        action=action, windows=[(ts[i], ts[-1])], note=note,
    ))


def find_network(ds: Dataset, cfg: QCConfig, claimed: set) -> list[LogicalFlag]:
    flags: list[LogicalFlag] = []
    for sid in list(ds.stations):
        _pressure(ds, cfg, sid, flags)
        _wind(ds, cfg, sid, flags)
    return flags
