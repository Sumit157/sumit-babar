"""End-to-end check pipeline: load -> detect -> aggregate -> flags.csv rows.

Stage 2 section 4 order (fixed): GPS clock correction first and in memory,
then chronology (gaps, duplicates), then the value detectors with spike
claims consumed by bounds, then network, GPS and NMEA. The dataset files
are never opened for writing.
"""
from __future__ import annotations

from pathlib import Path

from config import QCConfig
from src.aggregate import aggregate
from src.bounds import find_bounds
from src.chronology import correct_clocks, find_duplicates, find_gaps
from src.gps_checks import find_gps
from src.io import load_dataset
from src.model import Dataset, FlagRow, LogicalFlag
from src.nmea_checks import find_nmea
from src.network import find_network
from src.rain import find_rain
from src.solar_checks import find_solar
from src.spikes import find_spikes
from src.stationarity import find_flatlines

# Detectors after the chronology stage, in fixed order. All receive the same
# ``claimed`` set: spikes (CHK-04) add their rows to it, bounds (CHK-02)
# consumes it so an impossible reading is reported exactly once.
_DETECTORS = (
    find_gaps,
    find_duplicates,
    find_spikes,
    find_bounds,
    find_flatlines,
    find_solar,
    find_rain,
    find_network,
    find_gps,
    find_nmea,
)


def collect_flags(ds: Dataset, cfg: QCConfig) -> list[LogicalFlag]:
    """Run every detector over an already-loaded dataset, in fixed order."""
    claimed: set = set()
    flags: list[LogicalFlag] = []
    # Clock correction sorts frames into time order — it must run first.
    flags += correct_clocks(ds, cfg, claimed)
    for fn in _DETECTORS:
        flags += fn(ds, cfg, claimed)
    return flags


def run_checks(root: str | Path, cfg: QCConfig | None = None) -> list[FlagRow]:
    """Load the pack read-only, run all detectors, return flags.csv rows."""
    cfg = cfg or QCConfig()
    ds = load_dataset(root, cfg)
    return aggregate(collect_flags(ds, cfg), cfg)
