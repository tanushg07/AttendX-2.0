"""Tests for configuration loading and URL redaction."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from attendx.config import Settings, is_supported_stream_url, redact_url


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    for key in [k for k in os.environ if k.startswith("ATTENDX_")]:
        monkeypatch.delenv(key, raising=False)
    return monkeypatch


def test_defaults_are_safe(clean_env, tmp_path: Path) -> None:
    settings = Settings.from_env(root=tmp_path)

    assert settings.dashboard_host == "127.0.0.1"
    assert settings.dashboard_debug is False
    assert settings.database_path == tmp_path / "data" / "attendance.db"
    assert settings.known_faces_dir == tmp_path / "data" / "known_faces"


def test_env_overrides_are_applied(clean_env, tmp_path: Path) -> None:
    clean_env.setenv("ATTENDX_CAMERA_INDEX", "2")
    clean_env.setenv("ATTENDX_MATCH_TOLERANCE", "0.5")
    clean_env.setenv("ATTENDX_DASHBOARD_DEBUG", "yes")
    clean_env.setenv("ATTENDX_DB_PATH", "custom/records.db")

    settings = Settings.from_env(root=tmp_path)

    assert settings.camera_index == 2
    assert settings.match_tolerance == pytest.approx(0.5)
    assert settings.dashboard_debug is True
    assert settings.database_path == tmp_path / "custom" / "records.db"


@pytest.mark.parametrize(
    "name, value",
    [
        ("ATTENDX_MATCH_TOLERANCE", "1.5"),
        ("ATTENDX_CAMERA_INDEX", "-1"),
        ("ATTENDX_DASHBOARD_PORT", "70000"),
        ("ATTENDX_RTSP_URL", "http://example.com/stream"),
    ],
)
def test_out_of_range_values_fail_fast(clean_env, tmp_path: Path, name: str, value: str) -> None:
    clean_env.setenv(name, value)
    with pytest.raises(ValueError):
        Settings.from_env(root=tmp_path)


def test_non_numeric_value_is_reported_clearly(clean_env, tmp_path: Path) -> None:
    clean_env.setenv("ATTENDX_CAMERA_INDEX", "front")
    with pytest.raises(ValueError, match="ATTENDX_CAMERA_INDEX"):
        Settings.from_env(root=tmp_path)


def test_invalid_boolean_is_rejected(clean_env, tmp_path: Path) -> None:
    clean_env.setenv("ATTENDX_DASHBOARD_DEBUG", "maybe")
    with pytest.raises(ValueError, match="true/false"):
        Settings.from_env(root=tmp_path)


def test_redact_url_removes_credentials() -> None:
    assert redact_url("rtsp://admin:s3cret@192.168.1.10:554/stream") == (
        "rtsp://***@192.168.1.10:554/stream"
    )
    assert "s3cret" not in redact_url("rtsp://admin:s3cret@cam.local/live")


def test_redact_url_leaves_credential_free_urls_alone() -> None:
    url = "rtsp://192.168.1.10:554/stream"
    assert redact_url(url) == url


@pytest.mark.parametrize(
    "url, expected",
    [("rtsp://x", True), ("rtsps://x", True), ("http://x", False), ("", False)],
)
def test_stream_url_scheme(url: str, expected: bool) -> None:
    assert is_supported_stream_url(url) is expected
