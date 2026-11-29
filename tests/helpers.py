"""Synthetic dataset factory and fault-injection helpers for the test suite.

The synthetic pack mirrors the real one (layout, columns, cadence, NMEA
format) but uses station IDs and dates that appear nowhere in the assignment —
which is also what proves the checker generalises (no hardcoded IDs/dates).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from src.solar import solar_elevation

START = pd.Timestamp("2024-06-01 00:00:00")
DAYS = 7
INTERVAL_MIN = 10

DEFAULT_STATIONS = [
    ("K1", 40.10, -105.20, 1600),
    ("K2", 39.95, -105.05, 1750),
    ("K3", 40.25, -105.35, 1850),
    ("K4", 39.80, -104.90, 1950),
]

CHANNELS = [
    "temp_c", "rh_pct", "pressure_hpa", "wind_kmh",
    "wind_dir_deg", "rain_mm", "ghi_wm2",
]


# ---------------------------------------------------------------------------
# NMEA construction
# ---------------------------------------------------------------------------

def _dm(value: float, is_lat: bool) -> tuple[str, str]:
    hemi = ("N" if value >= 0 else "S") if is_lat else ("E" if value >= 0 else "W")
    v = abs(value)
    deg = int(v)
    minutes = (v - deg) * 60
    fmt = f"{deg:02d}{minutes:07.4f}" if is_lat else f"{deg:03d}{minutes:07.4f}"
    return fmt, hemi


def make_rmc(gps_ts: pd.Timestamp, lat: float, lon: float, status: str = "A") -> str:
    lat_s, ns = _dm(lat, True)
    lon_s, ew = _dm(lon, False)
    body = (f"GPRMC,{gps_ts:%H%M%S}.00,{status},{lat_s},{ns},{lon_s},{ew},"
            f"0.0,0.0,{gps_ts:%d%m%y},,,A")
    cs = 0
    for ch in body:
        cs ^= ord(ch)
    return f"${body}*{cs:02X}"


def make_gga(gps_ts: pd.Timestamp, lat: float, lon: float) -> str:
    lat_s, ns = _dm(lat, True)
    lon_s, ew = _dm(lon, False)
    body = f"GPGGA,{gps_ts:%H%M%S}.00,{lat_s},{ns},{lon_s},{ew},1,11,1.0,1600.0,M,-17.0,M,,"
    cs = 0
    for ch in body:
        cs ^= ord(ch)
    return f"${body}*{cs:02X}"


def _nmea_lines(lat: float, lon: float, days: int = DAYS,
                start: pd.Timestamp = START) -> list[str]:
    lines = []
    fixes = pd.date_range(start, periods=days * 24, freq="h")
    for fix in fixes:
        logger_ts = fix + pd.Timedelta(seconds=0.9)   # receipt latency
        lines.append(f"{logger_ts},{make_rmc(fix, lat, lon)}")
        if fix.hour % 6 == 3:                          # periodic GGA for parse coverage
            lines.append(f"{logger_ts},{make_gga(fix, lat, lon)}")
    return lines


# ---------------------------------------------------------------------------
# Weather construction
# ---------------------------------------------------------------------------

def _weather(lat: float, lon: float, elev: float, days: int,
             start: pd.Timestamp, rng: np.random.Generator) -> pd.DataFrame:
    ts = pd.date_range(start, periods=days * 24 * 6, freq="10min")
    n = len(ts)
    el = solar_elevation(ts, lat, lon)
    hour = ts.hour.to_numpy() + ts.minute.to_numpy() / 60.0
    daily = np.sin(2 * np.pi * (hour - 9.0) / 24.0)
    daily2 = np.sin(2 * np.pi * (hour - 15.0) / 24.0)

    temp = 13.0 + 8.0 * daily + rng.normal(0, 0.4, n)
    rh = np.clip(58.0 - 14.0 * daily2 + rng.normal(0, 2.0, n), 20, 95)
    p0 = 1013.25 * np.exp(-0.00012 * elev)
    pres = p0 + 2.5 * np.sin(2 * np.pi * (hour - 4.0) / 24.0) + rng.normal(0, 0.3, n)
    wind = np.clip(7.0 + 3.0 * np.sin(2 * np.pi * (hour - 14.0) / 24.0)
                   + rng.normal(0, 1.2, n), 0.5, None)
    wdir = (200.0 + 40.0 * np.sin(2 * np.pi * (hour - 16.0) / 24.0)
            + rng.normal(0, 12.0, n)) % 360.0
    rain = np.zeros(n)
    clear = np.where(el > 0, 1361.0 * np.sin(np.radians(np.clip(el, 0, None))) * 0.7, 0.0)
    ghi = np.clip(clear + rng.normal(0, 4.0, n), 0, None)

    df = pd.DataFrame({
        "timestamp_utc": ts.strftime("%Y-%m-%d %H:%M"),
        "temp_c": np.round(temp, 1),
        "rh_pct": np.round(rh, 1),
        "pressure_hpa": np.round(pres, 1),
        "wind_kmh": np.round(wind, 1),
        "wind_dir_deg": np.rint(wdir) % 360,
        "rain_mm": np.round(rain, 1),
        "ghi_wm2": np.rint(ghi).astype(int),
        "_ts": ts,
    })
    return df


# ---------------------------------------------------------------------------
# Builder
# ---------------------------------------------------------------------------

def build_dataset(root: str | Path,
                  stations=DEFAULT_STATIONS,
                  days: int = DAYS,
                  start: pd.Timestamp = START,
                  seed: int = 7) -> Path:
    root = Path(root)
    (root / "data").mkdir(parents=True, exist_ok=True)
    (root / "gps").mkdir(parents=True, exist_ok=True)

    meta = pd.DataFrame(stations, columns=["station_id", "lat", "lon", "elevation_m"])
    meta["installed"] = "2022-01-01"
    meta["logger_interval_min"] = INTERVAL_MIN
    meta.to_csv(root / "stations.csv", index=False)

    for i, (sid, lat, lon, elev) in enumerate(stations):
        rng = np.random.default_rng(seed + i)
        df = _weather(lat, lon, elev, days, start, rng)
        out = df.drop(columns=["_ts"])
        out.to_csv(root / "data" / f"{sid}.csv", index=False)
        (root / "gps" / f"{sid}.nmea").write_text(
            "\n".join(_nmea_lines(lat, lon, days, start)) + "\n", encoding="utf-8")
    return root


# ---------------------------------------------------------------------------
# Fault injection
# ---------------------------------------------------------------------------

def read_weather(root: str | Path, sid: str) -> pd.DataFrame:
    df = pd.read_csv(Path(root) / "data" / f"{sid}.csv")
    df["ts"] = pd.to_datetime(df["timestamp_utc"])
    return df


def write_weather(root: str | Path, sid: str, df: pd.DataFrame) -> None:
    out = df.copy()
    out["timestamp_utc"] = out["ts"].dt.strftime("%Y-%m-%d %H:%M")
    cols = ["timestamp_utc"] + [c for c in CHANNELS if c in out.columns]
    out[cols].to_csv(Path(root) / "data" / f"{sid}.csv", index=False)


def shift_clock(root: str | Path, sid: str, from_ts: pd.Timestamp,
                delta: pd.Timedelta, shift_nmea: bool = True) -> None:
    """Move the station's clock (weather + NMEA receipt times) from from_ts on."""
    df = read_weather(root, sid)
    mask = df["ts"] >= from_ts
    df.loc[mask, "ts"] = df.loc[mask, "ts"] + delta
    write_weather(root, sid, df)
    if shift_nmea:
        path = Path(root) / "gps" / f"{sid}.nmea"
        lines = path.read_text(encoding="utf-8").splitlines()
        out = []
        for line in lines:
            ts_raw, sentence = line.split(",", 1)
            t = pd.Timestamp(ts_raw)
            if t >= from_ts:            # the clock jumps at from_ts, receipts
                t = t + delta           # before it are still on the old clock
            out.append(f"{t},{sentence}")
        path.write_text("\n".join(out) + "\n", encoding="utf-8")


def set_values(root: str | Path, sid: str, channel: str,
               mapping: dict[pd.Timestamp, float]) -> None:
    df = read_weather(root, sid)
    for ts, value in mapping.items():
        idx = df.index[df["ts"] == ts]
        if len(idx) != 1:
            raise KeyError(f"{sid}: timestamp {ts} not found exactly once")
        df.loc[idx[0], channel] = value
    write_weather(root, sid, df)


def set_constant_run(root: str | Path, sid: str, channel: str,
                     start: pd.Timestamp, rows: int, value: float) -> None:
    df = read_weather(root, sid)
    mask = (df["ts"] >= start) & (df["ts"] < start + pd.Timedelta(minutes=10 * rows))
    assert int(mask.sum()) == rows, "run window does not align with the grid"
    df.loc[mask, channel] = value
    write_weather(root, sid, df)


def drop_rows(root: str | Path, sid: str, timestamps) -> None:
    df = read_weather(root, sid)
    df = df[~df["ts"].isin(pd.DatetimeIndex(timestamps))]
    write_weather(root, sid, df)


def duplicate_rows(root: str | Path, sid: str, timestamps) -> None:
    df = read_weather(root, sid)
    copies = df[df["ts"].isin(pd.DatetimeIndex(timestamps))].copy()
    if len(copies) != len(set(pd.DatetimeIndex(timestamps))):
        raise KeyError("some timestamps to duplicate were not found")
    merged = pd.concat([df, copies], ignore_index=True)
    merged = merged.sort_values("ts", kind="stable").reset_index(drop=True)
    write_weather(root, sid, merged)


def corrupt_checksums(root: str | Path, sid: str, n: int) -> int:
    """Flip the checksum hex of the first n GPS lines; returns lines changed."""
    path = Path(root) / "gps" / f"{sid}.nmea"
    lines = path.read_text(encoding="utf-8").splitlines()
    changed = 0
    for i, line in enumerate(lines):
        if changed >= n:
            break
        if "*" not in line:
            continue
        head, tail = line.rsplit("*", 1)
        try:
            val = int(tail[:2], 16)
        except ValueError:
            continue
        lines[i] = f"{head}*{(val ^ 0xFF):02X}{tail[2:]}"
        changed += 1
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return changed


def rewrite_gps(root: str | Path, sid: str, lat: float, lon: float,
                days: int = DAYS, start: pd.Timestamp = START) -> None:
    """Re-record a station's GPS track at a different position (same times)."""
    path = Path(root) / "gps" / f"{sid}.nmea"
    path.write_text("\n".join(_nmea_lines(lat, lon, days, start)) + "\n",
                    encoding="utf-8")


def file_snapshot(root: str | Path) -> dict[str, bytes]:
    """Byte snapshot of every file in the pack (to prove read-only behaviour)."""
    root = Path(root)
    return {str(p.relative_to(root)): p.read_bytes()
            for p in sorted(root.rglob("*")) if p.is_file()}
