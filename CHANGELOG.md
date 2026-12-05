# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/).

## [2.1.0] - Restructure

This release reorganises the project into a single installable package with
one command-line entry point, a test suite and continuous integration. It also
fixes several defects in 2.0.0.

### Fixed
- Webcam and video-file recognitions were never saved. The source name passed
  by the recogniser (`webcam`, `file`) was rejected by the database.
- Database operations that hit a lock raised `RuntimeError: generator didn't
  stop after throw()` instead of retrying. Retry now wraps whole operations.
- The dashboard listened on `0.0.0.0` with the Werkzeug debugger enabled, which
  exposed an interactive debugger to the local network. It now binds to
  `127.0.0.1` with debug off unless configured otherwise.
- Stale encoding caches were not detected when a photo was deleted. The cache is
  now keyed on the full folder contents.
- `face_recognition_system.py` called the recognition loop with arguments that
  did not match its signature.

### Security
- The encoding cache is now a NumPy `.npz` file loaded without pickle. Loading a
  pickle can execute code.
- RTSP credentials are redacted in logs and error messages.
- Personal data (`data/`, photos, databases, CSV exports) is excluded by
  `.gitignore`.

### Changed
- All functionality is available through `attendx <command>`. Replaced scripts:

  | Old file | New command |
  |----------|-------------|
  | `face_system.py` | `attendx run` |
  | `dashboard.py` | `attendx dashboard` |
  | `manage_attendance.py` | `attendx report`, `attendx export`, `attendx backup` |
  | `manage_cache.py` | `attendx cache` |
  | `system_check.py` | `attendx check` |
  | `attendance_database.py` | `attendx.database` |
  | `encoding_cache.py`, `load_face_encodings.py` | `attendx.encodings` |
  | `organize_images.py` | `scripts/organize_labelled_images.py` (arguments instead of hard-coded paths) |

- Attendance is recorded once per person per calendar day. Previously it was once
  per process session, so restarting created duplicates.
- Timestamps are stored in local time. Previously SQLite's UTC default was used.
- Attendance logging is enabled by default. Use `--no-log` to disable it.
- A photo with several faces is skipped with a warning. Previously the first face
  was used.
- If the RTSP stream cannot be opened, `run` fails. It no longer falls back to a webcam.
- Configuration is validated at startup, and out-of-range values produce a clear error.
- Settings are read from `ATTENDX_*` environment variables documented in `.env.example`.
- Database schema is versioned with `PRAGMA user_version`.

### Removed
- `realtime_face_recognition.py`: a duplicate recognition engine superseded by
  `attendx.pipeline`.
- `face_recognition_system.py`: broken, see Fixed.
- `integration_test.py`, `webcam_test.py`: replaced by the automated test suite and
  `attendx check`.
- Nine overlapping documentation files, replaced by `README.md` and `docs/`.
- Committed generated files: `__pycache__/`, `attendance.db`,
  `face_encodings_cache.pkl`.

### Added
- Test suite (`pytest`) covering the database, matching rules, configuration,
  encoding cache, recognition pipeline, CLI and the organizer script.
- GitHub Actions workflow: lint, format check, tests on Python 3.10–3.12, and a
  package build.
- `pyproject.toml` with packaging metadata and tool configuration.
- `docs/ARCHITECTURE.md` and `docs/PRIVACY.md`.

## [2.0.0]

Initial combined release: real-time recognition, SQLite attendance logging, Dash
dashboard and command-line tools.
