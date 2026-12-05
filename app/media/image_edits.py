"""Pillow-only image operations. Coordinates match the EXIF-oriented preview."""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageOps


def load_rgba(source: Path | bytes) -> Image.Image:
    stream = io.BytesIO(source) if isinstance(source, bytes) else source
    with Image.open(stream) as image:
        return ImageOps.exif_transpose(image).convert("RGBA")


def png_bytes(image: Image.Image) -> bytes:
    result = io.BytesIO()
    image.save(result, "PNG")
    return result.getvalue()


def validate_mask(data: bytes, expected_size: tuple[int, int]) -> None:
    with Image.open(io.BytesIO(data)) as mask:
        if mask.format != "PNG" or mask.mode != "RGBA":
            raise ValueError("Η μάσκα πρέπει να είναι PNG RGBA με διαφανή την περιοχή αλλαγής.")
        if mask.size != expected_size:
            raise ValueError("Η μάσκα πρέπει να έχει ακριβώς τις διαστάσεις της εικόνας-πηγής.")
        if mask.getchannel("A").getextrema()[0] == 255:
            raise ValueError("Η μάσκα δεν έχει επιλεγμένη περιοχή. Ζωγράφισε την περιοχή αλλαγής ή καθάρισέ την.")


def crop_image(source: Path, box: tuple[int, int, int, int]) -> bytes:
    image = load_rgba(source)
    left, top, right, bottom = box
    if not (0 <= left < right <= image.width and 0 <= top < bottom <= image.height):
        raise ValueError("Η περιοχή crop βρίσκεται έξω από την εικόνα ή έχει μηδενικό μέγεθος.")
    return png_bytes(image.crop(box))


def canonical_input(source: Path, destination: Path) -> Path:
    """Normalize orientation/mode in a job cache; the original asset stays intact."""
    data = png_bytes(load_rgba(source))
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)
    return destination
