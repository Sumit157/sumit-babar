"""Read-only loaders for the dataset pack.

Nothing here ever writes: the checker opens the pack strictly for reading
(assignment requirement — the dataset must not be modified).
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from config import QCConfig
from src.model import Dataset, Station
from src.nmea import load_nmea

WEATHER_CHANNELS = (
    "temp_c", "rh_pct", "pressure_hpa", "wind_kmh",
    "wind_dir_deg", "rain_mm", "ghi_wm2",
)


def load_stations(path: Path, cfg: QCConfig) -> dict[str, Station]:
    df = pd.read_csv(path)
    required = {"station_id", "lat", "lon", "elevation_m"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"{path}: missing columns {sorted(missing)}")
    interval_col = "logger_interval_min" if "logger_interval_min" in df.columns else None
    stations: dict[str, Station] = {}
    for _, row in df.iterrows():
        sid = str(row["station_id"])
        interval = int(row[interval_col]) if interval_col else cfg.default_logger_interval_min
        installed = str(row["installed"]) if "installed" in df.columns else None
        stations[sid] = Station(
            station_id=sid,
            lat=float(row["lat"]),
            lon=float(row["lon"]),
            elevation_m=float(row["elevation_m"]),
            installed=installed,
            interval_min=interval,
        )
    if not stations:
        raise ValueError(f"{path}: no stations listed")
    return stations


def load_weather(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    if "timestamp_utc" not in df.columns:
        raise ValueError(f"{path}: missing timestamp_utc column")
    df["ts"] = pd.to_datetime(df["timestamp_utc"])
    # FILE order is preserved: the logger's receipt order is what the clock
    # boundary search needs (a backward jump interleaves once sorted).
    # correct_clocks() sorts into time order before any other detector runs.
    return df.drop(columns=["timestamp_utc"]).reset_index(drop=True)


def load_dataset(root: str | Path, cfg: QCConfig | None = None) -> Dataset:
    cfg = cfg or QCConfig()
    root = Path(root)
    stations_path = root / cfg.stations_file
    if not stations_path.exists():
        raise FileNotFoundError(f"station metadata not found: {stations_path}")
    stations = load_stations(stations_path, cfg)

    data_dir = root / cfg.data_dir
    weather: dict[str, pd.DataFrame] = {}
    for sid in stations:
        csv = data_dir / f"{sid}.csv"
        if not csv.exists():
            raise FileNotFoundError(f"weather file missing for {sid}: {csv}")
        weather[sid] = load_weather(csv)

    nmea: dict[str, pd.DataFrame] = {}
    gps_dir = root / cfg.gps_dir
    if gps_dir.is_dir():
        for sid in stations:
            nmea_file = gps_dir / f"{sid}.nmea"
            if nmea_file.exists():
                nmea[sid] = load_nmea(nmea_file)

    return Dataset(root=root, stations=stations, weather=weather, nmea=nmea)
