"""Stores generated media on disk and asset metadata in SQLite.

Files are never overwritten: every generation gets a new timestamped file, so
a previously approved asset can never be destroyed by a regeneration.
"""

from __future__ import annotations

import hashlib
import os
import secrets
from datetime import datetime
from pathlib import Path

from app.config import AppPaths
from app.database.models import Asset
from app.database.repositories.assets import AssetRepository
from app.logging_setup import get_logger
from app.media.image_engine import (
    guess_extension,
    image_dimensions,
    make_thumbnail,
    thumbnail_from_file,
)
from app.core.redaction import redact, sanitize_data

log = get_logger("assets")

ENTITY_DIRS = {
    "character": "characters",
    "location": "locations",
    "prop": "props",
    "episode": "episodes",
    "shot": "episodes",
    "audio": "audio",
    "style": "styles",
}


class AssetStore:
    def __init__(self, paths: AppPaths, assets: AssetRepository):
        self.paths = paths
        self.assets = assets
        self.paths.ensure_dirs()

    def absolute_path(self, relative_path: str) -> Path:
        return self.paths.workspace_dir / relative_path

    def _entity_dir(self, entity_type: str, entity_id: str) -> Path:
        folder = ENTITY_DIRS.get(entity_type, entity_type)
        target = self.paths.library_dir / folder / (entity_id or "misc")
        target.mkdir(parents=True, exist_ok=True)
        return target

    def _write_file(self, data: bytes, directory: Path, extension: str) -> Path:
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        suffix = secrets.token_hex(3)
        path = directory / f"{timestamp}-{suffix}{extension}"
        tmp_path = path.with_suffix(path.suffix + ".tmp")
        tmp_path.write_bytes(data)
        os.replace(tmp_path, path)
        return path

    def _relative(self, path: Path) -> str:
        return path.relative_to(self.paths.workspace_dir).as_posix()

    def save_image_bytes(
        self,
        data: bytes,
        entity_type: str,
        entity_id: str,
        *,
        title: str = "",
        prompt: str = "",
        provider: str = "",
        model: str = "",
        mime_type: str = "image/png",
        meta: dict | None = None,
        asset_type: str = "image",
    ) -> Asset:
        width, height = image_dimensions(data)
        if width <= 0 or height <= 0:
            raise ValueError("Δεν είναι δυνατή η αποθήκευση μη έγκυρης εικόνας.")
        directory = self._entity_dir(entity_type, entity_id)
        extension = guess_extension(mime_type)
        path = self._write_file(data, directory, extension)
        digest = hashlib.sha256(data).hexdigest()
        asset = self.assets.create(
            asset_type=asset_type,
            relative_path=self._relative(path),
            mime_type=mime_type,
            sha256=digest,
            file_size=len(data),
            width=width,
            height=height,
            title=redact(title),
            prompt=redact(prompt),
            provider=provider,
            model=model,
            meta=sanitize_data({**(meta or {}), "entity_type": entity_type, "entity_id": entity_id}),
        )
        self._write_thumbnail(asset.id, data)
        return asset

    def save_audio_bytes(
        self,
        data: bytes,
        entity_type: str,
        entity_id: str,
        *,
        title: str = "",
        prompt: str = "",
        provider: str = "",
        model: str = "",
        mime_type: str = "audio/mpeg",
        meta: dict | None = None,
        extension: str | None = None,
    ) -> Asset:
        directory = self._entity_dir(entity_type, entity_id)
        ext = extension or guess_extension(mime_type, ".mp3")
        path = self._write_file(data, directory, ext)
        asset = self.assets.create(
            asset_type="audio",
            relative_path=self._relative(path),
            mime_type=mime_type,
            sha256=hashlib.sha256(data).hexdigest(),
            file_size=len(data),
            title=title,
            prompt=prompt,
            provider=provider,
            model=model,
            meta=meta or {},
        )
        return asset

    def thumbnail_path(self, asset_id: str) -> Path:
        # v2 thumbnails honor EXIF orientation; older cached previews are regenerated.
        return self.paths.cache_dir / "thumbs" / "v2" / f"{asset_id}.png"

    def _write_thumbnail(self, asset_id: str, data: bytes) -> None:
        thumbnail = make_thumbnail(data)
        if not thumbnail:
            return
        target = self.thumbnail_path(asset_id)
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            target.write_bytes(thumbnail)
        except OSError as exc:
            log.debug("Thumbnail write failed for %s: %s", asset_id, exc)

    def ensure_thumbnail(self, asset: Asset) -> Path | None:
        target = self.thumbnail_path(asset.id)
        if target.is_file():
            return target
        thumbnail = thumbnail_from_file(self.absolute_path(asset.relative_path))
        if not thumbnail:
            return None
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(thumbnail)
        return target

    def read_image(self, asset: Asset) -> bytes | None:
        try:
            return self.absolute_path(asset.relative_path).read_bytes()
        except OSError:
            return None
