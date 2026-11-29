"""Pipeline end-to-end and command-line tests."""
from __future__ import annotations

import csv
import subprocess
import sys
from pathlib import Path

from config import FLAG_COLUMNS
from src.pipeline import run_checks
from src.aggregate import write_flags_csv
from tests.helpers import (
    START, corrupt_checksums, drop_rows, duplicate_rows, file_snapshot,
    rewrite_gps, set_values, shift_clock,
)
import pandas as pd


def _faulty_pack(root):
    from tests.helpers import build_dataset
    build_dataset(root)
    drop_rows(root, "K2", [START + pd.Timedelta(days=1, minutes=10 * k)
                           for k in range(5)])
    duplicate_rows(root, "K3", [START + pd.Timedelta(days=2, minutes=10 * k)
                                for k in range(3)])
    set_values(root, "K1", "temp_c",
               {START + pd.Timedelta(days=1, hours=12): -99.0})
    shift_clock(root, "K4", START + pd.Timedelta(days=3),
                pd.Timedelta(hours=6))
    corrupt_checksums(root, "K2", 3)
    rewrite_gps(root, "K3", 41.0, -105.35)
    return root


def test_pipeline_generalises_and_does_not_modify_pack(tmp_path):
    root = _faulty_pack(tmp_path / "pack")
    before = file_snapshot(root)
    rows = run_checks(root)
    assert file_snapshot(root) == before
    assert {r.station_id for r in rows} >= {"K1", "K2", "K3", "K4"}
    assert {(r.issue, r.action) for r in rows} >= {
        ("missing_intervals", "exclude"), ("duplicate_rows", "exclude"),
        ("spike", "exclude"), ("clock_offset", "correct"),
        ("gps_position", "exclude"), ("nmea_checksum", "keep"),
    }


def test_pipeline_csv_has_exact_header_and_cli_writes_outside_dataset(tmp_path):
    root = _faulty_pack(tmp_path / "pack")
    before = file_snapshot(root)
    rows = run_checks(root)
    expected = tmp_path / "direct.csv"
    write_flags_csv(rows, expected)
    with expected.open(encoding="utf-8", newline="") as fh:
        assert next(csv.reader(fh)) == FLAG_COLUMNS

    cli_out = tmp_path / "cli.csv"
    checker = Path(__file__).resolve().parents[1] / "checker.py"
    result = subprocess.run(
        [sys.executable, str(checker), str(root), "--out", str(cli_out)],
        cwd=tmp_path, capture_output=True, text=True, timeout=120,
    )
    assert result.returncode == 0, result.stderr
    assert "wrote 6 flag rows" in result.stdout
    with cli_out.open(encoding="utf-8", newline="") as fh:
        assert next(csv.reader(fh)) == FLAG_COLUMNS
    assert file_snapshot(root) == before


def test_clean_pack_produces_empty_csv_with_header(clean_pack, tmp_path):
    rows = run_checks(clean_pack)
    assert rows == []
    out = tmp_path / "empty.csv"
    write_flags_csv(rows, out)
    with out.open(encoding="utf-8", newline="") as fh:
        assert list(csv.reader(fh)) == [FLAG_COLUMNS]
