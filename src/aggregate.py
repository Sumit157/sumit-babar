"""Aggregation of detector findings into flags.csv rows.

Stage 2 final-review rule (docs/STAGE2_STRATEGY.md, config.py):

* findings group by ``(station_id, channel, issue, action)``;
* a group covering exactly one window becomes one row, note unchanged;
* a group of <= ``aggregate_max_windows`` windows whose flags are all
  ``envelope_ok`` folds into ONE row spanning the whole group; its note
  enumerates the exact affected timestamps when they fit into
  ``note_enumeration_cap``, otherwise lists the windows with row counts;
* anything larger — or any flag that must not be folded — emits one row
  per window, each note suffixed with ``[window i/k: n rows, t0 -> t1]``
  so every row's coverage stays unambiguous.
"""
from __future__ import annotations

import csv
from pathlib import Path

import pandas as pd

from config import ENVELOPE_OK_ISSUES, FLAG_COLUMNS, QCConfig
from src.model import FlagRow, LogicalFlag


def _span(window: tuple[pd.Timestamp, pd.Timestamp],
          flag: LogicalFlag) -> str:
    """``n rows, t0 -> t1`` — count omitted when the flag carries no rows."""
    t0, t1 = window
    n = sum(1 for r in flag.rows if t0 <= r <= t1)
    span = f"{t0} -> {t1}"
    return f"{n} row{'' if n == 1 else 's'}, {span}" if n else span


def aggregate(flags: list[LogicalFlag], cfg: QCConfig) -> list[FlagRow]:
    groups: dict[tuple[str, str, str, str], list[LogicalFlag]] = {}
    for f in flags:
        key = (f.station_id, f.channel, f.issue, f.action)
        groups.setdefault(key, []).append(f)

    out: list[FlagRow] = []
    for (sid, channel, issue, action), group in groups.items():
        entries = [(w, f) for f in group for w in f.windows]
        if not entries:
            continue
        entries.sort(key=lambda e: (e[0][0], e[0][1]))   # chronological
        k = len(entries)

        # Single window: the start/end columns already state the coverage.
        if k == 1:
            (t0, t1), owner = entries[0]
            out.append(FlagRow(sid, channel, str(t0), str(t1), issue, action,
                               owner.note))
            continue

        # Fold only when the issue is allowlisted AND no flag forbids it.
        foldable = (issue in ENVELOPE_OK_ISSUES
                    and all(f.envelope_ok for f in group))
        if foldable and k <= cfg.aggregate_max_windows:
            t0 = min(w[0] for w, _ in entries)
            t1 = max(w[1] for w, _ in entries)
            notes: list[str] = []
            for f in group:
                if f.note and f.note not in notes:
                    notes.append(f.note)
            note = "; ".join(notes)
            affected = sorted({r for f in group for r in f.rows})
            if affected and len(affected) <= cfg.note_enumeration_cap:
                note += (f"; affected row{'' if len(affected) == 1 else 's'}: "
                         + ", ".join(str(t) for t in affected))
            else:
                note += "; windows: " + "; ".join(
                    _span(w, f) for w, f in entries)
            out.append(FlagRow(sid, channel, str(t0), str(t1), issue, action,
                               note))
            continue

        # Too many windows, or a flag whose windows must stay separate rows.
        for i, (w, owner) in enumerate(entries, 1):
            t0, t1 = w
            out.append(FlagRow(
                sid, channel, str(t0), str(t1), issue, action,
                f"{owner.note} [window {i}/{k}: {_span(w, owner)}]"))
    return out


def write_flags_csv(rows: list[FlagRow], path: str | Path) -> Path:
    """Write rows with the exact assignment header; returns the path written."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(FLAG_COLUMNS)
        for r in rows:
            d = r.as_dict()
            writer.writerow([d[c] for c in FLAG_COLUMNS])
    return path
