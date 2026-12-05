"""Build, cache and load face encodings for enrolled people.

The known-faces folder is organised as one sub-folder per person::

    data/known_faces/
        Alice/  photo1.jpg photo2.png ...
        Bob/    photo1.jpg ...

Encodings are cached in a ``.npz`` file. The cache is considered valid only
while the folder's contents (file names, sizes and modification times) are
unchanged, so adding, replacing or deleting a photo triggers a rebuild.

Caches are stored as NumPy arrays with ``allow_pickle=False``, so loading one
can never execute code.
"""

from __future__ import annotations

import hashlib
import logging
import os
import tempfile
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

logger = logging.getLogger(__name__)

ENCODING_DIM = 128
IMAGE_EXTENSIONS: frozenset[str] = frozenset({".jpg", ".jpeg", ".png", ".bmp"})
MAX_IMAGE_BYTES = 50 * 1024 * 1024

# An encoder takes an image path and returns one 128-d encoding per detected face.
Encoder = Callable[[Path], list[np.ndarray]]


class EnrolmentError(RuntimeError):
    """Raised when no usable face encodings can be produced."""


@dataclass(frozen=True)
class KnownFaces:
    """Encodings for every enrolled face, aligned with ``names``."""

    encodings: np.ndarray  # shape (N, 128)
    names: list[str]

    def __post_init__(self) -> None:
        if self.encodings.ndim != 2 or self.encodings.shape[1] != ENCODING_DIM:
            raise ValueError(f"encodings must have shape (N, {ENCODING_DIM})")
        if self.encodings.shape[0] != len(self.names):
            raise ValueError("encodings and names must have the same length")

    @property
    def people(self) -> list[str]:
        return sorted(set(self.names))

    def __len__(self) -> int:
        return len(self.names)


@dataclass
class BuildReport:
    """Counts describing how a folder was processed."""

    images_seen: int = 0
    encoded: int = 0
    skipped: dict[str, int] = field(default_factory=dict)

    def skip(self, reason: str) -> None:
        self.skipped[reason] = self.skipped.get(reason, 0) + 1


def default_encoder(image_path: Path) -> list[np.ndarray]:
    """Encode faces using the ``face_recognition`` library (imported lazily)."""
    import face_recognition  # heavy import, deferred until encoding is needed

    image = face_recognition.load_image_file(str(image_path))
    return face_recognition.face_encodings(image)


def iter_image_files(folder: Path) -> Iterable[tuple[str, Path]]:
    """Yield ``(person_name, image_path)`` pairs in a stable order."""
    for person_dir in sorted(p for p in folder.iterdir() if p.is_dir()):
        for image_path in sorted(person_dir.iterdir()):
            if image_path.is_file() and image_path.suffix.lower() in IMAGE_EXTENSIONS:
                yield person_dir.name, image_path


def scan_signature(folder: Path) -> str:
    """Fingerprint the folder's image files so cache staleness can be detected."""
    digest = hashlib.sha256()
    if not folder.is_dir():
        return digest.hexdigest()
    for person, image_path in iter_image_files(folder):
        stat = image_path.stat()
        entry = f"{person}/{image_path.name}:{stat.st_size}:{stat.st_mtime_ns}\n"
        digest.update(entry.encode("utf-8"))
    return digest.hexdigest()


def build_known_faces(
    folder: Path,
    encoder: Encoder = default_encoder,
) -> tuple[KnownFaces, BuildReport]:
    """Encode every usable image in ``folder``.

    Images are skipped (and counted in the report) when they are empty, too
    large, unreadable, contain no face, or contain several faces. Several faces
    are skipped rather than guessed, so enrolment photos should show one person.
    """
    report = BuildReport()
    encodings: list[np.ndarray] = []
    names: list[str] = []

    if not folder.is_dir():
        raise EnrolmentError(f"Known faces folder not found: {folder}")

    for person, image_path in iter_image_files(folder):
        report.images_seen += 1
        size = image_path.stat().st_size
        if size == 0:
            report.skip("empty file")
            continue
        if size > MAX_IMAGE_BYTES:
            report.skip("file too large")
            continue

        try:
            faces = encoder(image_path)
        except Exception as exc:  # the encoder library raises many error types
            logger.warning("Could not read %s: %s", image_path.name, exc)
            report.skip("unreadable")
            continue

        if not faces:
            logger.warning("No face found in %s/%s", person, image_path.name)
            report.skip("no face")
            continue
        if len(faces) > 1:
            logger.warning(
                "%d faces found in %s/%s; skipping (use a single-person photo)",
                len(faces),
                person,
                image_path.name,
            )
            report.skip("multiple faces")
            continue

        encodings.append(np.asarray(faces[0], dtype=np.float64))
        names.append(person)
        report.encoded += 1

    if not encodings:
        raise EnrolmentError(f"No usable face images found under {folder}")

    return KnownFaces(encodings=np.vstack(encodings), names=names), report


def save_cache(path: Path, faces: KnownFaces, signature: str) -> None:
    """Write the cache atomically so a crash cannot leave a half-written file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as handle:
            np.savez_compressed(
                handle,
                encodings=faces.encodings,
                names=np.array(faces.names, dtype=str),
                signature=np.array(signature, dtype=str),
            )
        os.replace(tmp_name, path)
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise
    logger.info("Encoding cache saved: %s (%d encodings)", path, len(faces))


def load_cache(path: Path, expected_signature: str) -> KnownFaces | None:
    """Return cached faces if the cache exists and matches the folder signature."""
    if not path.is_file():
        return None
    try:
        with np.load(path, allow_pickle=False) as data:
            if str(data["signature"]) != expected_signature:
                logger.info("Encoding cache is out of date; it will be rebuilt")
                return None
            return KnownFaces(
                encodings=data["encodings"].astype(np.float64),
                names=[str(n) for n in data["names"]],
            )
    except (OSError, KeyError, ValueError) as exc:
        logger.warning("Ignoring unreadable encoding cache %s: %s", path, exc)
        return None


def load_known_faces(
    known_faces_dir: Path,
    cache_file: Path,
    *,
    force_rebuild: bool = False,
    encoder: Encoder = default_encoder,
) -> KnownFaces:
    """Load encodings from cache when valid, otherwise rebuild and cache them."""
    signature = scan_signature(known_faces_dir)

    if not force_rebuild:
        cached = load_cache(cache_file, signature)
        if cached is not None and len(cached) > 0:
            logger.info(
                "Loaded %d encodings for %d people from cache",
                len(cached),
                len(cached.people),
            )
            return cached

    logger.info("Encoding faces from %s ...", known_faces_dir)
    faces, report = build_known_faces(known_faces_dir, encoder=encoder)
    save_cache(cache_file, faces, signature)

    logger.info(
        "Encoded %d of %d images for %d people",
        report.encoded,
        report.images_seen,
        len(faces.people),
    )
    for reason, count in sorted(report.skipped.items()):
        logger.info("  skipped %d: %s", count, reason)
    return faces
