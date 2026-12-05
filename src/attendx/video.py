"""Video input sources: local webcam, RTSP/IP camera, or a recorded file."""

from __future__ import annotations

import logging
from enum import Enum
from pathlib import Path
from types import TracebackType
from typing import Any

import cv2
import numpy as np

from attendx.config import redact_url

logger = logging.getLogger(__name__)

WEBCAM_WIDTH = 1280
WEBCAM_HEIGHT = 720
RTSP_BUFFER_SIZE = 3  # small buffer keeps latency low on network streams


class SourceKind(str, Enum):
    """Kinds of video input, with the label used for attendance records."""

    WEBCAM = "webcam"
    RTSP = "rtsp"
    FILE = "file"

    @property
    def attendance_source(self) -> str:
        """Value stored in the ``source`` column of attendance records."""
        return {"webcam": "camera", "rtsp": "rtsp", "file": "video"}[self.value]


class VideoSourceError(RuntimeError):
    """Raised when a video source cannot be opened or read."""


class VideoSource:
    """Context-managed wrapper around ``cv2.VideoCapture``.

    Example::

        with VideoSource.webcam(0) as source:
            ok, frame = source.read()
    """

    def __init__(self, kind: SourceKind, target: str | int, capture: Any, label: str) -> None:
        self.kind = kind
        self.target = target
        self.label = label
        self._capture = capture

    # ------------------------------------------------------------------ #
    # Constructors
    # ------------------------------------------------------------------ #
    @classmethod
    def webcam(cls, index: int = 0) -> VideoSource:
        capture = cv2.VideoCapture(index)
        if not capture.isOpened():
            capture.release()
            raise VideoSourceError(f"Could not open webcam {index}")
        capture.set(cv2.CAP_PROP_FRAME_WIDTH, WEBCAM_WIDTH)
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, WEBCAM_HEIGHT)
        logger.info("Opened webcam %d", index)
        return cls(SourceKind.WEBCAM, index, capture, f"webcam {index}")

    @classmethod
    def rtsp(cls, url: str) -> VideoSource:
        capture = cv2.VideoCapture(url, cv2.CAP_FFMPEG)
        capture.set(cv2.CAP_PROP_BUFFERSIZE, RTSP_BUFFER_SIZE)
        if not capture.isOpened():
            capture.release()
            raise VideoSourceError(f"Could not connect to RTSP stream {redact_url(url)}")
        source = cls(SourceKind.RTSP, url, capture, redact_url(url))
        ok, _ = capture.read()
        if not ok:
            source.close()
            raise VideoSourceError(f"Connected to {redact_url(url)} but could not read frames")
        logger.info("Connected to RTSP stream %s", redact_url(url))
        return source

    @classmethod
    def file(cls, path: str | Path) -> VideoSource:
        file_path = Path(path)
        if not file_path.is_file():
            raise VideoSourceError(f"Video file not found: {file_path}")
        capture = cv2.VideoCapture(str(file_path))
        if not capture.isOpened():
            capture.release()
            raise VideoSourceError(f"Could not open video file {file_path}")
        logger.info("Opened video file %s", file_path)
        return cls(SourceKind.FILE, str(file_path), capture, file_path.name)

    # ------------------------------------------------------------------ #
    # Operations
    # ------------------------------------------------------------------ #
    def read(self) -> tuple[bool, np.ndarray | None]:
        return self._capture.read()

    def is_open(self) -> bool:
        return self._capture.isOpened()

    def close(self) -> None:
        self._capture.release()

    def __enter__(self) -> VideoSource:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()
