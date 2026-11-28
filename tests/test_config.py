"""Configuration tests: JSON override, unknown-key rejection."""
from __future__ import annotations

import json

import pytest

from config import FLAG_COLUMNS, QCConfig


def test_defaults_are_complete():
    cfg = QCConfig()
    assert cfg.flatline_min_rows == 36
    assert cfg.step_theta_hpa == 4.0
    assert cfg.gps_max_dist_km == 1.0
    assert FLAG_COLUMNS == ["station_id", "channel", "start_utc", "end_utc",
                            "issue", "action", "note"]


def test_json_override(tmp_path):
    p = tmp_path / "cfg.json"
    p.write_text(json.dumps({"flatline_min_rows": 12,
                             "spike_dev": {"temp_c": 5.0}}), encoding="utf-8")
    cfg = QCConfig.from_json(p)
    assert cfg.flatline_min_rows == 12
    assert cfg.spike_dev["temp_c"] == 5.0
    assert cfg.spike_dev["wind_kmh"] == 25.0      # untouched defaults remain


def test_unknown_key_rejected():
    with pytest.raises(ValueError, match="unknown config keys"):
        QCConfig().replace(not_a_real_key=1)


def test_to_json_roundtrip(tmp_path):
    cfg = QCConfig(step_theta_hpa=6.5)
    p = tmp_path / "out.json"
    cfg.to_json(p)
    again = QCConfig.from_json(p)
    assert again.step_theta_hpa == 6.5
