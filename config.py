"""Central configuration for the Aeron data-quality checker.

Stage 2 strategy section 6: detection logic contains **no station IDs, dates or
numeric limits** — every threshold lives in this dataclass and can be overridden
with a JSON file passed via ``--config``. Defaults are the values calibrated on
the supplied pack during Stage 2 (read-only scripts calibrate*.py / recon*.py);
each group cites its evidence.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Issue identifiers (stable strings used in flags.csv "issue" column)
# ---------------------------------------------------------------------------

ISSUE_CLOCK = "clock_offset"
ISSUE_GAP = "missing_intervals"
ISSUE_DUP = "duplicate_rows"
ISSUE_SPIKE = "spike"
ISSUE_BOUNDS = "bounds_violation"
ISSUE_FLATLINE = "flatline"
ISSUE_NIGHT_BRIGHT = "night_bright"
ISSUE_DAY_DARK = "day_dark"
ISSUE_ENVELOPE = "ghi_envelope"
ISSUE_RAIN_BURST = "rain_burst"
ISSUE_RAIN_ZERO = "rain_zero_run"
ISSUE_P_STEP = "pressure_step"
ISSUE_P_EXCURSION = "pressure_excursion"
ISSUE_WIND_STEP = "wind_scale_step"
ISSUE_GPS = "gps_position"
ISSUE_NMEA = "nmea_checksum"

VALID_ACTIONS = ("exclude", "correct", "keep")
FLAG_COLUMNS = ["station_id", "channel", "start_utc", "end_utc", "issue", "action", "note"]

# Issues whose affected rows sit inside larger envelopes: aggregation may fold
# <= aggregate_max_windows disjoint windows into ONE row whose note enumerates
# the exact affected timestamps (unambiguous representation); more windows are
# emitted as one flag row per contiguous faulty window (Stage 2 final review, point 1).
ENVELOPE_OK_ISSUES = {
    ISSUE_SPIKE, ISSUE_BOUNDS, ISSUE_FLATLINE, ISSUE_NIGHT_BRIGHT,
    ISSUE_DAY_DARK, ISSUE_ENVELOPE, ISSUE_RAIN_BURST, ISSUE_DUP,
}


@dataclass
class QCConfig:
    # ---- dataset layout -------------------------------------------------
    data_dir: str = "data"
    gps_dir: str = "gps"
    stations_file: str = "stations.csv"
    default_logger_interval_min: int = 10

    # ---- CHK-01 time base & chronology ----------------------------------
    # A change in logger-vs-GPS offset larger than this is a clock jump
    # (normal jitter is ~1-2 s; observed jump was exactly 21600 s).
    clock_theta_s: float = 60.0
    clock_pre_window: str = "48h"      # baseline window before a candidate jump
    clock_post_window: str = "48h"     # confirmation window after it
    clock_guard: str = "6h"            # gap around the candidate boundary
    clock_sustain: str = "6h"          # new offset must persist this long
    clock_max_iterations: int = 5      # multiple jumps handled iteratively
    clock_tolerance_s: float = 10.0    # |logger + correction - GPS| must be below this
    # Grid: a gap longer than this many intervals is flagged.
    gap_min_intervals: int = 3

    # ---- CHK-02 physical bounds (calibrate.py C11) ----------------------
    bounds: dict[str, tuple[float, float]] = field(default_factory=lambda: {
        "temp_c": (-60.0, 60.0),
        "rh_pct": (0.0, 100.0),
        "pressure_hpa": (300.0, 1100.0),
        "wind_kmh": (0.0, 200.0),
        "wind_dir_deg": (0.0, 360.0),
        "rain_mm": (0.0, 50.0),
        "ghi_wm2": (0.0, 1400.0),
    })

    # ---- CHK-03 stationarity (flatlines + contextual guards) ------------
    flatline_min_rows: int = 36                 # 6 h at 10-min logging
    flatline_channels: tuple[str, ...] = (
        "temp_c", "pressure_hpa", "wind_kmh", "wind_dir_deg", "ghi_wm2",
    )
    # Guard C: a run only flags when the peer median actually varied during it.
    flatline_peer_std_min: dict[str, float] = field(default_factory=lambda: {
        "temp_c": 1.0, "pressure_hpa": 0.75, "wind_kmh": 1.5,
        "wind_dir_deg": 30.0, "ghi_wm2": 5.0,
    })
    # Guard A: all-zero GHI runs are only suspicious above this elevation
    # (nightly zeros are genuine; daytime zeros are CHK-05's day-dark job).
    flatline_ghi_skip_below_el_deg: float = 10.0
    # ---- CHK-04 local outliers (rolling-median spikes) ------------------
    spike_window: int = 13                      # +/-65 min at 10-min cadence
    spike_min_periods: int = 5
    spike_channels: tuple[str, ...] = (
        "temp_c", "pressure_hpa", "rh_pct", "wind_kmh", "ghi_wm2",
    )
    spike_dev: dict[str, float] = field(default_factory=lambda: {
        "temp_c": 8.0, "pressure_hpa": 4.0, "rh_pct": 20.0,
        "wind_kmh": 25.0, "ghi_wm2": 400.0,
    })
    # A spike is excluded (not kept) when it also exceeds the hard bounds OR
    # deviates from the peer median by more than this (gross deviation).
    spike_gross_dev: dict[str, float] = field(default_factory=lambda: {
        "temp_c": 20.0, "pressure_hpa": 10.0, "rh_pct": 30.0,
        "wind_kmh": 50.0, "ghi_wm2": 600.0,
    })

    # ---- CHK-05 solar consistency ---------------------------------------
    solar_constant: float = 1361.0              # W/m2 at top of atmosphere
    solar_night_el_deg: float = -6.0            # civil twilight boundary
    solar_night_bright_ghi: float = 20.0
    solar_day_el_deg: float = 10.0
    solar_day_dark_min_rows: int = 12           # >= 2 h of daytime zeros
    solar_envelope_k: float = 1.5               # ghi <= k * 1361 * sin(el)
    # The envelope is only meaningful when the sun is well up: near the horizon
    # sin(el) -> 0 and normal diffuse light exceeds any multiple of it
    # (calibrate2 D: ratios measured on day rows, el > 15 deg).
    solar_envelope_min_el_deg: float = 15.0

    # ---- CHK-06 rain-gauge integrity ------------------------------------
    rain_zero_min_rows: int = 36                # 6 h of 0.0 readings
    rain_corroboration_peers: int = 2           # D7: two-peer rule
    rain_corroboration_mm: float = 5.0          # each peer must accumulate >= this
    # D7's two-peer rule plus a physical safeguard: the rain must have been
    # network-wide (every peer over the threshold) — a lone dry neighbour is
    # normal spatial intermittency, a wholly wet neighbourhood is not.
    rain_corroboration_peer_frac: float = 1.0
    rain_burst_mm: float = 5.0                  # per-interval burst threshold
    rain_burst_peer_max_mm: float = 1.0          # peers must be ~dry (C9: <1 mm)
    rain_burst_release_window: str = "24h"      # burst after a zero-run => release

    # ---- CHK-07 network consistency -------------------------------------
    sea_level_exp_factor: float = 0.00012       # hypsometric adjustment
    step_pre_window: str = "12h"
    step_post_window: str = "12h"
    step_guard: str = "0h"
    step_theta_hpa: float = 4.0
    step_sustain: str = "6h"
    step_sustain_frac: float = 0.9
    # The new level must still hold after this window: instrument changes are
    # permanent, transient dips recover (kills single-day wander candidates).
    step_hold_window: str = "7D"
    # Corroboration for a "correct": post-step variability must not blow up
    # (a pure offset keeps the spread, a scale/sensor change does not).
    step_post_std_ratio_max: float = 2.0
    # A level step must be sharp: largest single-interval change near the
    # boundary vs the step magnitude (slow wanderers ramp; swaps jump).
    step_sharp_window: int = 2                  # intervals either side of boundary
    pressure_step_sharp_frac_min: float = 0.5
    wind_step_sharp_frac_min: float = 0.5
    # Excursion = transient deviation of a station that normally tracks the
    # network: daily-median deviation from the station's own baseline above
    # BOTH an absolute floor (D2: 1 hPa) and a multiple of the station's own
    # deviation band (exceptional for THIS station — a chronically offset or
    # noisy station is never an excursion; network-relative deviation alone
    # is not evidence), sustained across consecutive days.
    pressure_excursion_agg: str = "1D"          # daily median granularity
    pressure_excursion_hpa: float = 1.0          # keep+note threshold (D2)
    pressure_excursion_sustain: str = "24h"      # span between crossing days
    pressure_excursion_baseline: str = "7D"      # rolling median of daily series
    pressure_excursion_baseline_min_span: str = "1D"  # edge points need this much
    pressure_excursion_band_pct: float = 90.0    # percentile of |residual|
    pressure_excursion_band_k: float = 2.3       # crossings beyond k x band
    wind_step_pre_window: str = "7D"
    wind_step_post_window: str = "7D"
    wind_step_guard: str = "6h"
    wind_step_sustain: str = "6h"
    wind_step_factor: float = 2.5               # ratio must change by this factor
    wind_peer_floor_kmh: float = 0.5            # divide-by-zero guard
    wind_dir_agreement_max_deg: float = 45.0    # direction unchanged => speed-only

    # ---- CHK-08 GPS integrity -------------------------------------------
    gps_max_dist_km: float = 1.0                # metadata vs recorded position
    gps_copy_max_dist_m: float = 100.0          # two stations closer than this

    # ---- CHK-09 NMEA integrity ------------------------------------------
    # (checksum method is fixed by the assignment: XOR between '$' and '*')

    # ---- aggregation / output -------------------------------------------
    aggregate_max_windows: int = 8              # <=8 disjoint windows => one row
    note_enumeration_cap: int = 20              # timestamps listed in a note

    # ------------------------------------------------------------------
    def replace(self, **overrides: Any) -> "QCConfig":
        known = {f.name for f in fields(self)}
        unknown = set(overrides) - known
        if unknown:
            raise ValueError(f"unknown config keys: {sorted(unknown)}")
        merged: dict[str, Any] = {}
        for f in fields(self):
            value = getattr(self, f.name)
            if f.name in overrides:
                new = overrides[f.name]
                # Dict thresholds merge key-by-key so partial overrides keep
                # the remaining channel defaults.
                if isinstance(value, dict) and isinstance(new, dict):
                    new = {**value, **new}
                merged[f.name] = new
            else:
                merged[f.name] = value
        return QCConfig(**merged)

    @classmethod
    def from_json(cls, path: str | Path) -> "QCConfig":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("config file must contain a JSON object")
        return cls().replace(**data)

    def to_json(self, path: str | Path) -> None:
        Path(path).write_text(json.dumps(self.__dict__, indent=2, default=list), encoding="utf-8")
