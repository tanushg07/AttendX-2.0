"""Command-line interface: ``attendx <command>``.

Commands
--------
run        Recognise faces from a webcam, RTSP stream or video file.
dashboard  Start the web dashboard.
report     Show attendance for today, a date, a person or a date range.
export     Write one day's attendance to CSV.
backup     Back up the database (and optionally prune old backups).
cache      Inspect, rebuild or clear the face-encoding cache.
check      Verify dependencies, enrolled faces and the camera.
"""

from __future__ import annotations

import argparse
import importlib
import logging
import sys
from collections.abc import Sequence
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from attendx import __version__
from attendx.config import Settings, is_supported_stream_url, redact_url
from attendx.logging_config import configure_logging

logger = logging.getLogger("attendx")

EXIT_OK = 0
EXIT_ERROR = 1


# ---------------------------------------------------------------------- #
# Parser
# ---------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="attendx",
        description="Face recognition attendance system.",
    )
    parser.add_argument("--version", action="version", version=f"AttendX {__version__}")
    parser.add_argument(
        "--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"]
    )
    parser.add_argument("--log-file", type=Path, default=None, help="Also write logs to this file")
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    run = commands.add_parser("run", help="run face recognition on a video source")
    source = run.add_mutually_exclusive_group()
    source.add_argument("--camera", type=int, metavar="INDEX", help="webcam index (default: 0)")
    source.add_argument("--rtsp", metavar="URL", help="RTSP stream URL")
    source.add_argument("--video", type=Path, metavar="FILE", help="process a video file")
    run.add_argument("--headless", action="store_true", help="no preview window")
    run.add_argument("--no-log", action="store_true", help="do not write attendance records")
    run.add_argument("--tolerance", type=float, help="max face distance to match (default 0.6)")
    run.add_argument("--threshold", type=float, help="min confidence 0-1 to accept (default 0.6)")
    run.add_argument(
        "--db-min-confidence", type=float, help="min confidence %% to log (default 50)"
    )
    run.add_argument(
        "--skip-frames", type=int, default=1, help="process every Nth frame (default 1)"
    )
    run.add_argument("--rebuild-cache", action="store_true", help="re-encode all known faces")
    run.set_defaults(handler=_cmd_run)

    dashboard = commands.add_parser("dashboard", help="start the web dashboard")
    dashboard.add_argument("--host", help="bind address (default 127.0.0.1)")
    dashboard.add_argument("--port", type=int, help="port (default 8050)")
    dashboard.set_defaults(handler=_cmd_dashboard)

    report = commands.add_parser("report", help="show attendance")
    report_sub = report.add_subparsers(dest="report_type", required=True, metavar="TYPE")
    report_sub.add_parser("today", help="today's records").set_defaults(handler=_cmd_report_today)
    by_date = report_sub.add_parser("date", help="records for one date")
    by_date.add_argument("day", help="YYYY-MM-DD")
    by_date.set_defaults(handler=_cmd_report_date)
    person = report_sub.add_parser("person", help="statistics for one person")
    person.add_argument("name")
    person.set_defaults(handler=_cmd_report_person)
    report_sub.add_parser("people", help="all people with records").set_defaults(
        handler=_cmd_report_people
    )
    summary = report_sub.add_parser("summary", help="per-day totals over a period")
    summary.add_argument("--days", type=int, default=7, help="number of days back (default 7)")
    summary.set_defaults(handler=_cmd_report_summary)

    export = commands.add_parser("export", help="export one day to CSV")
    export.add_argument("--date", dest="day", default=date.today().isoformat(), help="YYYY-MM-DD")
    export.add_argument("--output", type=Path, required=True, help="CSV file to write")
    export.set_defaults(handler=_cmd_export)

    backup = commands.add_parser("backup", help="back up the attendance database")
    backup.add_argument(
        "--prune-days", type=int, metavar="N", help="delete backups older than N days"
    )
    backup.set_defaults(handler=_cmd_backup)

    cache = commands.add_parser("cache", help="manage the face-encoding cache")
    cache_sub = cache.add_subparsers(dest="cache_action", required=True, metavar="ACTION")
    cache_sub.add_parser("info", help="show cache status").set_defaults(handler=_cmd_cache_info)
    cache_sub.add_parser("rebuild", help="re-encode all known faces").set_defaults(
        handler=_cmd_cache_rebuild
    )
    cache_sub.add_parser("clear", help="delete the cache file").set_defaults(
        handler=_cmd_cache_clear
    )

    commands.add_parser("check", help="verify the installation").set_defaults(handler=_cmd_check)

    return parser


# ---------------------------------------------------------------------- #
# Entry point
# ---------------------------------------------------------------------- #
def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    configure_logging(args.log_level, args.log_file)

    try:
        return args.handler(args)
    except (ValueError, FileNotFoundError) as exc:
        logger.error("%s", exc)
        return EXIT_ERROR
    except ImportError as exc:
        logger.error("Missing dependency: %s. Run: pip install -r requirements.txt", exc)
        return EXIT_ERROR
    except KeyboardInterrupt:
        logger.info("Cancelled")
        return EXIT_ERROR


def _load_settings() -> Settings:
    return Settings.from_env()


def _repository(settings: Settings):
    from attendx.database import AttendanceRepository

    return AttendanceRepository(settings.database_path, settings.backup_dir)


# ---------------------------------------------------------------------- #
# run
# ---------------------------------------------------------------------- #
def _cmd_run(args: argparse.Namespace) -> int:
    from attendx.encodings import load_known_faces
    from attendx.pipeline import RecognitionPipeline, run_session
    from attendx.video import SourceKind, VideoSource

    settings = _load_settings()
    overrides: dict[str, Any] = {}
    if args.tolerance is not None:
        overrides["match_tolerance"] = args.tolerance
    if args.threshold is not None:
        overrides["confidence_threshold"] = args.threshold
    if args.db_min_confidence is not None:
        overrides["db_min_confidence"] = args.db_min_confidence
    if args.camera is not None:
        overrides["camera_index"] = args.camera
    if overrides:
        settings = replace(settings, **overrides)
        settings.validate()

    if args.rtsp and not is_supported_stream_url(args.rtsp):
        raise ValueError("--rtsp must start with rtsp:// or rtsps://")

    faces = load_known_faces(
        settings.known_faces_dir, settings.cache_file, force_rebuild=args.rebuild_cache
    )

    repository = None if args.no_log else _repository(settings)
    if repository is None:
        logger.info("Attendance logging disabled (--no-log)")

    if args.video:
        source = VideoSource.file(args.video)
        kind = SourceKind.FILE
    elif args.rtsp or settings.rtsp_url:
        source = VideoSource.rtsp(args.rtsp or settings.rtsp_url)
        kind = SourceKind.RTSP
    else:
        source = VideoSource.webcam(settings.camera_index)
        kind = SourceKind.WEBCAM

    pipeline = RecognitionPipeline(
        faces, settings, repository, kind, process_every_n_frames=max(1, args.skip_frames)
    )
    with source:
        logger.info(
            "Recognising %d people from %s (press q to stop)",
            len(faces.people),
            source.label,
        )
        stats = run_session(source, pipeline, headless=args.headless)

    logger.info(
        "Session finished: %d frames, %d detections, %d recognised, "
        "%d unknown, %d logged (%.1f%% recognition)",
        stats.frames,
        stats.detections,
        stats.recognized,
        stats.unknown,
        stats.logged,
        stats.recognition_rate,
    )
    return EXIT_OK


# ---------------------------------------------------------------------- #
# dashboard
# ---------------------------------------------------------------------- #
def _cmd_dashboard(args: argparse.Namespace) -> int:
    from attendx.dashboard import AttendanceDashboard

    settings = _load_settings()
    port = args.port or settings.dashboard_port
    host = args.host or settings.dashboard_host
    dashboard = AttendanceDashboard(_repository(settings), port=port)
    dashboard.run(host=host, debug=settings.dashboard_debug)
    return EXIT_OK


# ---------------------------------------------------------------------- #
# report / export / backup
# ---------------------------------------------------------------------- #
def _cmd_report_today(args: argparse.Namespace) -> int:
    repo = _repository(_load_settings())
    _print_records(repo.get_today_attendance(), f"Attendance for {date.today().isoformat()}")
    return EXIT_OK


def _cmd_report_date(args: argparse.Namespace) -> int:
    repo = _repository(_load_settings())
    _print_records(repo.get_date_attendance(args.day), f"Attendance for {args.day}")
    return EXIT_OK


def _cmd_report_person(args: argparse.Namespace) -> int:
    stats = _repository(_load_settings()).get_person_stats(args.name)
    if stats is None:
        logger.error("No records for %s", args.name)
        return EXIT_ERROR
    print(f"\nStatistics for {stats['name']}")
    print("-" * 40)
    print(f"  Recognitions : {stats['total_recognitions']}")
    print(f"  Days present : {stats['unique_days']}")
    print(f"  Avg confidence: {stats['avg_confidence']}%")
    print(f"  Last seen    : {stats['last_seen']}\n")
    return EXIT_OK


def _cmd_report_people(args: argparse.Namespace) -> int:
    people = _repository(_load_settings()).get_all_persons()
    rows = [[p["name"], p["total_recognitions"], p["last_seen"]] for p in people]
    _print_table(["Name", "Recognitions", "Last seen"], rows, "People")
    return EXIT_OK


def _cmd_report_summary(args: argparse.Namespace) -> int:
    if args.days < 1:
        raise ValueError("--days must be at least 1")
    end = date.today()
    start = end - timedelta(days=args.days - 1)
    rows_data = _repository(_load_settings()).get_attendance_summary(
        start.isoformat(), end.isoformat()
    )
    rows = [[r["date"], r["unique_people"], r["total_records"]] for r in rows_data]
    _print_table(["Date", "People", "Records"], rows, f"Summary {start} to {end}")
    return EXIT_OK


def _cmd_export(args: argparse.Namespace) -> int:
    path = _repository(_load_settings()).export_csv(args.day, args.output)
    print(f"Exported to {path}")
    return EXIT_OK


def _cmd_backup(args: argparse.Namespace) -> int:
    repo = _repository(_load_settings())
    path = repo.backup()
    print(f"Backup written to {path}")
    if args.prune_days is not None:
        removed = repo.prune_backups(args.prune_days)
        print(f"Removed {removed} old backup(s)")
    return EXIT_OK


# ---------------------------------------------------------------------- #
# cache
# ---------------------------------------------------------------------- #
def _cmd_cache_info(args: argparse.Namespace) -> int:
    from attendx.encodings import load_cache, scan_signature

    settings = _load_settings()
    if not settings.cache_file.is_file():
        print(f"No cache at {settings.cache_file}. It will be built on the next run.")
        return EXIT_OK
    cached = load_cache(settings.cache_file, scan_signature(settings.known_faces_dir))
    if cached is None:
        print("Cache exists but is stale. It will be rebuilt on the next run.")
    else:
        print(f"Cache is current: {len(cached)} encodings for {len(cached.people)} people")
        for person in cached.people:
            print(f"  - {person}: {cached.names.count(person)} encoding(s)")
    return EXIT_OK


def _cmd_cache_rebuild(args: argparse.Namespace) -> int:
    from attendx.encodings import load_known_faces

    settings = _load_settings()
    faces = load_known_faces(settings.known_faces_dir, settings.cache_file, force_rebuild=True)
    print(f"Rebuilt cache: {len(faces)} encodings for {len(faces.people)} people")
    return EXIT_OK


def _cmd_cache_clear(args: argparse.Namespace) -> int:
    settings = _load_settings()
    if settings.cache_file.is_file():
        settings.cache_file.unlink()
        print(f"Deleted {settings.cache_file}")
    else:
        print("No cache file to delete")
    return EXIT_OK


# ---------------------------------------------------------------------- #
# check
# ---------------------------------------------------------------------- #
_REQUIRED_MODULES = ("cv2", "face_recognition", "numpy", "dash", "plotly", "pandas")


def _cmd_check(args: argparse.Namespace) -> int:
    problems = 0

    python_ok = sys.version_info >= (3, 10)
    _report_check("Python >= 3.10", python_ok, sys.version.split()[0])
    problems += not python_ok

    for module in _REQUIRED_MODULES:
        try:
            importlib.import_module(module)
            _report_check(f"module '{module}'", True)
        except ImportError as exc:
            _report_check(f"module '{module}'", False, str(exc))
            problems += 1

    settings = _load_settings()
    people_dirs = [p for p in settings.known_faces_dir.glob("*") if p.is_dir()]
    has_faces = len(people_dirs) > 0
    _report_check(
        f"known faces in {settings.known_faces_dir}",
        has_faces,
        f"{len(people_dirs)} person folder(s)" if has_faces else "add folders with photos",
    )
    problems += not has_faces

    if settings.rtsp_url:
        _report_check("RTSP URL configured", True, redact_url(settings.rtsp_url))

    print()
    if problems:
        print(f"{problems} problem(s) found. Fix them before running AttendX.")
        return EXIT_ERROR
    print("All checks passed.")
    return EXIT_OK


def _report_check(label: str, ok: bool, detail: str = "") -> None:
    mark = "OK  " if ok else "FAIL"
    suffix = f" - {detail}" if detail else ""
    print(f"[{mark}] {label}{suffix}")


# ---------------------------------------------------------------------- #
# Table printing
# ---------------------------------------------------------------------- #
def _print_records(records: list[dict[str, Any]], title: str) -> None:
    rows = [
        [r["time"], r["person_name"], f"{r['confidence_score']:.1f}%", r["source"], r["status"]]
        for r in records
    ]
    _print_table(["Time", "Person", "Confidence", "Source", "Status"], rows, title)


def _print_table(headers: list[str], rows: list[list[Any]], title: str) -> None:
    print(f"\n{title}")
    if not rows:
        print("  (no records)\n")
        return
    texts = [[str(cell) for cell in row] for row in rows]
    widths = [max(len(h), *(len(r[i]) for r in texts)) for i, h in enumerate(headers)]
    line = "  ".join(h.ljust(w) for h, w in zip(headers, widths, strict=True))
    print(line)
    print("-" * len(line))
    for row in texts:
        line = "  ".join(cell.ljust(w) for cell, w in zip(row, widths, strict=True))
        print(line.rstrip())
    print(f"\n{len(rows)} row(s)\n")


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
