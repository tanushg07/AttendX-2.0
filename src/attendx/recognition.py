"""Face matching logic.

These functions operate on plain NumPy arrays so they can be tested without a
camera or the ``face_recognition`` package installed.

Terminology
-----------
*distance*    Euclidean distance between two 128-d face encodings. 0 means
              identical; smaller is more similar.
*tolerance*   Largest distance still considered the same person (default 0.6).
*confidence*  Percentage score derived from distance: ``(1 - distance) * 100``.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

UNKNOWN = "Unknown"


@dataclass(frozen=True)
class Match:
    """Result of comparing one detected face with the known faces."""

    name: str
    confidence: float  # 0-100
    distance: float
    within_tolerance: bool


def confidence_from_distance(distance: float) -> float:
    """Convert a face distance into a 0-100 confidence percentage."""
    return float(min(100.0, max(0.0, (1.0 - distance) * 100.0)))


def find_best_match(
    known_encodings: np.ndarray,
    known_names: Sequence[str],
    encoding: np.ndarray,
    tolerance: float,
) -> Match | None:
    """Compare one encoding against all known encodings.

    Args:
        known_encodings: Array of shape ``(N, 128)``.
        known_names: Name for each row of ``known_encodings``.
        encoding: A single encoding of shape ``(128,)``.
        tolerance: Maximum distance accepted as the same person.

    Returns:
        The closest match, or ``None`` if there are no known faces.
    """
    if len(known_names) == 0:
        return None
    if known_encodings.shape[0] != len(known_names):
        raise ValueError("known_encodings and known_names have different lengths")

    distances = np.linalg.norm(known_encodings - encoding, axis=1)
    best_index = int(np.argmin(distances))
    distance = float(distances[best_index])
    within = distance <= tolerance

    return Match(
        name=known_names[best_index] if within else UNKNOWN,
        confidence=confidence_from_distance(distance),
        distance=distance,
        within_tolerance=within,
    )


def is_accepted(match: Match, min_confidence: float) -> bool:
    """Return True if a match is both within tolerance and confident enough.

    Args:
        match: The match to evaluate.
        min_confidence: Required confidence as a percentage (0-100).
    """
    return match.within_tolerance and match.confidence >= min_confidence


def confidence_band(confidence: float) -> str:
    """Classify confidence as HIGH, MED or LOW for display purposes."""
    if confidence >= 80.0:
        return "HIGH"
    if confidence >= 60.0:
        return "MED"
    return "LOW"
