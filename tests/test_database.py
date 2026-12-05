"""Tests for the attendance repository."""

from __future__ import annotations

import csv
import os
import sqlite3
from datetime import date, datetime, timedelta

import pytest

from attendx.database import AttendanceRepository


def test_record_and_query_by_date(repo: AttendanceRepository) -> None:
    moment = datetime(2026, 3, 2, 9, 15, 30)
    repo.record_attendance("Alice", 91.5, "camera", when=moment)

    rows = repo.get_date_attendance("2026-03-02")

    assert len(rows) == 1
    row = rows[0]
    assert row["person_name"] == "Alice"
    assert row["confidence_score"] == pytest.approx(91.5)
    assert row["date"] == "2026-03-02"
    assert row["time"] == "09:15:30"
    assert row["timestamp"] == "2026-03-02 09:15:30"
    assert row["source"] == "camera"


def test_names_are_trimmed(repo: AttendanceRepository) -> None:
    repo.record_attendance("  Bob  ", 75.0)
    assert repo.get_all_persons()[0]["name"] == "Bob"


@pytest.mark.parametrize(
    "name, confidence, source",
    [
        ("", 80.0, "camera"),
        ("   ", 80.0, "camera"),
        ("Alice", -1.0, "camera"),
        ("Alice", 100.5, "camera"),
        ("Alice", 80.0, "webcam"),  # internal name, not a stored source
        ("Alice", 80.0, "file"),
    ],
)
def test_invalid_input_is_rejected(repo, name, confidence, source) -> None:
    with pytest.raises(ValueError):
        repo.record_attendance(name, confidence, source)


def test_invalid_status_is_rejected(repo: AttendanceRepository) -> None:
    with pytest.raises(ValueError):
        repo.record_attendance("Alice", 80.0, status="SICK")  # type: ignore[arg-type]


def test_record_once_per_day(repo: AttendanceRepository) -> None:
    assert repo.record_once_per_day("Alice", 90.0) is True
    assert repo.record_once_per_day("Alice", 95.0) is False
    assert repo.record_once_per_day("Bob", 90.0) is True
    assert len(repo.get_today_attendance()) == 2


def test_has_attendance_on_is_date_specific(repo: AttendanceRepository) -> None:
    yesterday = datetime.now() - timedelta(days=1)
    repo.record_attendance("Alice", 90.0, when=yesterday)

    assert repo.has_attendance_on("Alice", yesterday.date())
    assert not repo.has_attendance_on("Alice", date.today())


def test_person_stats(repo: AttendanceRepository) -> None:
    repo.record_attendance("Alice", 80.0, when=datetime(2026, 1, 5, 9, 0, 0))
    repo.record_attendance("Alice", 90.0, when=datetime(2026, 1, 5, 17, 0, 0))
    repo.record_attendance("Alice", 70.0, when=datetime(2026, 1, 6, 9, 0, 0))

    stats = repo.get_person_stats("Alice")

    assert stats is not None
    assert stats["total_recognitions"] == 3
    assert stats["unique_days"] == 2
    assert stats["avg_confidence"] == pytest.approx(80.0)


def test_person_stats_unknown_person_returns_none(repo: AttendanceRepository) -> None:
    assert repo.get_person_stats("Nobody") is None


def test_summary_counts_people_and_records(repo: AttendanceRepository) -> None:
    repo.record_attendance("Alice", 80.0, when=datetime(2026, 1, 5, 9, 0, 0))
    repo.record_attendance("Alice", 80.0, when=datetime(2026, 1, 5, 10, 0, 0))
    repo.record_attendance("Bob", 80.0, when=datetime(2026, 1, 5, 11, 0, 0))
    repo.record_attendance("Bob", 80.0, when=datetime(2026, 1, 9, 11, 0, 0))

    summary = repo.get_attendance_summary("2026-01-01", "2026-01-07")

    assert summary == [{"date": "2026-01-05", "unique_people": 2, "total_records": 3}]


@pytest.mark.parametrize("bad", ["2026-13-01", "01/02/2026", "tomorrow", ""])
def test_bad_date_strings_are_rejected(repo: AttendanceRepository, bad: str) -> None:
    with pytest.raises(ValueError):
        repo.get_date_attendance(bad)


def test_export_csv(repo: AttendanceRepository, tmp_path) -> None:
    repo.record_attendance("Alice", 88.0, when=datetime(2026, 2, 1, 8, 30, 0))
    output = repo.export_csv("2026-02-01", tmp_path / "out" / "day.csv")

    with output.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    assert rows == [
        {
            "date": "2026-02-01",
            "time": "08:30:00",
            "person_name": "Alice",
            "confidence_score": "88.0",
            "status": "PRESENT",
            "source": "camera",
        }
    ]


def test_backup_is_readable_and_pruning_respects_age(repo: AttendanceRepository) -> None:
    repo.record_attendance("Alice", 80.0)
    backup = repo.backup()

    with sqlite3.connect(backup) as conn:
        count = conn.execute("SELECT COUNT(*) FROM attendance_records").fetchone()[0]
    assert count == 1

    old = backup.stat().st_mtime - 40 * 86400
    os.utime(backup, (old, old))
    assert repo.prune_backups(keep_days=30) == 1
    assert not backup.exists()


def test_stats(repo: AttendanceRepository) -> None:
    repo.record_attendance("Alice", 80.0)
    repo.record_attendance("Bob", 80.0)
    stats = repo.get_stats()
    assert stats["total_records"] == 2
    assert stats["unique_people"] == 2
    assert stats["days_with_data"] == 1


def test_busy_database_is_retried_then_succeeds(repo: AttendanceRepository) -> None:
    calls = {"n": 0}

    def flaky(conn):
        calls["n"] += 1
        if calls["n"] < 3:
            raise sqlite3.OperationalError("database is locked")
        return "ok"

    assert repo._execute(flaky) == "ok"
    assert calls["n"] == 3


def test_busy_database_eventually_raises(repo: AttendanceRepository) -> None:
    def always_locked(conn):
        raise sqlite3.OperationalError("database is locked")

    with pytest.raises(sqlite3.OperationalError, match="locked"):
        repo._execute(always_locked)


def test_non_busy_operational_error_is_not_retried(repo: AttendanceRepository) -> None:
    calls = {"n": 0}

    def broken(conn):
        calls["n"] += 1
        raise sqlite3.OperationalError("no such table: missing")

    with pytest.raises(sqlite3.OperationalError):
        repo._execute(broken)
    assert calls["n"] == 1


def test_newer_schema_is_refused(tmp_path) -> None:
    db = tmp_path / "future.db"
    with sqlite3.connect(db) as conn:
        conn.execute("PRAGMA user_version = 99")

    with pytest.raises(RuntimeError, match="newer"):
        AttendanceRepository(db, retry_delay=0)
