"""Tests for the command-line interface, run against a temporary database."""

from __future__ import annotations

from datetime import datetime

import pytest

from attendx.cli import build_parser, main
from attendx.database import AttendanceRepository


@pytest.fixture
def cli_env(tmp_path, monkeypatch):
    db = tmp_path / "attendance.db"
    monkeypatch.setenv("ATTENDX_DB_PATH", str(db))
    monkeypatch.setenv("ATTENDX_BACKUP_DIR", str(tmp_path / "backups"))
    monkeypatch.setenv("ATTENDX_KNOWN_FACES_DIR", str(tmp_path / "faces"))
    monkeypatch.setenv("ATTENDX_CACHE_FILE", str(tmp_path / "cache.npz"))
    repo = AttendanceRepository(db, tmp_path / "backups", retry_delay=0)
    repo.record_attendance("Alice", 90.0, "camera", when=datetime(2026, 4, 1, 9, 0, 0))
    repo.record_attendance("Bob", 75.0, "rtsp", when=datetime(2026, 4, 1, 9, 5, 0))
    return tmp_path


def test_parser_requires_a_command() -> None:
    with pytest.raises(SystemExit):
        build_parser().parse_args([])


def test_run_sources_are_mutually_exclusive() -> None:
    with pytest.raises(SystemExit):
        build_parser().parse_args(["run", "--camera", "0", "--rtsp", "rtsp://x"])


def test_report_date_lists_records(cli_env, capsys) -> None:
    assert main(["report", "date", "2026-04-01"]) == 0
    out = capsys.readouterr().out
    assert "Alice" in out and "Bob" in out
    assert "2 row(s)" in out


def test_report_date_with_no_records(cli_env, capsys) -> None:
    assert main(["report", "date", "2020-01-01"]) == 0
    assert "(no records)" in capsys.readouterr().out


def test_report_person_unknown_is_an_error(cli_env) -> None:
    assert main(["report", "person", "Nobody"]) == 1


def test_bad_date_is_reported_not_raised(cli_env) -> None:
    assert main(["report", "date", "2026-99-99"]) == 1


def test_export_writes_csv(cli_env) -> None:
    output = cli_env / "out" / "day.csv"
    assert main(["export", "--date", "2026-04-01", "--output", str(output)]) == 0
    lines = output.read_text(encoding="utf-8").strip().splitlines()
    assert lines[0].startswith("date,time,person_name")
    assert len(lines) == 3  # header + two records


def test_backup_creates_file(cli_env) -> None:
    assert main(["backup"]) == 0
    assert any((cli_env / "backups").glob("attendx_*.db"))


def test_cache_info_without_cache(cli_env, capsys) -> None:
    assert main(["cache", "info"]) == 0
    assert "No cache" in capsys.readouterr().out


def test_cache_clear_is_idempotent(cli_env, capsys) -> None:
    assert main(["cache", "clear"]) == 0
    assert main(["cache", "clear"]) == 0
    assert "No cache file" in capsys.readouterr().out


def test_invalid_rtsp_scheme_is_rejected(cli_env) -> None:
    assert main(["run", "--rtsp", "http://example.com/stream"]) == 1


def test_invalid_threshold_is_rejected(cli_env) -> None:
    assert main(["run", "--threshold", "5"]) == 1
