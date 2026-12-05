"""Application paths and default settings.

The config directory (settings, logs) is kept separate from the workspace
(database, library, exports) so the workspace can live on another drive and be
backed up on its own.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

APP_DIR_NAME = "AIComedyStudio"
WORKSPACE_DIR_NAME = "AI Comedy Studio"

DEFAULT_SETTINGS: dict = {
    "workspace_dir": "",
    "providers": {
        "llm": {
            "default": "mock",
            "openai_model": "gpt-4o-mini",
            "gemini_model": "gemini-2.0-flash",
            "vision_openai_model": "gpt-4o-mini",
            "vision_gemini_model": "gemini-2.0-flash",
        },
        "image": {
            "default": "mock",
            "openai_model": "gpt-image-1",
            "gemini_model": "gemini-2.5-flash-image",
            "size": "1024x1024",
            "quality": "medium",
        },
        "speech": {
            "default": "mock",
            "elevenlabs_model": "eleven_multilingual_v2",
            "elevenlabs_voice_id": "",
            "elevenlabs_speed": 1.0,
            "elevenlabs_stability": 0.5,
            "elevenlabs_similarity": 0.75,
        },
        "vision": {
            "default": "mock",
        },
    },
    "budget": {
        "daily_usd": 5.0,
        "monthly_usd": 50.0,
        "confirm_batch_over_usd": 1.0,
    },
    "ui": {
        "last_page": "dashboard",
    },
}


def default_config_dir() -> Path:
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / APP_DIR_NAME
    return Path.home() / ".config" / APP_DIR_NAME.lower()


def default_workspace_dir() -> Path:
    documents = Path.home() / "Documents"
    if documents.is_dir():
        return documents / WORKSPACE_DIR_NAME
    return Path.home() / WORKSPACE_DIR_NAME


@dataclass(frozen=True)
class AppPaths:
    """Resolved filesystem locations for one running instance."""

    config_dir: Path
    workspace_dir: Path

    @classmethod
    def default(cls, workspace_dir: Path | None = None) -> "AppPaths":
        return cls(
            config_dir=default_config_dir(),
            workspace_dir=workspace_dir or default_workspace_dir(),
        )

    @property
    def settings_file(self) -> Path:
        return self.config_dir / "settings.json"

    @property
    def logs_dir(self) -> Path:
        return self.config_dir / "logs"

    @property
    def database_dir(self) -> Path:
        return self.workspace_dir / "database"

    @property
    def database_file(self) -> Path:
        return self.database_dir / "studio.db"

    @property
    def library_dir(self) -> Path:
        return self.workspace_dir / "library"

    @property
    def series_dir(self) -> Path:
        return self.workspace_dir / "series"

    @property
    def cache_dir(self) -> Path:
        return self.workspace_dir / "cache"

    @property
    def exports_dir(self) -> Path:
        return self.workspace_dir / "exports"

    @property
    def logs_workspace_dir(self) -> Path:
        return self.workspace_dir / "logs"

    def ensure_dirs(self) -> None:
        for path in (
            self.config_dir,
            self.logs_dir,
            self.database_dir,
            self.library_dir,
            self.series_dir,
            self.cache_dir,
            self.exports_dir,
            self.library_dir / "characters",
            self.library_dir / "locations",
            self.library_dir / "props",
            self.library_dir / "audio",
        ):
            path.mkdir(parents=True, exist_ok=True)
