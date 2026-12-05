from __future__ import annotations

import pytest


def test_main_window_pages(studio):
    pytest.importorskip("PySide6")
    from app.ui.main_window import MainWindow

    window = MainWindow(studio)
    window.show()
    try:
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
        assert window.stack.count() == 11
    finally:
        window.hide()
        window.deleteLater()
