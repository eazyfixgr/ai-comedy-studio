import json

from PySide6.QtCore import QPointF, QRectF, QThread

from app.context import AppContext
from app.ui.image_studio import actions, page as image_page
from app.ui.main_window import MainWindow
from tests.test_image_studio_production import EditSpy, source_asset, wait_for


def test_image_studio_edit_crop_approval_and_history_navigation(studio, character, series, monkeypatch, qapp):
    source = source_asset(studio, character)
    studio.repos.characters.create("Anna", series.id)  # The first alphabetical row must not steal Bob's selection.
    original = studio.store.absolute_path(source.relative_path).read_bytes()
    spy = EditSpy()
    studio.production.resolve_provider = lambda *_args: spy
    errors = []
    monkeypatch.setattr(actions, "show_error", lambda *args, **kwargs: errors.append(args))
    monkeypatch.setattr(image_page, "show_error", lambda *args, **kwargs: errors.append(args))
    monkeypatch.setattr(actions, "confirm", lambda *_args, **_kwargs: True)
    window = MainWindow(studio)
    window.show()
    try:
        studio.events.image_requested.emit("character", character.id, source.id)
        page = window.pages["image"]
        assert page.entity_key == ("character", character.id)
        assert page.source_id == source.id
        page.controls.instruction.setPlainText("Άλλαξε μόνο την έκφραση")
        page.controls.size.setCurrentIndex(page.controls.size.findData("512x512"))
        page.canvas.set_brush_size(12)
        page.canvas.paint_segment(QPointF(25, 25), QPointF(40, 25))
        original_parameters = page.controls.parameters

        def guarded_parameters():
            assert QThread.currentThread() == page.thread()
            return original_parameters()

        monkeypatch.setattr(page.controls, "parameters", guarded_parameters)
        page.controls.run_button.click()
        assert wait_for(lambda: not page._busy and page.result_id != source.id)
        edited_id = page.result_id
        assert not errors
        assert page.source_id == source.id and page.canvas.has_mask
        assert json.loads(page.details.toPlainText())["metadata"]["source_asset_id"] == source.id
        assert "STYLE:\n" in page.details.prompt_text.toPlainText()
        assert studio.store.absolute_path(source.relative_path).read_bytes() == original
        page.approve_button.click()
        ref = studio.repos.references.find_by_asset("character", character.id, edited_id)
        assert ref.approved
        assert studio.repos.references.find_master("character", character.id).asset_id == source.id
        page.use_source_button.click()
        assert page.source_id == edited_id and not page.canvas.has_mask
        page.controls.mode.setCurrentIndex(page.controls.mode.findData("crop"))
        page.canvas.set_crop(QRectF(10, 5, 40, 30))
        page.controls.run_button.click()
        assert wait_for(lambda: not page._busy and page.result_id != edited_id)
        cropped_id = page.result_id
        output = studio.repos.assets.get(cropped_id)
        assert (output.width, output.height) == (40, 30)
        assert len(spy.calls) == 1  # Crop never calls a cloud provider.
        page.previous_button.click()
        assert page.result_id == edited_id
        page.focus_button.click()
        qapp.processEvents()
        assert page.browser.isHidden() and page.right_tabs.isHidden()
        page.focus_button.click()
        assert not page.right_tabs.isHidden()
        assert cropped_id in page.assets and not errors
    finally:
        window.hide()
        window.deleteLater()


def test_model_change_retains_mask_and_requires_explicit_unmasked_choice(studio, character):
    source = source_asset(studio, character)
    window = MainWindow(studio)
    window.show()
    try:
        window._open_image_studio("character", character.id, source.id)
        page = window.pages["image"]
        page.canvas.paint_segment(QPointF(30, 30), QPointF(40, 30))
        page.controls.provider.setCurrentIndex(page.controls.provider.findData("gemini"))
        assert page.canvas.has_mask and not page.controls.caps.supports_masks
        assert page.controls.unmasked_fallback.isVisible()
        assert not page.controls.run_button.isEnabled()
        assert "μάσκα" in page.controls.state_hint.text()
        page.controls.unmasked_fallback.setChecked(True)
        assert page.controls.run_button.isEnabled()
        page.controls.model.setText("gemini-2.0-flash")
        assert not page.controls.run_button.isEnabled()
        assert not page.controls.unmasked_fallback.isChecked()
        assert page.canvas.has_mask
    finally:
        window.hide()
        window.deleteLater()


def test_image_library_survives_reopen_with_source_links(studio, character):
    source = source_asset(studio, character)
    completed = []
    from app.core.job_queue import JobCallbacks

    studio.production.submit_image_studio(
        action="crop", entity_type="character", entity_id=character.id,
        source_asset_id=source.id, crop_box=(0, 0, 40, 30),
        callbacks=JobCallbacks(on_finished=completed.append),
    )
    assert wait_for(lambda: bool(completed))
    asset_id = completed[0]["asset_ids"][0]
    assert studio.close()
    reopened = AppContext(studio.paths, studio.settings, studio.secrets)
    try:
        rows = reopened.image_library.images("character", character.id)
        assert {row.id for row in rows} == {source.id, asset_id}
        details = reopened.image_library.details(asset_id)
        assert details["metadata"]["source_asset_id"] == source.id
        assert details["history"]["operation"] == "image.crop"
    finally:
        reopened.close()


def test_image_studio_panels_fit_the_minimum_window_size(studio, character, qapp):
    source = source_asset(studio, character)
    window = MainWindow(studio)
    window.resize(1180, 760)
    window.show()
    try:
        window._open_image_studio("character", character.id, source.id)
        qapp.processEvents()
        page = window.pages["image"]
        assert window.width() == 1180
        scroll = page.right_tabs.widget(0)
        assert page.controls.width() <= scroll.viewport().width()
        assert page.right_tabs.geometry().right() <= page.splitter.width()
        assert page.comparison.width() >= 320
    finally:
        window.hide()
        window.deleteLater()
