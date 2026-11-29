"""Aggregation policy and CSV output tests."""
from __future__ import annotations

import csv

import pandas as pd

from config import ISSUE_SPIKE, ISSUE_P_STEP, QCConfig, FLAG_COLUMNS
from src.aggregate import aggregate, write_flags_csv
from src.model import LogicalFlag


def _flag(start, end=None, *, issue=ISSUE_SPIKE, note="finding",
          rows=(), envelope_ok=True, action="exclude"):
    start = pd.Timestamp(start)
    end = pd.Timestamp(end) if end is not None else start
    return LogicalFlag(
        "K1", "temp_c", issue, action, [(start, end)], note,
        list(map(pd.Timestamp, rows)), envelope_ok)


def test_single_window_keeps_note_unchanged():
    flag = _flag("2024-06-01", note="exact wording")
    row, = aggregate([flag], QCConfig())
    assert row.note == "exact wording"
    assert row.start_utc == "2024-06-01 00:00:00"


def test_folded_windows_enumerate_affected_timestamps():
    flags = [
        _flag("2024-06-01", rows=["2024-06-01"]),
        _flag("2024-06-02", rows=["2024-06-02"]),
    ]
    row, = aggregate(flags, QCConfig())
    assert row.start_utc == "2024-06-01 00:00:00"
    assert row.end_utc == "2024-06-02 00:00:00"
    assert "affected rows:" in row.note
    assert "2024-06-01 00:00:00" in row.note
    assert "2024-06-02 00:00:00" in row.note


def test_more_than_eight_windows_split_with_indices():
    flags = [_flag(pd.Timestamp("2024-06-01") + pd.Timedelta(days=i))
             for i in range(9)]
    rows = aggregate(flags, QCConfig())
    assert len(rows) == 9
    assert "[window 1/9:" in rows[0].note
    assert "[window 9/9:" in rows[-1].note


def test_non_envelope_or_nonallowlisted_issue_stays_split():
    flags = [
        _flag("2024-06-01", issue=ISSUE_P_STEP, envelope_ok=True),
        _flag("2024-06-02", issue=ISSUE_P_STEP, envelope_ok=True),
    ]
    rows = aggregate(flags, QCConfig())
    assert len(rows) == 2
    assert "[window 1/2:" in rows[0].note


def test_envelope_false_stays_split():
    flags = [
        _flag("2024-06-01", envelope_ok=False),
        _flag("2024-06-02", envelope_ok=True),
    ]
    assert len(aggregate(flags, QCConfig())) == 2


def test_csv_writer_uses_exact_header_and_utf8(tmp_path):
    flag = _flag("2024-06-01", note="café")
    rows = aggregate([flag], QCConfig())
    out = write_flags_csv(rows, tmp_path / "nested" / "flags.csv")
    raw = out.read_bytes()
    assert raw.startswith((",".join(FLAG_COLUMNS) + "\n").encode())
    assert "café".encode() in raw
    with out.open(encoding="utf-8", newline="") as fh:
        records = list(csv.DictReader(fh))
    assert list(records[0]) == FLAG_COLUMNS


def test_unallowlisted_issue_single_window_remains_single():
    flag = _flag("2024-06-01", issue=ISSUE_P_STEP)
    assert len(aggregate([flag], QCConfig())) == 1
