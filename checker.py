#!/usr/bin/env python3
"""Aeron data-quality checker: inspect a dataset pack and write flags.csv.

Usage:
    python checker.py /path/to/dataset [--out flags.csv] [--config config.json]

The pack is opened read-only — detection never modifies any dataset file.
All thresholds come from config.py (or a JSON override); the detection
logic contains no station IDs, dates or hardcoded limits.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from config import FLAG_COLUMNS, QCConfig
from src.aggregate import write_flags_csv
from src.pipeline import run_checks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="checker.py",
        description="Run data-quality checks on a dataset pack and write "
                    "flags.csv (the dataset itself is never modified).",
    )
    parser.add_argument("dataset", help="path to the dataset pack directory")
    parser.add_argument("--out", default="flags.csv", metavar="PATH",
                        help="output CSV path (default: flags.csv in the "
                             "current working directory)")
    parser.add_argument("--config", metavar="JSON",
                        help="JSON file overriding QCConfig defaults")
    args = parser.parse_args(argv)

    root = Path(args.dataset)
    if not root.is_dir():
        parser.error(f"dataset directory not found: {root}")

    try:
        cfg = QCConfig.from_json(args.config) if args.config else QCConfig()
    except (OSError, ValueError) as exc:
        parser.error(f"cannot load config: {exc}")

    try:
        rows = run_checks(root, cfg)
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    out = write_flags_csv(rows, args.out)
    print(f"wrote {len(rows)} flag rows to {out} "
          f"(columns: {', '.join(FLAG_COLUMNS)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
