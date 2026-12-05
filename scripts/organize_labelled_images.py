"""Sort labelled images into enrolment folders.

Takes a JSON export of image annotations (one entry per image, with the person's
name as the first annotation) and copies or moves each image into
``<destination>/<person name>/``, ready for ``attendx`` enrolment.

Expected JSON shape::

    [
        {"image": "photo_001.jpg", "annotations": ["Alice"]},
        {"image": "photo_002.jpg", "annotations": ["Bob"]}
    ]

Example::

    python scripts/organize_labelled_images.py labels.json ~/Downloads data/known_faces
    python scripts/organize_labelled_images.py labels.json ~/Downloads data/known_faces \
        --move --rename "Jayant=Jayanth"
"""

from __future__ import annotations

import argparse
import json
import logging
import shutil
import sys
from collections import Counter
from pathlib import Path

logger = logging.getLogger("organize_labelled_images")


def parse_renames(pairs: list[str]) -> dict[str, str]:
    """Turn ``["Old=New", ...]`` into a mapping, rejecting malformed entries."""
    renames: dict[str, str] = {}
    for pair in pairs:
        old, sep, new = pair.partition("=")
        if not sep or not old.strip() or not new.strip():
            raise argparse.ArgumentTypeError(f"--rename must look like OLD=NEW, got {pair!r}")
        renames[old.strip()] = new.strip()
    return renames


def organize(
    labels_file: Path,
    source_dir: Path,
    destination: Path,
    *,
    move: bool = False,
    renames: dict[str, str] | None = None,
) -> Counter[str]:
    """Copy or move labelled images into per-person folders.

    Returns:
        Counter of outcomes: ``copied``, ``moved``, ``already_present``,
        ``not_found``, ``invalid``, ``failed``.
    """
    renames = renames or {}
    outcomes: Counter[str] = Counter()

    entries = json.loads(labels_file.read_text(encoding="utf-8"))
    if not isinstance(entries, list):
        raise ValueError("Labels file must contain a JSON list")

    destination.mkdir(parents=True, exist_ok=True)

    for entry in entries:
        image_name = entry.get("image", "") if isinstance(entry, dict) else ""
        annotations = entry.get("annotations", []) if isinstance(entry, dict) else []
        if not image_name or not annotations:
            logger.warning("Skipping entry without image or annotation: %s", entry)
            outcomes["invalid"] += 1
            continue

        person = renames.get(annotations[0], annotations[0]).strip()
        if not person or "/" in person or "\\" in person or person in {".", ".."}:
            logger.warning("Skipping unsafe person name %r for %s", person, image_name)
            outcomes["invalid"] += 1
            continue

        source = source_dir / Path(image_name).name  # never escape source_dir
        if not source.is_file():
            logger.warning("Image not found: %s", image_name)
            outcomes["not_found"] += 1
            continue

        target_dir = destination / person
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / source.name

        if target.exists():
            logger.info("Already present: %s/%s", person, source.name)
            outcomes["already_present"] += 1
            continue

        try:
            if move:
                shutil.move(str(source), str(target))
                outcomes["moved"] += 1
            else:
                shutil.copy2(source, target)
                outcomes["copied"] += 1
            logger.info("%s %s -> %s/", "Moved" if move else "Copied", source.name, person)
        except OSError as exc:
            logger.error("Failed to process %s: %s", image_name, exc)
            outcomes["failed"] += 1

    return outcomes


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("labels", type=Path, help="JSON file with image annotations")
    parser.add_argument("source", type=Path, help="folder containing the images")
    parser.add_argument("destination", type=Path, help="folder to create person sub-folders in")
    parser.add_argument("--move", action="store_true", help="move instead of copy")
    parser.add_argument(
        "--rename",
        action="append",
        default=[],
        type=str,
        metavar="OLD=NEW",
        help="rename a person label (repeatable), e.g. --rename 'Jayant=Jayanth'",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s - %(message)s")
    args = build_parser().parse_args(argv)

    try:
        renames = parse_renames(args.rename)
        outcomes = organize(
            args.labels, args.source, args.destination, move=args.move, renames=renames
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        logger.error("%s", exc)
        return 1

    logger.info("Summary: %s", dict(outcomes))
    return 0 if outcomes["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
