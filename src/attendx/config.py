"""Application configuration.

Settings are read from environment variables (optionally set in a ``.env``
file that your shell or service manager loads). Every value has a safe default,
so the application runs out of the box.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    """Immutable runtime configuration."""

    known_faces_dir: Path
    cache_file: Path
    database_path: Path
    backup_dir: Path
    camera_index: int
    rtsp_url: str | None
    match_tolerance: float
    confidence_threshold: float
    db_min_confidence: float
    resize_factor: float
    dashboard_host: str
    dashboard_port: int
    dashboard_debug: bool

    @classmethod
    def from_env(cls, root: Path = PROJECT_ROOT) -> Settings:
        """Build settings from environment variables relative to ``root``."""
        data = root / "data"
        settings = cls(
            known_faces_dir=_path_env("ATTENDX_KNOWN_FACES_DIR", data / "known_faces", root),
            cache_file=_path_env("ATTENDX_CACHE_FILE", data / "encodings_cache.npz", root),
            database_path=_path_env("ATTENDX_DB_PATH", data / "attendance.db", root),
            backup_dir=_path_env("ATTENDX_BACKUP_DIR", data / "backups", root),
            camera_index=_int_env("ATTENDX_CAMERA_INDEX", 0),
            rtsp_url=os.getenv("ATTENDX_RTSP_URL") or None,
            match_tolerance=_float_env("ATTENDX_MATCH_TOLERANCE", 0.6),
            confidence_threshold=_float_env("ATTENDX_CONFIDENCE_THRESHOLD", 0.6),
            db_min_confidence=_float_env("ATTENDX_DB_MIN_CONFIDENCE", 50.0),
            resize_factor=_float_env("ATTENDX_RESIZE_FACTOR", 0.25),
            dashboard_host=os.getenv("ATTENDX_DASHBOARD_HOST", "127.0.0.1"),
            dashboard_port=_int_env("ATTENDX_DASHBOARD_PORT", 8050),
            dashboard_debug=_bool_env("ATTENDX_DASHBOARD_DEBUG", False),
        )
        settings.validate()
        return settings

    def validate(self) -> None:
        """Raise ``ValueError`` if any setting is out of range."""
        _check_range("match_tolerance", self.match_tolerance, 0.0, 1.0)
        _check_range("confidence_threshold", self.confidence_threshold, 0.0, 1.0)
        _check_range("db_min_confidence", self.db_min_confidence, 0.0, 100.0)
        _check_range("resize_factor", self.resize_factor, 0.05, 1.0)
        _check_range("dashboard_port", self.dashboard_port, 1, 65535)
        if self.camera_index < 0:
            raise ValueError("camera_index must be >= 0")
        if self.rtsp_url and not is_supported_stream_url(self.rtsp_url):
            raise ValueError("ATTENDX_RTSP_URL must start with rtsp:// or rtsps://")


def is_supported_stream_url(url: str) -> bool:
    """Return True for RTSP(S) URLs, the only network stream type supported."""
    return url.startswith(("rtsp://", "rtsps://"))


def redact_url(url: str) -> str:
    """Remove credentials from a URL so it is safe to write to logs."""
    parts = urlsplit(url)
    if not parts.password and not parts.username:
        return url
    host = parts.hostname or ""
    if parts.port:
        host = f"{host}:{parts.port}"
    return urlunsplit((parts.scheme, f"***@{host}", parts.path, parts.query, parts.fragment))


def _path_env(name: str, default: Path, root: Path) -> Path:
    raw = os.getenv(name)
    if not raw:
        return default
    path = Path(raw).expanduser()
    return path if path.is_absolute() else (root / path).resolve()


def _int_env(name: str, default: int) -> int:
    return _parse_env(name, default, int)


def _float_env(name: str, default: float) -> float:
    return _parse_env(name, default, float)


def _parse_env(name: str, default, parser):
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return parser(raw.strip())
    except ValueError as exc:
        raise ValueError(f"{name} must be a valid {parser.__name__}, got {raw!r}") from exc


def _bool_env(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    value = raw.strip().lower()
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} must be true/false, got {raw!r}")


def _check_range(name: str, value: float, low: float, high: float) -> None:
    if not low <= value <= high:
        raise ValueError(f"{name} must be between {low} and {high}, got {value}")
