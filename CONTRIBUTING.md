# Contributing

Thanks for helping improve AttendX.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pip install -e . --no-deps
```

## Before you open a pull request

```bash
ruff check src tests scripts
ruff format src tests scripts
pytest
```

CI runs the same checks on Python 3.10, 3.11 and 3.12. A pull request needs a green build.

## Guidelines

- **Keep the layers separate.** Matching rules belong in `recognition.py` and must stay
  free of I/O. Database changes belong in `database.py`. Hardware access belongs in
  `video.py`. The CLI only wires these together.
- **Test behaviour, not implementation.** New logic needs a test. Use the fake detector in
  `tests/test_pipeline.py` rather than requiring dlib or a camera.
- **No personal data in commits.** Never commit photos, databases, caches, exports or
  `.env` files. Tests create their data in `tmp_path`.
- **No pickle.** Persist arrays with `numpy.savez` and load with `allow_pickle=False`.
- **Explicit failures.** Raise `ValueError` for bad input and log a clear message at the
  command-line boundary. Do not fall back silently to a different device or setting.
- **Keep dependencies pinned.** Add new runtime packages to `requirements.txt` and
  `pyproject.toml` with exact versions, and to `requirements-dev.txt` if tests need them.
- **Update the docs.** If you change a command, environment variable or behaviour,
  update `README.md`, `.env.example` and `CHANGELOG.md` in the same pull request.

## Commit messages

Use the imperative mood and keep the summary under 72 characters, for example
`Retry database writes on lock contention`.

## Reporting security issues

Do not open a public issue for a vulnerability, especially one that exposes face data or
credentials. Contact the maintainers privately.
