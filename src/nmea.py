"""NMEA parsing and checksum verification (CHK-09).

Checksum rule (assignment): XOR of all characters between ``$`` and ``*``,
compared against the two hex digits after ``*``. The pack's GPS files are
line-oriented ``<logger_timestamp>,$SENTENCE`` records; the leading timestamp
is the logger's own clock at receipt, which is what makes the clock-offset
check (CHK-01) possible without touching the dataset.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


def xor_checksum(sentence: str) -> int | None:
    """XOR of the characters between '$' and '*', or None if malformed."""
    if not sentence.startswith("$") or "*" not in sentence:
        return None
    body = sentence[1 : sentence.rindex("*")]
    cs = 0
    for ch in body:
        cs ^= ord(ch)
    return cs


def checksum_ok(sentence: str) -> bool:
    cs = xor_checksum(sentence)
    if cs is None:
        return False
    tail = sentence[sentence.rindex("*") + 1 :][:2]
    try:
        return cs == int(tail, 16)
    except ValueError:
        return False


def _ddmm_to_deg(value: str, hemi: str) -> float:
    """Convert NMEA ddmm.mmmm (+ hemisphere) to signed decimal degrees."""
    if not value:
        return float("nan")
    dot = value.index(".") if "." in value else len(value)
    deg = float(value[: dot - 2])
    minutes = float(value[dot - 2 :])
    dec = deg + minutes / 60.0
    if hemi in ("S", "W"):
        dec = -dec
    return dec


def _hhmmss_to_time(value: str) -> pd.Timestamp:
    h, m, s = int(value[0:2]), int(value[2:4]), float(value[4:])
    # Sub-second jitter is normal (fixes land on whole seconds); keep microseconds
    # out so offsets read as ~+1 s against logger receipt timestamps.
    return pd.Timestamp(year=1970, month=1, day=1, hour=h, minute=m, second=int(s))


def parse_sentence(sentence: str, logger_ts: pd.Timestamp) -> dict:
    """Parse one NMEA sentence into a flat record (kind, gps time, position)."""
    rec = {
        "logger_ts": logger_ts,
        "kind": "",
        "gps_ts": pd.NaT,
        "lat": np.nan,
        "lon": np.nan,
        "status": "",
        "ck_ok": checksum_ok(sentence),
    }
    if not sentence.startswith("$"):
        return rec
    body = sentence[1 :]
    if "*" in body:
        body = body[: body.rindex("*")]
    parts = body.split(",")
    talker = parts[0] if parts else ""
    rec["kind"] = talker[2:] if len(talker) >= 2 else talker  # GPRMC -> RMC

    if rec["kind"] == "RMC" and len(parts) >= 10:
        rec["status"] = parts[2]
        try:
            day = int(parts[9][0:2])
            month = int(parts[9][2:4])
            year = 2000 + int(parts[9][4:6])
            t = _hhmmss_to_time(parts[1])
            rec["gps_ts"] = t.replace(year=year, month=month, day=day)
        except (ValueError, IndexError):
            pass
        rec["lat"] = _ddmm_to_deg(parts[3], parts[4])
        rec["lon"] = _ddmm_to_deg(parts[5], parts[6])
    elif rec["kind"] == "GGA" and len(parts) >= 7:
        # GGA carries time but no date, so it cannot form an absolute GPS
        # timestamp; it is used for position only (see clock_offsets()).
        rec["lat"] = _ddmm_to_deg(parts[2], parts[3])
        rec["lon"] = _ddmm_to_deg(parts[4], parts[5])
    return rec


def load_nmea(path: str | Path) -> pd.DataFrame:
    """Read a pack GPS file: ``<logger_ts>,$SENTENCE`` lines -> records frame."""
    records: list[dict] = []
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if "," not in line:
            continue
        ts_raw, sentence = line.split(",", 1)
        try:
            logger_ts = pd.Timestamp(ts_raw)
        except ValueError:
            continue  # tolerate a header or malformed line
        if not sentence.startswith("$"):
            continue
        records.append(parse_sentence(sentence, logger_ts))
    df = pd.DataFrame(records)
    if df.empty:
        return df
    return df.sort_values("logger_ts", kind="stable").reset_index(drop=True)


def clock_offsets(nmea: pd.DataFrame) -> pd.DataFrame:
    """Rows usable for clock comparison: checksum-valid RMC with a GPS time.

    offset = logger receipt timestamp - GPS fix time. Healthy loggers show
    ~+1 s (receipt latency); a clock jump shows up as a step of hours.
    """
    if nmea.empty:
        return nmea
    usable = nmea[(nmea["kind"] == "RMC") & nmea["ck_ok"] & nmea["gps_ts"].notna()].copy()
    if usable.empty:
        return usable
    usable["offset_s"] = (usable["logger_ts"] - usable["gps_ts"]).dt.total_seconds()
    # Keep the original NMEA index so callers can map masks back to the frame.
    return usable
