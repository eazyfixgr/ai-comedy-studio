from __future__ import annotations

import time

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtCore import QThread

from app.ui.studio import references as studio_references


def _wait_until(condition, timeout_ms: int = 10000) -> bool:
    started = time.monotonic()
    while time.monotonic() - started < timeout_ms / 1000:
        if condition():
            return True
        loop = QEventLoop()
        QTimer.singleShot(25, loop.quit)
        loop.exec()
    return condition()


def test_character_studio_mock_generation_and_approval(
    studio, series, monkeypatch
):
    from app.ui.main_window import MainWindow

    monkeypatch.setattr(studio_references, "confirm", lambda *args, **kwargs: True)
    monkeypatch.setattr(studio_references, "show_info", lambda *args, **kwargs: None)
    monkeypatch.setattr(studio_references, "show_error", lambda *args, **kwargs: None)

    character = studio.repos.characters.create(
        name="Bob",
        series_id=series.id,
        description="Bald cartoon man with an orange shirt.",
        default_outfit="orange shirt",
    )
    window = MainWindow(studio)
    window.show()
    try:
        window.navigate("characters")
        page = window.pages["characters"]
        page.list_pane.set_series(series.id)
        page._refresh_list(select_id=character.id)
        assert page.entity is not None

        page.count_spin.setValue(2)
        original_text = page.idea_edit.toPlainText

        def guarded_text():
            assert QThread.currentThread() == page.thread(), "Worker accessed a Qt widget"
            return original_text()

        monkeypatch.setattr(page.idea_edit, "toPlainText", guarded_text)
        page._generate_concept()
        assert _wait_until(lambda: not page._busy and bool(page.candidates))
        assert len(page.candidates) == 2

        page._select_candidate(next(iter(page.candidates)))
        page._approve_selected_master()
        master = studio.repos.references.find_master("character", character.id)
        assert master is not None
        assert page._master_exists()

        page.role_checklist.set_selected_roles(["front", "expression:anger"])
        page._generate_variants()
        assert _wait_until(lambda: not page._busy)
        pending = [
            view
            for view in studio.repos.references.list("character", character.id)
            if not view.approved and view.review_status != "rejected"
        ]
        assert len(pending) == 2
    finally:
        window.hide()
        window.deleteLater()
