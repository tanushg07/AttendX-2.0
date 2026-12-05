"""Shared pytest fixtures."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Make ``src/`` importable without requiring an editable install.
SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from attendx.database import AttendanceRepository  # noqa: E402


@pytest.fixture
def repo(tmp_path: Path) -> AttendanceRepository:
    return AttendanceRepository(tmp_path / "attendance.db", tmp_path / "backups", retry_delay=0)
