"""Tests for face-encoding enrolment and caching.

A fake encoder stands in for ``face_recognition`` so these tests run without
dlib or a GPU.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from attendx.encodings import (
    EnrolmentError,
    KnownFaces,
    build_known_faces,
    load_cache,
    load_known_faces,
    save_cache,
    scan_signature,
)


def _write(path: Path, content: bytes = b"img") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def _fake_encoder(path: Path) -> list[np.ndarray]:
    """Return a deterministic encoding derived from the file name."""
    if "noface" in path.name:
        return []
    if "crowd" in path.name:
        return [np.zeros(128), np.ones(128)]
    if "broken" in path.name:
        raise OSError("cannot decode")
    seed = sum(path.name.encode()) + sum(path.parent.name.encode())
    return [np.random.default_rng(seed).normal(size=128)]


@pytest.fixture
def faces_dir(tmp_path: Path) -> Path:
    root = tmp_path / "known_faces"
    _write(root / "Alice" / "a1.jpg")
    _write(root / "Alice" / "a2.PNG")
    _write(root / "Bob" / "b1.jpeg")
    _write(root / "Bob" / "noface.jpg")
    _write(root / "Bob" / "crowd.jpg")
    _write(root / "Bob" / "broken.jpg")
    _write(root / "Bob" / "empty.jpg", b"")
    _write(root / "Bob" / "notes.txt")  # ignored: not an image
    return root


def test_build_skips_unusable_images_and_reports_why(faces_dir: Path) -> None:
    faces, report = build_known_faces(faces_dir, encoder=_fake_encoder)

    assert faces.people == ["Alice", "Bob"]
    assert len(faces) == 3
    assert report.encoded == 3
    assert report.skipped == {
        "no face": 1,
        "multiple faces": 1,
        "unreadable": 1,
        "empty file": 1,
    }


def test_build_fails_when_nothing_usable(tmp_path: Path) -> None:
    _write(tmp_path / "Nobody" / "noface.jpg")
    with pytest.raises(EnrolmentError):
        build_known_faces(tmp_path, encoder=_fake_encoder)


def test_build_fails_for_missing_folder(tmp_path: Path) -> None:
    with pytest.raises(EnrolmentError):
        build_known_faces(tmp_path / "missing", encoder=_fake_encoder)


def test_signature_changes_when_photo_added_or_removed(faces_dir: Path) -> None:
    before = scan_signature(faces_dir)
    extra = _write(faces_dir / "Alice" / "new.jpg")
    assert scan_signature(faces_dir) != before

    extra.unlink()
    assert scan_signature(faces_dir) == before


def test_cache_round_trip_preserves_data(tmp_path: Path) -> None:
    faces = KnownFaces(
        encodings=np.random.default_rng(0).normal(size=(4, 128)), names=["A", "A", "B", "C"]
    )
    cache = tmp_path / "cache.npz"

    save_cache(cache, faces, signature="sig-1")
    loaded = load_cache(cache, "sig-1")

    assert loaded is not None
    np.testing.assert_allclose(loaded.encodings, faces.encodings)
    assert loaded.names == faces.names


def test_stale_cache_is_ignored(tmp_path: Path) -> None:
    faces = KnownFaces(encodings=np.zeros((1, 128)), names=["A"])
    cache = tmp_path / "cache.npz"
    save_cache(cache, faces, signature="old")

    assert load_cache(cache, "new") is None


def test_corrupt_cache_is_ignored(tmp_path: Path) -> None:
    cache = tmp_path / "cache.npz"
    cache.write_bytes(b"not a zip file")
    assert load_cache(cache, "anything") is None


def test_load_known_faces_uses_cache_until_folder_changes(faces_dir: Path, tmp_path: Path) -> None:
    cache = tmp_path / "cache.npz"
    calls = {"n": 0}

    def counting_encoder(path: Path):
        calls["n"] += 1
        return _fake_encoder(path)

    first = load_known_faces(faces_dir, cache, encoder=counting_encoder)
    encodes_after_first = calls["n"]
    second = load_known_faces(faces_dir, cache, encoder=counting_encoder)

    assert calls["n"] == encodes_after_first  # second load came from the cache
    assert first.names == second.names

    _write(faces_dir / "Carol" / "c1.jpg")
    load_known_faces(faces_dir, cache, encoder=counting_encoder)
    assert calls["n"] > encodes_after_first  # folder changed, so re-encoded


def test_force_rebuild_ignores_valid_cache(faces_dir: Path, tmp_path: Path) -> None:
    cache = tmp_path / "cache.npz"
    load_known_faces(faces_dir, cache, encoder=_fake_encoder)

    calls = {"n": 0}

    def counting_encoder(path: Path):
        calls["n"] += 1
        return _fake_encoder(path)

    load_known_faces(faces_dir, cache, force_rebuild=True, encoder=counting_encoder)
    assert calls["n"] > 0


def test_knownfaces_validates_shape() -> None:
    with pytest.raises(ValueError):
        KnownFaces(encodings=np.zeros((2, 64)), names=["A", "B"])
    with pytest.raises(ValueError):
        KnownFaces(encodings=np.zeros((2, 128)), names=["A"])
