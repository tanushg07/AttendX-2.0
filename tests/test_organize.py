"""Tests for the labelled-image organizer script."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from organize_labelled_images import organize, parse_renames  # noqa: E402


@pytest.fixture
def layout(tmp_path: Path):
    source = tmp_path / "downloads"
    source.mkdir()
    for name in ["p1.jpg", "p2.jpg", "p3.jpg"]:
        (source / name).write_bytes(b"img")
    labels = tmp_path / "labels.json"
    labels.write_text(
        json.dumps(
            [
                {"image": "p1.jpg", "annotations": ["Alice"]},
                {"image": "p2.jpg", "annotations": ["Jayant"]},
                {"image": "missing.jpg", "annotations": ["Bob"]},
                {"image": "", "annotations": ["Bob"]},
            ]
        ),
        encoding="utf-8",
    )
    return source, labels, tmp_path / "known_faces"


def test_copies_images_into_person_folders(layout) -> None:
    source, labels, dest = layout
    outcomes = organize(labels, source, dest)

    assert (dest / "Alice" / "p1.jpg").is_file()
    assert (source / "p1.jpg").is_file()  # copy keeps the original
    assert outcomes["copied"] == 2
    assert outcomes["not_found"] == 1
    assert outcomes["invalid"] == 1


def test_move_removes_original(layout) -> None:
    source, labels, dest = layout
    organize(labels, source, dest, move=True)
    assert not (source / "p1.jpg").exists()
    assert (dest / "Alice" / "p1.jpg").is_file()


def test_renames_are_applied(layout) -> None:
    source, labels, dest = layout
    organize(labels, source, dest, renames={"Jayant": "Jayanth"})
    assert (dest / "Jayanth" / "p2.jpg").is_file()


def test_existing_files_are_not_overwritten(layout) -> None:
    source, labels, dest = layout
    organize(labels, source, dest)
    outcomes = organize(labels, source, dest)
    assert outcomes["already_present"] == 2


def test_unsafe_person_names_are_rejected(tmp_path: Path) -> None:
    source = tmp_path / "src"
    source.mkdir()
    (source / "x.jpg").write_bytes(b"img")
    labels = tmp_path / "labels.json"
    labels.write_text(json.dumps([{"image": "x.jpg", "annotations": ["../escape"]}]))

    outcomes = organize(labels, source, tmp_path / "dest")

    assert outcomes["invalid"] == 1
    assert not (tmp_path / "escape").exists()


def test_image_path_cannot_escape_source(tmp_path: Path) -> None:
    source = tmp_path / "src"
    source.mkdir()
    (tmp_path / "secret.jpg").write_bytes(b"img")
    labels = tmp_path / "labels.json"
    labels.write_text(json.dumps([{"image": "../secret.jpg", "annotations": ["Eve"]}]))

    outcomes = organize(labels, source, tmp_path / "dest")

    assert outcomes["not_found"] == 1
    assert outcomes["copied"] == 0


def test_labels_must_be_a_list(tmp_path: Path) -> None:
    labels = tmp_path / "labels.json"
    labels.write_text(json.dumps({"not": "a list"}))
    with pytest.raises(ValueError):
        organize(labels, tmp_path, tmp_path / "dest")


@pytest.mark.parametrize("bad", ["NoEquals", "=New", "Old="])
def test_malformed_renames_are_rejected(bad: str) -> None:
    with pytest.raises(argparse.ArgumentTypeError):
        parse_renames([bad])


def test_parse_renames() -> None:
    assert parse_renames(["Jayant=Jayanth", " A = B "]) == {"Jayant": "Jayanth", "A": "B"}
