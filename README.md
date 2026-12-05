# AttendX

Face recognition attendance tracking. AttendX watches a webcam, an RTSP/IP camera
or a recorded video, recognises enrolled people, records attendance in a local
SQLite database, and shows the results on a live web dashboard.

> **Personal data.** AttendX processes biometric data. Read [PRIVACY.md](docs/PRIVACY.md)
> before deploying it, and check the rules that apply where you operate.

---

## Features

- **Three video sources:** local webcam, RTSP / IP camera, or a video file.
- **Accurate matching:** 128-d face encodings with a tunable tolerance and confidence threshold.
- **One record per person per day,** so repeated sightings do not inflate attendance.
- **Local-first storage:** SQLite with WAL, retry on lock, and consistent backups.
- **Live dashboard:** charts, per-person statistics and CSV export (Plotly / Dash).
- **Single command-line tool** for running, reporting, exporting, backing up and diagnosing.
- **Safe by default:** dashboard bound to `127.0.0.1`, no pickle files, credentials redacted from logs.

## Requirements

- Python **3.10 – 3.12**
- A webcam or RTSP camera
- For `face-recognition` / `dlib`: a C++ toolchain and CMake
  (see [Installation](#installation))

## Quick start

```bash
# 1. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 2. Install dependencies and the attendx command
pip install -r requirements.txt
pip install -e . --no-deps

# 3. Enrol people (one folder per person, 3-10 clear photos each)
mkdir -p data/known_faces/Alice
# copy photos of Alice into data/known_faces/Alice/

# 4. Check the setup
attendx check

# 5. Start recognition and the dashboard
attendx run                 # webcam 0; press q to stop
attendx dashboard           # open http://127.0.0.1:8050
```

On Windows you can start both processes in separate windows with
`scripts\start_system.bat`.

## Installation

### Windows

1. Install [Python 3.10–3.12](https://www.python.org/downloads/) and tick *Add to PATH*.
2. Install [Visual Studio Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/)
   with the *Desktop development with C++* workload, and [CMake](https://cmake.org/download/).
3. Install the Python dependencies:
   ```powershell
   pip install -r requirements.txt
   ```

If dlib fails to compile, install a prebuilt wheel of `dlib` for your Python version.

### macOS

```bash
brew install cmake
pip install -r requirements.txt
```

### Linux (Debian / Ubuntu)

```bash
sudo apt-get update
sudo apt-get install build-essential cmake libopenblas-dev liblapack-dev \
                     libx11-dev libgtk-3-dev python3-dev
pip install -r requirements.txt
```

## Usage

All functionality is available through the `attendx` command. Run `attendx --help`
or `attendx <command> --help` for full options.

| Command | Purpose | Example |
|---------|---------|---------|
| `run` | Recognise faces and log attendance | `attendx run --rtsp rtsp://…` |
| `dashboard` | Start the web dashboard | `attendx dashboard --port 8050` |
| `report today` | Today's records | `attendx report today` |
| `report date` | Records for one date | `attendx report date 2026-03-02` |
| `report person` | Statistics for one person | `attendx report person Alice` |
| `report people` | Everyone with at least one record | `attendx report people` |
| `report summary` | Per-day totals over a period | `attendx report summary --days 14` |
| `export` | Write one day to CSV | `attendx export --date 2026-03-02 --output out.csv` |
| `backup` | Snapshot the database | `attendx backup --prune-days 30` |
| `cache` | Inspect / rebuild / clear encodings | `attendx cache rebuild` |
| `check` | Verify installation and enrolment | `attendx check` |

### Video sources

```bash
attendx run                              # default webcam (index 0)
attendx run --camera 1                   # a different webcam
attendx run --rtsp rtsp://user:pass@192.168.1.10:554/stream1
attendx run --video recording.mp4        # process a file
attendx run --headless                   # no window, e.g. on a server
attendx run --no-log                     # recognise without writing records
```

If you set `ATTENDX_RTSP_URL`, `attendx run` uses it when no other source is given.
If the stream cannot be opened, AttendX stops with an error. It does **not** silently
switch to another camera.

### Tuning recognition

| Option | Environment variable | Default | Meaning |
|--------|----------------------|---------|---------|
| `--tolerance` | `ATTENDX_MATCH_TOLERANCE` | `0.6` | Largest face distance treated as the same person. Lower is stricter. |
| `--threshold` | `ATTENDX_CONFIDENCE_THRESHOLD` | `0.6` | Minimum confidence (0–1) to accept a match. |
| `--db-min-confidence` | `ATTENDX_DB_MIN_CONFIDENCE` | `50` | Minimum confidence (%) to write an attendance record. |
| — | `ATTENDX_RESIZE_FACTOR` | `0.25` | Frame shrink factor for speed. Larger is slower but more accurate at distance. |

Confidence is derived from distance as `(1 - distance) × 100`.

If a person is recognised too often, lower the tolerance. If genuine people are shown
as *Unknown*, add more and clearer enrolment photos before loosening the threshold.

### Reports and exports

```bash
attendx report today
attendx report summary --days 7
attendx export --date 2026-03-02 --output exports/2026-03-02.csv
```

## Configuration

Settings come from environment variables. Copy `.env.example` to `.env` and
uncomment what you need. Your shell or service manager must load the file, since
AttendX reads the environment directly.

| Variable | Default | Description |
|----------|---------|-------------|
| `ATTENDX_KNOWN_FACES_DIR` | `data/known_faces` | Enrolment photos, one folder per person |
| `ATTENDX_CACHE_FILE` | `data/encodings_cache.npz` | Encoding cache |
| `ATTENDX_DB_PATH` | `data/attendance.db` | Attendance database |
| `ATTENDX_BACKUP_DIR` | `data/backups` | Backup folder |
| `ATTENDX_CAMERA_INDEX` | `0` | Webcam index |
| `ATTENDX_RTSP_URL` | *(unset)* | RTSP stream URL |
| `ATTENDX_MATCH_TOLERANCE` | `0.6` | See [Tuning recognition](#tuning-recognition) |
| `ATTENDX_CONFIDENCE_THRESHOLD` | `0.6` | See [Tuning recognition](#tuning-recognition) |
| `ATTENDX_DB_MIN_CONFIDENCE` | `50` | See [Tuning recognition](#tuning-recognition) |
| `ATTENDX_RESIZE_FACTOR` | `0.25` | See [Tuning recognition](#tuning-recognition) |
| `ATTENDX_DASHBOARD_HOST` | `127.0.0.1` | Dashboard bind address |
| `ATTENDX_DASHBOARD_PORT` | `8050` | Dashboard port |
| `ATTENDX_DASHBOARD_DEBUG` | `false` | Dash debug mode. Never enable on a network-facing host. |

Invalid values are rejected at startup with a message naming the variable.

## Enrolment

Each person gets a folder under `data/known_faces/`. The folder name is the name
shown in reports and on the dashboard.

- Use **3–10 photos** per person with good lighting and a clear view of the face.
- Each photo must contain **exactly one face**. Photos with several faces are skipped.
- Supported formats: JPG, PNG, BMP.
- Very large photos are slow to encode, often several seconds each. Resize them first if
  enrolment takes too long.
- After adding or changing photos, nothing else is needed. AttendX detects the change
  and re-encodes on the next run. `attendx cache rebuild` forces it immediately.

`attendx cache info` shows how many photos each person has once the cache is current.

## Dashboard

`attendx dashboard` serves the dashboard at `http://127.0.0.1:8050` by default.
It shows today's totals, a live recognition feed, daily and hourly charts,
confidence distribution, a filterable record table, per-person statistics and CSV export.

To reach it from another machine, set `ATTENDX_DASHBOARD_HOST=0.0.0.0` *and* put it
behind authentication and a firewall or reverse proxy. The dashboard has no login of
its own.

## Project layout

```
AttendX/
├── src/attendx/          Application package
│   ├── cli.py            Command-line interface (entry point: `attendx`)
│   ├── config.py         Settings from environment variables
│   ├── database.py       SQLite repository for attendance records
│   ├── encodings.py      Enrolment, encoding cache
│   ├── recognition.py    Pure matching logic (no camera needed)
│   ├── pipeline.py       Frame processing and recognition loop
│   ├── video.py          Webcam / RTSP / file sources
│   ├── dashboard.py      Plotly/Dash web dashboard
│   └── logging_config.py Logging setup
├── tests/                Unit and integration tests
├── scripts/              Windows launcher
├── docs/                 Architecture and privacy notes
├── data/                 Local data (git-ignored; see data/README.md)
└── .github/workflows/    Continuous integration
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for how the parts fit together.

## Development

```bash
pip install -r requirements-dev.txt
pip install -e . --no-deps

pytest                       # run the test suite
ruff check src tests         # lint
ruff format src tests        # format
```

The tests do not need a camera, dlib or any face photos. The face detector is
injected, so the pipeline is tested with real OpenCV frames and a fake detector.

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Troubleshooting

| Symptom | Cause and fix |
|---------|---------------|
| `Missing dependency: No module named 'face_recognition'` | Run `pip install -r requirements.txt` in the active environment. |
| `Could not open webcam 0` | Another app is using the camera, or the index is wrong. Try `--camera 1`. |
| `Could not connect to RTSP stream rtsp://***@…` | Check the URL, credentials, network and that the camera allows RTSP. |
| `No usable face images found` | Each photo must contain one clearly visible face. Run `attendx cache rebuild` to see which were skipped and why. |
| Everyone shows as *Unknown* | Add more enrolment photos, check lighting, or raise `--tolerance` slightly. |
| `No module named 'pkg_resources'` | Install `setuptools<70`. Newer setuptools removed the module that `face_recognition_models` imports. |
| `database is locked` warnings | Normal while the dashboard and recognition run together. AttendX retries automatically. |
| Dashboard shows no data | Make sure `run` uses the same database as the dashboard (`ATTENDX_DB_PATH`). |

Run `attendx check` first. It reports most setup problems in one place.

## Licence

No licence has been selected yet. All rights are reserved by the copyright holder
until a licence is added.
