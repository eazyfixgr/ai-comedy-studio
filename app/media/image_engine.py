"""Pillow-based image helpers used outside the UI thread."""

from __future__ import annotations

import io
import mimetypes
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError


def guess_extension(mime_type: str, default: str = ".png") -> str:
    extension = mimetypes.guess_extension(mime_type or "")
    if extension in (".jpe", ".jpeg"):
        return ".jpg"
    return extension or default


def image_dimensions(data: bytes) -> tuple[int, int]:
    try:
        with Image.open(io.BytesIO(data)) as image:
            image = ImageOps.exif_transpose(image)
            return int(image.width), int(image.height)
    except (UnidentifiedImageError, OSError):
        return 0, 0


def make_thumbnail(data: bytes, max_size: int = 480) -> bytes | None:
    try:
        with Image.open(io.BytesIO(data)) as image:
            image = ImageOps.exif_transpose(image).convert("RGBA")
            image.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)
            buffer = io.BytesIO()
            image.save(buffer, format="PNG", optimize=True)
            return buffer.getvalue()
    except (UnidentifiedImageError, OSError):
        return None


def thumbnail_from_file(path: Path, max_size: int = 480) -> bytes | None:
    try:
        data = path.read_bytes()
    except OSError:
        return None
    return make_thumbnail(data, max_size)
