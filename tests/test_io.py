"""Loader tests, including the read-only guarantee."""
from __future__ import annotations

import pytest

from config import QCConfig
from src.io import load_dataset
from tests.helpers import duplicate_rows, file_snapshot


def test_loads_all_stations_and_channels(clean_pack):
    ds = load_dataset(clean_pack)
    assert sorted(ds.stations) == ["K1", "K2", "K3", "K4"]
    for sid, df in ds.weather.items():
        assert len(df) == 7 * 144, sid
        for col in ("temp_c", "rh_pct", "pressure_hpa", "wind_kmh",
                    "wind_dir_deg", "rain_mm", "ghi_wm2", "ts"):
            assert col in df.columns, f"{sid} missing {col}"
    assert len(ds.nmea) == 4


def test_metadata_parsed(clean_pack):
    ds = load_dataset(clean_pack)
    k1 = ds.stations["K1"]
    assert k1.lat == pytest.approx(40.10)
    assert k1.elevation_m == 1600
    assert k1.interval_min == 10


def test_dataset_is_never_modified_by_loading(clean_pack):
    before = file_snapshot(clean_pack)
    ds = load_dataset(clean_pack)
    # Touch everything a detector would touch.
    for df in ds.weather.values():
        _ = df.describe()
    for n in ds.nmea.values():
        _ = n.head()
    after = file_snapshot(clean_pack)
    assert before == after


def test_duplicate_timestamps_survive_loading(clean_pack):
    import pandas as pd
    ts = pd.Timestamp("2024-06-02 05:00")
    duplicate_rows(clean_pack, "K2", [ts])
    ds = load_dataset(clean_pack)
    assert int(ds.weather["K2"]["ts"].duplicated().sum()) == 1


def test_missing_file_raises(tmp_path):
    (tmp_path / "stations.csv").write_text(
        "station_id,lat,lon,elevation_m\nX1,40.0,-105.0,1600\n", encoding="utf-8")
    with pytest.raises(FileNotFoundError):
        load_dataset(tmp_path)


def test_custom_layout_via_config(tmp_path):
    """Config controls the sub-directory names (no hardcoded layout)."""
    from tests.helpers import build_dataset

    root = build_dataset(tmp_path / "pack")
    (root / "data").rename(root / "wx")
    cfg = QCConfig(data_dir="wx")
    ds = load_dataset(root, cfg)
    assert len(ds.weather) == 4
