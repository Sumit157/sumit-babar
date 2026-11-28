"""NMEA parsing, checksum and clock-offset tests (CHK-09 / CHK-01 input)."""
from __future__ import annotations

import pandas as pd

from src.nmea import checksum_ok, clock_offsets, load_nmea, xor_checksum
from tests.helpers import make_gga, make_rmc


def test_checksum_roundtrip():
    s = make_rmc(pd.Timestamp("2024-06-01 12:00"), 40.1, -105.2)
    assert checksum_ok(s)
    assert xor_checksum(s) is not None


def test_corrupted_checksum_detected():
    s = make_rmc(pd.Timestamp("2024-06-01 12:00"), 40.1, -105.2)
    head, tail = s.rsplit("*", 1)
    bad = f"{head}*{(int(tail[:2], 16) ^ 0x01):02X}"
    assert not checksum_ok(bad)


def test_malformed_sentence_is_not_ok():
    assert not checksum_ok("no dollar sign")
    assert not checksum_ok("$GPRMC,missing-star")


def test_rmc_parse_gives_time_and_position():
    s = make_rmc(pd.Timestamp("2024-06-01 12:34:56"), 39.7540, -105.1460)
    from src.nmea import parse_sentence

    rec = parse_sentence(s, pd.Timestamp("2024-06-01 12:34:56.900000"))
    assert rec["kind"] == "RMC"
    assert rec["gps_ts"] == pd.Timestamp("2024-06-01 12:34:56")
    assert abs(rec["lat"] - 39.7540) < 0.0002
    assert abs(rec["lon"] - (-105.1460)) < 0.0002
    assert rec["ck_ok"]


def test_gga_parsed_for_position_only():
    from src.nmea import parse_sentence

    s = make_gga(pd.Timestamp("2024-06-01 03:00"), 40.1, -105.2)
    rec = parse_sentence(s, pd.Timestamp("2024-06-01 03:00:00.900000"))
    assert rec["kind"] == "GGA"
    assert pd.isna(rec["gps_ts"])          # GGA has no date -> not used for clock
    assert abs(rec["lat"] - 40.1) < 0.0002


def test_load_nmea_and_offsets(clean_pack):
    nmea = load_nmea(clean_pack / "gps" / "K1.nmea")
    assert len(nmea) > 100
    assert set(nmea["kind"]) <= {"RMC", "GGA"}
    offs = clock_offsets(nmea)
    assert len(offs) > 100
    # Healthy logger: receipt latency ~0.9 s, no jumps.
    assert offs["offset_s"].mean() < 5.0
    assert offs["offset_s"].std() < 5.0


def test_clock_offsets_exclude_bad_checksums(clean_pack):
    from tests.helpers import corrupt_checksums

    corrupt_checksums(clean_pack, "K1", 10)
    nmea = load_nmea(clean_pack / "gps" / "K1.nmea")
    offs = clock_offsets(nmea)
    bad = nmea[~nmea["ck_ok"]]
    assert len(bad) == 10
    assert not offs["logger_ts"].isin(bad["logger_ts"]).any()
