# Data directory

This folder holds **personal data**. Nothing in it is committed to version control
(see `.gitignore`).

| Path | Contents | Created by |
|------|----------|------------|
| `known_faces/<Person Name>/*.jpg` | Enrolment photos, one folder per person | You |
| `encodings_cache.npz` | Cached face encodings | `attendx run` / `attendx cache` |
| `attendance.db` | Attendance records (SQLite) | `attendx run` |
| `backups/` | Database backups | `attendx backup` |

## Enrolling a person

1. Create a folder named after the person, e.g. `known_faces/Alice/`.
2. Add 3-10 clear, well-lit photos of **only that person**, facing the camera.
   Photos containing several faces are skipped.
3. Run `attendx cache rebuild` to check that the photos are usable.
