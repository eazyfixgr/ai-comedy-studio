"""Headless smoke test for the main window.

Usage: python scripts/smoke_ui.py
Creates a temporary workspace, opens every page once and exits.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtWidgets import QApplication  # noqa: E402

from app.config import AppPaths  # noqa: E402
from app.context import AppContext  # noqa: E402
from app.core.secrets import InMemoryBackend, SecretStore  # noqa: E402
from app.core.settings_store import SettingsStore  # noqa: E402
from app.ui.main_window import MainWindow  # noqa: E402
from app.ui.theme import apply_theme  # noqa: E402


def main() -> int:
    app = QApplication([])
    apply_theme(app)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        paths = AppPaths(config_dir=root / "config", workspace_dir=root / "workspace")
        settings = SettingsStore(paths.settings_file)
        settings.set("workspace_dir", str(paths.workspace_dir))
        secrets = SecretStore(InMemoryBackend())
        ctx = AppContext(paths, settings, secrets)
        window = MainWindow(ctx)
        window.show()
        app.processEvents()
        for key in (
            "dashboard",
            "series",
            "characters",
            "locations",
            "props",
            "director",
            "image",
            "voice",
            "editor",
            "export",
            "settings",
        ):
            window.navigate(key)
            app.processEvents()
        print("UI smoke OK", window.windowTitle())
        window.close()
        ctx.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
