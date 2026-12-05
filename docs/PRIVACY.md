# Privacy and biometric data

AttendX stores and processes **biometric data**: numerical face encodings derived from
photographs, plus records showing when named people were seen. In many jurisdictions this
data is specially protected. Examples include the GDPR (EU/UK), Illinois BIPA (US), and
various national laws. This document describes what the software does. It is not legal
advice. Before you deploy AttendX, consult someone qualified in your jurisdiction.

## What is stored, and where

| Data | Location | Contains |
|------|----------|----------|
| Enrolment photos | `data/known_faces/<name>/` | Images of identifiable people |
| Encoding cache | `data/encodings_cache.npz` | 128 numbers per photo, derived from faces |
| Attendance records | `data/attendance.db` | Name, time, date, confidence, source |
| Backups | `data/backups/` | Copies of the attendance database |
| Exports | wherever you write them | CSV copies of attendance |
| Logs | stdout, or the file given with `--log-file` | Names and confidence scores |

Everything is local. AttendX makes no network calls except to the cameras and streams
you configure. It does not upload data anywhere.

## Built-in protections

- The `data/` folder and common personal-data formats are excluded by `.gitignore`.
- Dashboard binds to `127.0.0.1` by default. Debug mode is off by default.
- RTSP passwords are redacted in log messages and error text.
- The encoding cache uses a format that cannot execute code when loaded.

## Your responsibilities

1. **Lawful basis and notice.** Tell people they are being recognised, why, and how
   long the data is kept. Obtain consent where the law requires it.
2. **Enrolment only with consent.** Only enrol people who have agreed, and keep the
   enrolment photos to what is needed.
3. **Access control.** Restrict who can read the database, the dashboard, the
   `data/` folder and the camera feed. Use a reverse proxy with authentication if the
   dashboard is reachable from other machines.
4. **Retention.** Decide how long records are kept and delete them when that period
   ends. For example: `attendx backup --prune-days 30` removes old backups, but you
   must also delete old records from the database.
5. **Erasure requests.** To remove a person, delete their `data/known_faces/<name>/`
   folder, run `attendx cache rebuild`, and delete their rows from `attendance.db`.
6. **Security.** Keep the host machine patched, encrypt disks that hold `data/`, and
   store camera credentials in `.env` or a secret manager, not in source control.
7. **Accuracy and fairness.** Face recognition makes errors, and error rates can vary
   between groups of people. Do not use AttendX as the sole basis for decisions with
   serious consequences for individuals.
