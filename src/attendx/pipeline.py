"""Real-time recognition loop: read frames, detect and match faces, log attendance."""

from __future__ import annotations

import logging
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import date
from typing import Protocol

import cv2
import numpy as np

from attendx.config import Settings
from attendx.database import AttendanceRepository
from attendx.encodings import KnownFaces
from attendx.recognition import (
    UNKNOWN,
    Match,
    confidence_band,
    find_best_match,
    is_accepted,
)
from attendx.video import SourceKind, VideoSource

logger = logging.getLogger(__name__)

Box = tuple[int, int, int, int]  # (top, right, bottom, left) in full-frame pixels


class FaceDetector(Protocol):
    """Finds faces in an RGB image and encodes them."""

    def locate(self, rgb: np.ndarray) -> list[Box]:
        """Return bounding boxes for every face in ``rgb``."""
        ...

    def encode(self, rgb: np.ndarray, locations: list[Box]) -> list[np.ndarray]:
        """Return one 128-d encoding per box, in the same order."""
        ...


class DlibFaceDetector:
    """Default detector backed by the ``face_recognition`` library (HOG model)."""

    def locate(self, rgb: np.ndarray) -> list[Box]:
        import face_recognition  # deferred: heavy native dependency

        return face_recognition.face_locations(rgb, model="hog")

    def encode(self, rgb: np.ndarray, locations: list[Box]) -> list[np.ndarray]:
        import face_recognition

        return face_recognition.face_encodings(rgb, locations) if locations else []


_BAND_COLOURS = {
    "HIGH": (0, 255, 0),
    "MED": (0, 255, 255),
    "LOW": (0, 0, 255),
}


@dataclass(frozen=True)
class Detection:
    """One face found in a frame, with its match result."""

    box: Box
    match: Match
    accepted: bool

    @property
    def name(self) -> str:
        return self.match.name if self.accepted else UNKNOWN


@dataclass
class SessionStats:
    """Counters reported when a recognition session ends."""

    frames: int = 0
    detections: int = 0
    recognized: int = 0
    unknown: int = 0
    logged: int = 0
    names_seen: set[str] = field(default_factory=set)

    @property
    def recognition_rate(self) -> float:
        return 100.0 * self.recognized / self.detections if self.detections else 0.0


class RecognitionPipeline:
    """Detects and identifies faces in frames and records attendance."""

    def __init__(
        self,
        faces: KnownFaces,
        settings: Settings,
        repository: AttendanceRepository | None,
        source_kind: SourceKind,
        process_every_n_frames: int = 1,
        detector: FaceDetector | None = None,
    ) -> None:
        if process_every_n_frames < 1:
            raise ValueError("process_every_n_frames must be >= 1")
        self._detector: FaceDetector = detector or DlibFaceDetector()
        self._faces = faces
        self._settings = settings
        self._repository = repository
        self._source_label = source_kind.attendance_source
        self._every_n = process_every_n_frames
        self._frame_index = 0
        self._last_detections: list[Detection] = []
        self._logged: set[tuple[date, str]] = set()
        self.stats = SessionStats()

    def process(self, frame: np.ndarray) -> list[Detection]:
        """Return detections for ``frame``. Skipped frames reuse the last result."""
        self._frame_index += 1
        self.stats.frames += 1
        if (self._frame_index - 1) % self._every_n != 0:
            return self._last_detections

        scale = self._settings.resize_factor
        small = cv2.resize(frame, (0, 0), fx=scale, fy=scale)
        rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)

        locations = self._detector.locate(rgb)
        encodings = self._detector.encode(rgb, locations) if locations else []

        detections: list[Detection] = []
        for location, encoding in zip(locations, encodings, strict=True):
            match = find_best_match(
                self._faces.encodings,
                self._faces.names,
                encoding,
                self._settings.match_tolerance,
            )
            if match is None:
                continue
            accepted = is_accepted(match, self._settings.confidence_threshold * 100)
            self.stats.detections += 1
            if accepted:
                self.stats.recognized += 1
                self.stats.names_seen.add(match.name)
                logger.info("[RECOGNIZED] %s (%.1f%%)", match.name, match.confidence)
                self._maybe_log(match)
            else:
                self.stats.unknown += 1
            detections.append(Detection(_scale_box(location, 1.0 / scale), match, accepted))

        self._last_detections = detections
        return detections

    def _maybe_log(self, match: Match) -> None:
        if self._repository is None or match.confidence < self._settings.db_min_confidence:
            return
        key = (date.today(), match.name)
        if key in self._logged:
            return
        if self._repository.record_once_per_day(match.name, match.confidence, self._source_label):
            logger.info("  └─ attendance recorded for %s", match.name)
            self.stats.logged += 1
        self._logged.add(key)


def annotate(
    frame: np.ndarray,
    detections: list[Detection],
    show_fps: float | None = None,
) -> np.ndarray:
    """Draw boxes, names and confidence labels on a copy of ``frame``."""
    output = frame.copy()
    font = cv2.FONT_HERSHEY_DUPLEX
    for detection in detections:
        top, right, bottom, left = detection.box
        band = confidence_band(detection.match.confidence)
        colour = _BAND_COLOURS[band]

        cv2.rectangle(output, (left, top), (right, bottom), colour, 2)
        cv2.rectangle(output, (left, bottom), (right, bottom + 60), colour, cv2.FILLED)
        label = detection.name if len(detection.name) <= 15 else detection.name[:12] + "..."
        cv2.putText(output, label, (left + 6, bottom + 20), font, 0.6, (0, 0, 0), 1)
        cv2.putText(
            output,
            f"{detection.match.confidence:.1f}% ({band})",
            (left + 6, bottom + 45),
            font,
            0.5,
            (0, 0, 0),
            1,
        )

    if show_fps is not None:
        cv2.rectangle(output, (10, 10), (200, 50), (0, 0, 0), cv2.FILLED)
        cv2.putText(
            output, f"FPS: {show_fps:.1f}", (15, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2
        )
    return output


def run_session(
    source: VideoSource,
    pipeline: RecognitionPipeline,
    *,
    headless: bool = False,
    show_fps: bool = True,
    window_title: str = "AttendX",
) -> SessionStats:
    """Process frames from ``source`` until it ends or the user presses q/Esc."""
    fps_history: deque[float] = deque(maxlen=30)
    if not headless:
        cv2.namedWindow(window_title, cv2.WINDOW_NORMAL)

    try:
        while source.is_open():
            started = time.perf_counter()
            ok, frame = source.read()
            if not ok or frame is None:
                if source.kind is SourceKind.FILE:
                    logger.info("End of video file")
                    break
                logger.warning("Failed to read frame; retrying")
                time.sleep(0.1)
                continue

            detections = pipeline.process(frame)

            if headless:
                continue

            elapsed = time.perf_counter() - started
            if elapsed > 0:
                fps_history.append(1.0 / elapsed)
            fps = float(np.mean(fps_history)) if show_fps and fps_history else None
            cv2.imshow(window_title, annotate(frame, detections, fps))
            if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                logger.info("Stopped by user")
                break
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    finally:
        if not headless:
            cv2.destroyAllWindows()

    return pipeline.stats


def _scale_box(location: tuple[int, int, int, int], factor: float) -> Box:
    top, right, bottom, left = location
    return (int(top * factor), int(right * factor), int(bottom * factor), int(left * factor))
