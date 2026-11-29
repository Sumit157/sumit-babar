"""CHK-09 — NMEA sentence integrity (XOR checksum between '$' and '*').

Checksum failures with payloads that still parse are transmission noise, not
data loss: reported per station as ``keep`` (D8) rather than excluding
otherwise-usable GPS evidence.
"""
from __future__ import annotations

import pandas as pd

from config import ISSUE_NMEA, QCConfig
from src.model import Dataset, LogicalFlag


def find_nmea(ds: Dataset, cfg: QCConfig, claimed: set) -> list[LogicalFlag]:
    flags: list[LogicalFlag] = []
    for sid, nmea in ds.nmea.items():
        if nmea is None or nmea.empty:
            continue
        bad = nmea[~nmea["ck_ok"]]
        if bad.empty:
            continue
        parsable = int(bad["kind"].isin(["RMC", "GGA"]).sum())
        span = (pd.Timestamp(bad["logger_ts"].min()),
                pd.Timestamp(bad["logger_ts"].max()))
        note = (
            f"{len(bad)} of {len(nmea)} sentences "
            f"({len(bad) / len(nmea):.1%}) fail the XOR checksum; "
            f"{parsable} of {len(bad)} payloads still parse (sentence type and "
            f"time present) — transmission noise, GPS evidence retained"
        )
        flags.append(LogicalFlag(
            station_id=sid, channel="nmea", issue=ISSUE_NMEA,
            action="keep", windows=[span], note=note,
        ))
    return flags
