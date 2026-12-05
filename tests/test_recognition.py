"""Tests for the pure face-matching logic."""

from __future__ import annotations

import numpy as np
import pytest

from attendx.recognition import (
    UNKNOWN,
    Match,
    confidence_band,
    confidence_from_distance,
    find_best_match,
    is_accepted,
)


def _unit(seed: int) -> np.ndarray:
    vector = np.random.default_rng(seed).normal(size=128)
    return vector / np.linalg.norm(vector)


@pytest.mark.parametrize(
    "distance, expected",
    [(0.0, 100.0), (0.4, 60.0), (0.6, 40.0), (1.0, 0.0), (1.5, 0.0), (-0.1, 100.0)],
)
def test_confidence_from_distance(distance: float, expected: float) -> None:
    assert confidence_from_distance(distance) == pytest.approx(expected)


def test_best_match_identifies_closest_person() -> None:
    known = np.vstack([_unit(1), _unit(2), _unit(3)])
    names = ["Alice", "Bob", "Carol"]

    match = find_best_match(known, names, known[1], tolerance=0.6)

    assert match is not None
    assert match.name == "Bob"
    assert match.within_tolerance
    assert match.distance == pytest.approx(0.0, abs=1e-9)
    assert match.confidence == pytest.approx(100.0)


def test_face_outside_tolerance_is_unknown() -> None:
    known = np.vstack([_unit(1)])
    stranger = _unit(99)

    match = find_best_match(known, ["Alice"], stranger, tolerance=0.1)

    assert match is not None
    assert match.name == UNKNOWN
    assert not match.within_tolerance


def test_no_known_faces_returns_none() -> None:
    assert find_best_match(np.empty((0, 128)), [], _unit(1), tolerance=0.6) is None


def test_mismatched_lengths_raise() -> None:
    with pytest.raises(ValueError):
        find_best_match(np.vstack([_unit(1), _unit(2)]), ["Only one"], _unit(3), 0.6)


def test_acceptance_needs_tolerance_and_confidence() -> None:
    confident = Match(name="Alice", confidence=85.0, distance=0.15, within_tolerance=True)
    weak = Match(name="Alice", confidence=55.0, distance=0.45, within_tolerance=True)
    outside = Match(name=UNKNOWN, confidence=90.0, distance=0.1, within_tolerance=False)

    assert is_accepted(confident, min_confidence=60.0)
    assert not is_accepted(weak, min_confidence=60.0)
    assert not is_accepted(outside, min_confidence=60.0)


@pytest.mark.parametrize(
    "confidence, band",
    [(95.0, "HIGH"), (80.0, "HIGH"), (79.9, "MED"), (60.0, "MED"), (59.9, "LOW"), (0.0, "LOW")],
)
def test_confidence_band(confidence: float, band: str) -> None:
    assert confidence_band(confidence) == band
