"""Pytest wiring: repo imports + shared fixtures."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.helpers import build_dataset  # noqa: E402


@pytest.fixture
def dataset_factory(tmp_path):
    """Build a fresh synthetic pack under the test's tmp dir."""

    def _build(**kwargs):
        return build_dataset(tmp_path / "dataset", **kwargs)

    return _build


@pytest.fixture
def clean_pack(dataset_factory):
    """A fault-free synthetic pack."""
    return dataset_factory()
