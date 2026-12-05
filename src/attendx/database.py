"""SQLite persistence for attendance records.

All database access goes through :class:`AttendanceRepository`. Each public
method opens its own short-lived connection, so the repository can be shared
safely between the recognition loop and the dashboard process.
"""

from __future__ import annotations

import csv
import logging
import sqlite3
import time
from collections.abc import Callable
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Literal, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")

Source = Literal["camera", "rtsp", "video", "manual"]
Status = Literal["PRESENT", "ABSENT", "LATE"]

VALID_SOURCES: tuple[str, ...] = ("camera", "rtsp", "video", "manual")
VALID_STATUSES: tuple[str, ...] = ("PRESENT", "ABSENT", "LATE")
SCHEMA_VERSION = 1

_DATE_FMT = "%Y-%m-%d"
_TIMESTAMP_FMT = "%Y-%m-%d %H:%M:%S"

# Column aliases keep the public row shape stable for the dashboard.
_RECORD_SELECT = """
    person_name,
    confidence AS confidence_score,
    source,
    status,
    recorded_at AS timestamp,
    attendance_date AS date,
    substr(recorded_at, 12) AS time
"""

_SCHEMA = """
CREATE TABLE IF NOT EXISTS attendance_records (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    person_name      TEXT    NOT NULL,
    confidence       REAL    NOT NULL CHECK (confidence BETWEEN 0 AND 100),
    source           TEXT    NOT NULL CHECK (source IN ('camera', 'rtsp', 'video', 'manual')),
    status           TEXT    NOT NULL DEFAULT 'PRESENT'
                             CHECK (status IN ('PRESENT', 'ABSENT', 'LATE')),
    recorded_at      TEXT    NOT NULL,   -- local time, 'YYYY-MM-DD HH:MM:SS'
    attendance_date  TEXT    NOT NULL    -- local date,  'YYYY-MM-DD'
);
CREATE INDEX IF NOT EXISTS idx_attendance_date
    ON attendance_records (attendance_date);
CREATE INDEX IF NOT EXISTS idx_attendance_person_date
    ON attendance_records (person_name, attendance_date);
"""


class AttendanceRepository:
    """Store and query attendance records."""

    def __init__(
        self,
        db_path: str | Path,
        backup_dir: str | Path | None = None,
        *,
        max_retries: int = 5,
        retry_delay: float = 0.1,
    ) -> None:
        self.db_path = Path(db_path)
        self.backup_dir = Path(backup_dir) if backup_dir else self.db_path.parent / "backups"
        self._max_retries = max_retries
        self._retry_delay = retry_delay

        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()
        logger.debug("Attendance database ready: %s", self.db_path)

    # ------------------------------------------------------------------ #
    # Connection handling
    # ------------------------------------------------------------------ #
    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _execute(self, operation: Callable[[sqlite3.Connection], T]) -> T:
        """Run ``operation`` in a transaction, retrying when the database is busy.

        The whole operation is retried (never a single ``yield``), so a lock
        conflict is handled cleanly and the caller sees either a result or a
        meaningful error.
        """
        for attempt in range(1, self._max_retries + 1):
            conn = self._connect()
            try:
                result = operation(conn)
                conn.commit()
                return result
            except sqlite3.OperationalError as exc:
                conn.rollback()
                if not _is_busy_error(exc) or attempt == self._max_retries:
                    logger.error("Database operation failed: %s", exc)
                    raise
                logger.warning("Database busy (attempt %d/%d): %s", attempt, self._max_retries, exc)
                time.sleep(self._retry_delay * attempt)
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()
        raise RuntimeError("unreachable: retry loop exited without returning")

    def _initialize(self) -> None:
        def setup(conn: sqlite3.Connection) -> None:
            current = conn.execute("PRAGMA user_version").fetchone()[0]
            if current > SCHEMA_VERSION:
                raise RuntimeError(
                    f"Database schema v{current} is newer than this application "
                    f"supports (v{SCHEMA_VERSION}). Upgrade AttendX."
                )
            conn.executescript(_SCHEMA)
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

        self._execute(setup)
        # WAL is persistent once set and improves concurrent read/write access.
        wal_conn = sqlite3.connect(self.db_path, timeout=30.0)
        try:
            wal_conn.execute("PRAGMA journal_mode = WAL")
        finally:
            wal_conn.close()

    # ------------------------------------------------------------------ #
    # Writes
    # ------------------------------------------------------------------ #
    def record_attendance(
        self,
        person_name: str,
        confidence: float,
        source: Source = "camera",
        status: Status = "PRESENT",
        when: datetime | None = None,
    ) -> int:
        """Insert one attendance record and return its id.

        Raises:
            ValueError: if any field is invalid.
        """
        name = _validate_person_name(person_name)
        _validate_confidence(confidence)
        if source not in VALID_SOURCES:
            raise ValueError(f"Invalid source {source!r}; expected one of {VALID_SOURCES}")
        if status not in VALID_STATUSES:
            raise ValueError(f"Invalid status {status!r}; expected one of {VALID_STATUSES}")

        moment = when or datetime.now()

        def insert(conn: sqlite3.Connection) -> int:
            cursor = conn.execute(
                """
                INSERT INTO attendance_records
                    (person_name, confidence, source, status, recorded_at, attendance_date)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    name,
                    float(confidence),
                    source,
                    status,
                    moment.strftime(_TIMESTAMP_FMT),
                    moment.strftime(_DATE_FMT),
                ),
            )
            return int(cursor.lastrowid)

        return self._execute(insert)

    def record_once_per_day(
        self,
        person_name: str,
        confidence: float,
        source: Source = "camera",
    ) -> bool:
        """Record attendance only if the person has no record for today.

        Returns:
            True if a new record was written, False if one already existed.
        """
        if self.has_attendance_on(person_name, date.today()):
            return False
        self.record_attendance(person_name, confidence, source)
        return True

    # ------------------------------------------------------------------ #
    # Reads
    # ------------------------------------------------------------------ #
    def has_attendance_on(self, person_name: str, day: date) -> bool:
        def query(conn: sqlite3.Connection) -> bool:
            row = conn.execute(
                """
                SELECT 1 FROM attendance_records
                WHERE person_name = ? AND attendance_date = ?
                LIMIT 1
                """,
                (person_name, day.strftime(_DATE_FMT)),
            ).fetchone()
            return row is not None

        return self._execute(query)

    def get_today_attendance(self) -> list[dict[str, Any]]:
        return self.get_date_attendance(date.today().strftime(_DATE_FMT))

    def get_date_attendance(self, target_date: str) -> list[dict[str, Any]]:
        """Return all records for ``target_date`` (``YYYY-MM-DD``), newest first."""
        _parse_date(target_date)

        def query(conn: sqlite3.Connection) -> list[dict[str, Any]]:
            rows = conn.execute(
                f"""
                SELECT {_RECORD_SELECT} FROM attendance_records
                WHERE attendance_date = ?
                ORDER BY recorded_at DESC, id DESC
                """,
                (target_date,),
            ).fetchall()
            return [dict(row) for row in rows]

        return self._execute(query)

    def get_all_persons(self) -> list[dict[str, Any]]:
        """Return one summary row per person who has at least one record."""

        def query(conn: sqlite3.Connection) -> list[dict[str, Any]]:
            rows = conn.execute(
                """
                SELECT person_name AS name,
                       COUNT(*) AS total_recognitions,
                       MAX(recorded_at) AS last_seen
                FROM attendance_records
                GROUP BY person_name
                ORDER BY person_name
                """
            ).fetchall()
            return [dict(row) for row in rows]

        return self._execute(query)

    def get_person_stats(self, person_name: str) -> dict[str, Any] | None:
        """Return aggregate statistics for one person, or ``None`` if unknown."""

        def query(conn: sqlite3.Connection) -> dict[str, Any] | None:
            row = conn.execute(
                """
                SELECT person_name AS name,
                       COUNT(*) AS total_recognitions,
                       ROUND(AVG(confidence), 2) AS avg_confidence,
                       COUNT(DISTINCT attendance_date) AS unique_days,
                       MAX(recorded_at) AS last_seen
                FROM attendance_records
                WHERE person_name = ?
                """,
                (person_name,),
            ).fetchone()
            if row is None or row["total_recognitions"] == 0:
                return None
            return dict(row)

        return self._execute(query)

    def get_attendance_summary(self, start_date: str, end_date: str) -> list[dict[str, Any]]:
        """Return per-day totals between two inclusive ``YYYY-MM-DD`` dates."""
        _parse_date(start_date)
        _parse_date(end_date)

        def query(conn: sqlite3.Connection) -> list[dict[str, Any]]:
            rows = conn.execute(
                """
                SELECT attendance_date AS date,
                       COUNT(DISTINCT person_name) AS unique_people,
                       COUNT(*) AS total_records
                FROM attendance_records
                WHERE attendance_date BETWEEN ? AND ?
                GROUP BY attendance_date
                ORDER BY attendance_date
                """,
                (start_date, end_date),
            ).fetchall()
            return [dict(row) for row in rows]

        return self._execute(query)

    def get_stats(self) -> dict[str, Any]:
        def query(conn: sqlite3.Connection) -> dict[str, Any]:
            row = conn.execute(
                """
                SELECT COUNT(*) AS total_records,
                       COUNT(DISTINCT person_name) AS unique_people,
                       COUNT(DISTINCT attendance_date) AS days_with_data
                FROM attendance_records
                """
            ).fetchone()
            return dict(row)

        stats = self._execute(query)
        stats["database_size_bytes"] = self.db_path.stat().st_size if self.db_path.exists() else 0
        return stats

    # ------------------------------------------------------------------ #
    # Export and maintenance
    # ------------------------------------------------------------------ #
    def export_csv(self, target_date: str, output_file: str | Path) -> Path:
        """Write one day's records to a CSV file and return its path."""
        records = self.get_date_attendance(target_date)
        output = Path(output_file)
        output.parent.mkdir(parents=True, exist_ok=True)

        fieldnames = ["date", "time", "person_name", "confidence_score", "status", "source"]
        with output.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(records)

        logger.info("Exported %d records to %s", len(records), output)
        return output

    def backup(self) -> Path:
        """Create a consistent copy of the database using SQLite's backup API."""
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        target = self.backup_dir / f"attendx_{datetime.now():%Y%m%d_%H%M%S}.db"

        source = sqlite3.connect(self.db_path)
        try:
            destination = sqlite3.connect(target)
            try:
                source.backup(destination)
            finally:
                destination.close()
        finally:
            source.close()

        logger.info("Backup written to %s", target)
        return target

    def prune_backups(self, keep_days: int = 30) -> int:
        """Delete backups older than ``keep_days``. Returns the number removed."""
        if not self.backup_dir.exists():
            return 0
        cutoff = datetime.now() - timedelta(days=keep_days)
        removed = 0
        for backup_file in self.backup_dir.glob("attendx_*.db"):
            if datetime.fromtimestamp(backup_file.stat().st_mtime) < cutoff:
                backup_file.unlink()
                removed += 1
        if removed:
            logger.info("Removed %d backup(s) older than %d days", removed, keep_days)
        return removed


# ---------------------------------------------------------------------- #
# Helpers
# ---------------------------------------------------------------------- #
def _is_busy_error(exc: sqlite3.OperationalError) -> bool:
    message = str(exc).lower()
    return "locked" in message or "busy" in message


def _validate_person_name(person_name: str) -> str:
    if not isinstance(person_name, str) or not person_name.strip():
        raise ValueError("person_name must be a non-empty string")
    return person_name.strip()


def _validate_confidence(confidence: float) -> None:
    if not isinstance(confidence, int | float) or not 0 <= confidence <= 100:
        raise ValueError(f"confidence must be between 0 and 100, got {confidence!r}")


def _parse_date(value: str) -> date:
    try:
        return datetime.strptime(value, _DATE_FMT).date()
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Date must be YYYY-MM-DD, got {value!r}") from exc
