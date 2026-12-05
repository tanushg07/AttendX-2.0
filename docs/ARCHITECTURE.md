# Architecture

AttendX is organised as a small set of layers. The layers below the command-line
interface have no knowledge of each other's I/O, which keeps the matching logic and
the database testable without hardware.

```
             ┌──────────────────────────────┐
             │   cli.py  (attendx command)  │
             └──┬──────────────┬─────────┬──┘
                │              │         │
        run     ▼              ▼ dash    ▼ report/export/backup/cache/check
   ┌───────────────────┐  ┌──────────────┐  ┌────────────────────────┐
   │ pipeline.py       │  │ dashboard.py │  │ database.py            │
   │  frame → detect → │  │ (Dash app)   │  │  AttendanceRepository  │
   │  encode → match   │  └──────┬───────┘  └──────────▲─────────────┘
   └──┬─────────┬──────┘         │                     │
      │         │                └─────────────────────┘
      ▼         ▼
 video.py   recognition.py ◄── encodings.py (enrol, cache, load)
 (cv2)      (pure NumPy)       (face_recognition, numpy)
      ▲
 config.py  (settings from environment)
```

## Modules

| Module | Responsibility | Heavy dependencies |
|--------|----------------|--------------------|
| `config.py` | Reads and validates settings; redacts RTSP credentials for logs. | none |
| `recognition.py` | Distance → confidence, best-match search, acceptance rules. | numpy |
| `encodings.py` | Walks the enrolment folder, encodes photos, caches results. | face_recognition (lazy) |
| `video.py` | Opens webcam, RTSP or file; context-managed reads. | opencv |
| `pipeline.py` | Per-frame processing, per-day de-duplication, display loop. | opencv; detector injected |
| `database.py` | Schema, validated writes, queries, CSV export, backups. | stdlib `sqlite3` |
| `dashboard.py` | Web UI over the repository. | dash, plotly, pandas |
| `cli.py` | Argument parsing and orchestration. Imports heavy modules lazily. | none at import time |

## Recognition flow

1. **Enrolment.** `encodings.load_known_faces` computes a signature from the enrolment
   folder (file names, sizes, modification times). If the cached `.npz` matches the
   signature, it is loaded. Otherwise each photo is encoded, and photos without exactly
   one face are skipped and counted.
2. **Per frame.** `RecognitionPipeline.process` shrinks the frame by `resize_factor`,
   converts it to RGB, detects faces with the HOG model and encodes each one. Frames
   skipped by `process_every_n_frames` reuse the previous result.
3. **Matching.** `find_best_match` computes Euclidean distances to every enrolled
   encoding and takes the closest. A match is *accepted* when its distance is within
   `match_tolerance` and its confidence is at least `confidence_threshold`.
4. **Logging.** Accepted matches at or above `db_min_confidence` are written once per
   person per calendar day. An in-memory set avoids a database query on every frame.

## Data

Schema version is stored in `PRAGMA user_version`. A database written by a newer version
is refused rather than corrupted.

```sql
attendance_records(
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    person_name     TEXT    NOT NULL,
    confidence      REAL    NOT NULL CHECK (confidence BETWEEN 0 AND 100),
    source          TEXT    NOT NULL CHECK (source IN ('camera','rtsp','video','manual')),
    status          TEXT    NOT NULL DEFAULT 'PRESENT' CHECK (status IN ('PRESENT','ABSENT','LATE')),
    recorded_at     TEXT    NOT NULL,  -- local time, YYYY-MM-DD HH:MM:SS
    attendance_date TEXT    NOT NULL   -- local date,  YYYY-MM-DD
)
```

Timestamps are stored in **local time**, so "today" means the same thing to the
recogniser, the reports and the dashboard.

### Concurrency

The recognition process and the dashboard may use the database at the same time.
- WAL journal mode allows readers while a writer is active.
- Each operation opens a short-lived connection and runs in one transaction.
- Operations that fail with `database is locked` or `busy` are retried with backoff.
  Other errors are raised immediately.

## Caching

The encoding cache is a NumPy `.npz` archive loaded with `allow_pickle=False`. Pickle
files can execute arbitrary code when loaded, so AttendX does not use them. Writes are
atomic (temporary file, then `os.replace`), so an interrupted run cannot leave a
half-written cache.

## Design decisions

- **Detector injection.** `RecognitionPipeline` takes a `FaceDetector`. The default
  wraps `face_recognition`. Tests substitute a fake, so the pipeline is tested without
  dlib.
- **Pure matching functions.** Matching rules live in `recognition.py` with no I/O, so
  the thresholds that decide who gets recorded can be tested exhaustively.
- **Fail fast on bad configuration.** Out-of-range settings stop the program at startup
  with a message naming the variable.
- **No silent fallback.** If the requested camera or RTSP stream is unavailable, AttendX
  reports the error rather than switching to a different camera.
