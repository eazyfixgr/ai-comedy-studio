from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from app.config import AppPaths
from app.context import AppContext
from app.core.secrets import InMemoryBackend, SecretStore
from app.core.settings_store import SettingsStore


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


@pytest.fixture
def studio(tmp_path, qapp):
    paths = AppPaths(
        config_dir=tmp_path / "config", workspace_dir=tmp_path / "workspace"
    )
    settings = SettingsStore(paths.settings_file)
    settings.set("workspace_dir", str(paths.workspace_dir))
    secrets = SecretStore(InMemoryBackend())
    ctx = AppContext(paths, settings, secrets)
    yield ctx
    ctx.close()


@pytest.fixture
def series(studio):
    return studio.repos.series.create(
        name="Bob & Anna",
        description="Demo series",
        style_prompt="Low-poly 3D cartoon.",
        language="el",
    )


@pytest.fixture
def character(studio, series):
    return studio.repos.characters.create(
        name="Bob",
        series_id=series.id,
        description="Bald cartoon man with an orange shirt.",
        default_outfit="orange shirt",
        locked_attributes=["bald head", "orange shirt"],
        forbidden_changes=["no glasses"],
    )
