"""Shared data containers for the checker."""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd


@dataclass
class Station:
    station_id: str
    lat: float
    lon: float
    elevation_m: float
    installed: str | None
    interval_min: int


@dataclass
class Dataset:
    """Read-only view of the pack: metadata, weather frames, NMEA sentences."""

    root: object
    stations: dict[str, Station]
    weather: dict[str, pd.DataFrame]        # station_id -> frame (ts + channels)
    nmea: dict[str, pd.DataFrame]           # station_id -> parsed sentences

    def peers(self, station_id: str) -> list[str]:
        return [s for s in self.stations if s != station_id]


@dataclass
class LogicalFlag:
    """A detector's finding, before aggregation into flags.csv rows."""

    station_id: str
    channel: str
    issue: str
    action: str                            # "exclude" | "correct" | "keep"
    windows: list[tuple[pd.Timestamp, pd.Timestamp]]
    note: str = ""
    rows: list[pd.Timestamp] = field(default_factory=list)   # affected timestamps
    envelope_ok: bool = True               # may be folded into an envelope row

    def __post_init__(self) -> None:
        from config import VALID_ACTIONS
        if self.action not in VALID_ACTIONS:
            raise ValueError(f"invalid action {self.action!r}")


@dataclass
class FlagRow:
    """One row of flags.csv."""

    station_id: str
    channel: str
    start_utc: str
    end_utc: str
    issue: str
    action: str
    note: str

    def as_dict(self) -> dict[str, str]:
        from config import FLAG_COLUMNS
        d = self.__dict__.copy()
        return {k: str(d[k]) for k in FLAG_COLUMNS}
