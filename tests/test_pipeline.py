"""Integration tests for the recognition pipeline.

These use real OpenCV frames and a real SQLite database, with a fake face
detector standing in for dlib so no camera or model weights are needed.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from attendx.config import Settings
from attendx.database import AttendanceRepository
from attendx.encodings import KnownFaces
from attendx.pipeline import RecognitionPipeline, annotate
from attendx.video import SourceKind

FRAME_SHAPE = (480, 640, 3)


class FakeDetector:
    """Reports one face per frame at a fixed box, with a chosen encoding."""

    def __init__(self, encoding: np.ndarray, box=(40, 200, 200, 40)) -> None:
        self.encoding = encoding
        self.box = box  # coordinates in the *resized* frame
        self.calls = 0

    def locate(self, rgb):
        self.calls += 1
        return [self.box]

    def encode(self, rgb, locations):
        return [self.encoding for _ in locations]


class NoFaceDetector:
    def locate(self, rgb):
        return []

    def encode(self, rgb, locations):
        return []


@pytest.fixture
def known() -> KnownFaces:
    rng = np.random.default_rng(42)
    alice = rng.normal(size=128)
    bob = rng.normal(size=128)
    return KnownFaces(
        encodings=np.vstack([alice / np.linalg.norm(alice), bob / np.linalg.norm(bob)]),
        names=["Alice", "Bob"],
    )


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        known_faces_dir=tmp_path,
        cache_file=tmp_path / "c.npz",
        database_path=tmp_path / "db.sqlite",
        backup_dir=tmp_path / "bk",
        camera_index=0,
        rtsp_url=None,
        match_tolerance=0.6,
        confidence_threshold=0.6,
        db_min_confidence=50.0,
        resize_factor=0.5,
        dashboard_host="127.0.0.1",
        dashboard_port=8050,
        dashboard_debug=False,
    )


@pytest.fixture
def frame() -> np.ndarray:
    return np.zeros(FRAME_SHAPE, dtype=np.uint8)


def test_known_face_is_recognised_and_logged_once(known, settings, repo, frame) -> None:
    detector = FakeDetector(known.encodings[0])  # exactly Alice's encoding
    pipeline = RecognitionPipeline(known, settings, repo, SourceKind.WEBCAM, detector=detector)

    for _ in range(5):  # same person across many frames
        detections = pipeline.process(frame)

    assert len(detections) == 1
    assert detections[0].name == "Alice"
    assert detections[0].accepted
    assert pipeline.stats.recognized == 5
    assert pipeline.stats.logged == 1  # de-duplicated for the day
    rows = repo.get_today_attendance()
    assert [r["person_name"] for r in rows] == ["Alice"]
    assert rows[0]["source"] == "camera"


def test_boxes_are_scaled_back_to_full_frame(known, settings, repo, frame) -> None:
    detector = FakeDetector(known.encodings[0], box=(10, 100, 50, 20))
    pipeline = RecognitionPipeline(known, settings, repo, SourceKind.FILE, detector=detector)

    (detection,) = pipeline.process(frame)

    # resize_factor is 0.5, so every coordinate doubles.
    assert detection.box == (20, 200, 100, 40)


def test_stranger_is_unknown_and_not_logged(known, settings, repo, frame) -> None:
    stranger = np.random.default_rng(7).normal(size=128)
    stranger /= np.linalg.norm(stranger)
    pipeline = RecognitionPipeline(
        known, settings, repo, SourceKind.WEBCAM, detector=FakeDetector(stranger)
    )

    (detection,) = pipeline.process(frame)

    assert detection.name == "Unknown"
    assert not detection.accepted
    assert pipeline.stats.unknown == 1
    assert pipeline.stats.logged == 0
    assert repo.get_today_attendance() == []


def test_accepted_match_below_db_threshold_is_not_logged(known, settings, repo, frame) -> None:
    # Distance 0.45 gives 55% confidence: accepted (>= 30%) but below the
    # database minimum (70%), so it must be shown but not recorded.
    direction = np.random.default_rng(3).normal(size=128)
    direction /= np.linalg.norm(direction)
    drifted = known.encodings[0] + direction * 0.45
    tuned = replace(settings, confidence_threshold=0.3, db_min_confidence=70.0)
    pipeline = RecognitionPipeline(
        known, tuned, repo, SourceKind.WEBCAM, detector=FakeDetector(drifted)
    )

    (detection,) = pipeline.process(frame)

    assert detection.accepted
    assert detection.name == "Alice"
    assert 50.0 < detection.match.confidence < 60.0
    assert pipeline.stats.logged == 0
    assert repo.get_today_attendance() == []


def test_pipeline_without_repository_still_reports(known, settings, frame) -> None:
    pipeline = RecognitionPipeline(
        known, settings, None, SourceKind.WEBCAM, detector=FakeDetector(known.encodings[1])
    )
    (detection,) = pipeline.process(frame)
    assert detection.name == "Bob"
    assert pipeline.stats.logged == 0


def test_skipped_frames_reuse_last_detections(known, settings, repo, frame) -> None:
    detector = FakeDetector(known.encodings[0])
    pipeline = RecognitionPipeline(
        known, settings, repo, SourceKind.WEBCAM, process_every_n_frames=3, detector=detector
    )

    results = [pipeline.process(frame) for _ in range(6)]

    assert detector.calls == 2  # frames 1 and 4 were actually processed
    assert all(r == results[0] for r in results)


def test_no_faces_gives_no_detections(known, settings, repo, frame) -> None:
    pipeline = RecognitionPipeline(
        known, settings, repo, SourceKind.WEBCAM, detector=NoFaceDetector()
    )
    assert pipeline.process(frame) == []


def test_invalid_frame_skip_is_rejected(known, settings, repo) -> None:
    with pytest.raises(ValueError):
        RecognitionPipeline(known, settings, repo, SourceKind.WEBCAM, process_every_n_frames=0)


def test_annotate_draws_on_a_copy(known, settings, repo, frame) -> None:
    pipeline = RecognitionPipeline(
        known, settings, repo, SourceKind.WEBCAM, detector=FakeDetector(known.encodings[0])
    )
    detections = pipeline.process(frame)

    drawn = annotate(frame, detections, show_fps=24.0)

    assert drawn.shape == frame.shape
    assert drawn.sum() > 0
    assert frame.sum() == 0  # the original frame is untouched


def test_repository_type_is_respected(known, settings, tmp_path, frame) -> None:
    repo = AttendanceRepository(tmp_path / "x.db", retry_delay=0)
    pipeline = RecognitionPipeline(
        known, settings, repo, SourceKind.RTSP, detector=FakeDetector(known.encodings[0])
    )
    pipeline.process(frame)
    assert repo.get_today_attendance()[0]["source"] == "rtsp"
