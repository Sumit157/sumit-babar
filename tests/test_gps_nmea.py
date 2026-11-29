"""CHK-08/09 GPS position and NMEA checksum tests."""
from __future__ import annotations

from config import ISSUE_GPS, ISSUE_NMEA, QCConfig
from src.gps_checks import find_gps
from src.io import load_dataset
from src.nmea_checks import find_nmea
from tests.helpers import corrupt_checksums, rewrite_gps


def _gps(root):
    return find_gps(load_dataset(root, QCConfig()), QCConfig(), set())


def _nmea(root):
    return find_nmea(load_dataset(root, QCConfig()), QCConfig(), set())


def test_clean_pack_has_no_gps_or_nmea_flags(clean_pack):
    assert _gps(clean_pack) == []
    assert _nmea(clean_pack) == []


def test_mismatched_track_excludes_position_only(clean_pack):
    # K1's GPS track recorded ~5.5 km north of its metadata coordinate.
    rewrite_gps(clean_pack, "K1", 40.15, -105.20)
    flags = _gps(clean_pack)
    assert [(f.station_id, f.channel, f.issue, f.action) for f in flags] == [
        ("K1", "gps_position", ISSUE_GPS, "exclude")]
    note = flags[0].note
    assert "weather observations unaffected" in note
    assert "no replacement coordinate invented" in note


def test_coinciding_track_is_named_in_the_note(clean_pack):
    # K1's track rewritten onto K2's position: far from K1's own metadata
    # and sitting exactly on top of another station's track.
    rewrite_gps(clean_pack, "K1", 39.95, -105.05)     # K2's coordinate
    flags = _gps(clean_pack)
    assert [f.station_id for f in flags] == ["K1"]
    assert "coincides with K2's GPS track" in flags[0].note


def test_checksum_failures_are_reported_as_keep(clean_pack):
    changed = corrupt_checksums(clean_pack, "K2", 3)
    assert changed == 3
    flags = _nmea(clean_pack)
    assert [(f.station_id, f.channel, f.issue, f.action) for f in flags] == [
        ("K2", "nmea", ISSUE_NMEA, "keep")]
    assert flags[0].note.startswith("3 of ")
    assert "payloads still parse" in flags[0].note
    assert "GPS evidence retained" in flags[0].note
