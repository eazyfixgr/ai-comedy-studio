"""Image Studio page state and navigation. Layout/actions live in separate modules."""

from PySide6.QtCore import Slot
from PySide6.QtWidgets import QWidget

from app.ui.helpers import show_error, show_info
from app.ui.image_studio.actions import ImageStudioActions
from app.ui.image_studio.layout import build_image_studio

KIND_LABELS = {"character": "Χαρακτήρας", "location": "Τοποθεσία", "prop": "Αντικείμενο"}


class ImageStudioPage(ImageStudioActions, QWidget):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.entity_key = None
        self.source_id = self.result_id = None
        self.assets = {}
        self._busy = self._loading = False
        self._job_id = None
        self._active_series = None
        build_image_studio(self)
        self.series_combo.currentIndexChanged.connect(self.refresh_entities)
        self.entity_combo.currentIndexChanged.connect(self._entity_changed)
        self.browser.image_selected.connect(self._select_result)
        self.browser.source_requested.connect(self.set_source)
        self.controls.changed.connect(self._controls_changed)
        self.controls.run_requested.connect(self._submit)
        self.canvas.mask_changed.connect(self._mask_changed)
        self.canvas.crop_changed.connect(self._refresh_state)
        self.board.changed.connect(self._refresh_state)
        self.board.inspect_requested.connect(self._inspect_reference)
        self.import_button.clicked.connect(self._import)
        self.use_source_button.clicked.connect(lambda: self.set_source(self.result_id))
        self.master_source_button.clicked.connect(self._source_from_master)
        self.previous_button.clicked.connect(self._previous)
        self.approve_button.clicked.connect(lambda: self._approve(False))
        self.approve_master_button.clicked.connect(lambda: self._approve(True))
        self.focus_button.toggled.connect(self._focus_preview)
        ctx.events.library_changed.connect(self._catalog_changed)
        ctx.events.settings_changed.connect(self._settings_changed)
        self.on_show()

    def _refresh_series(self):
        current = self.series_combo.currentData()
        active = self.ctx.active_series_id
        if active != self._active_series:
            current = active
        self._active_series = active
        self.series_combo.blockSignals(True)
        self.series_combo.clear()
        self.series_combo.addItem("Όλες οι σειρές", None)
        for series in self.ctx.repos.series.list():
            self.series_combo.addItem(series.name, series.id)
        self.series_combo.setCurrentIndex(max(0, self.series_combo.findData(current)))
        self.series_combo.blockSignals(False)

    def refresh_entities(self, *_args, wanted=None):
        if self._busy:
            return
        current = wanted or self.entity_key
        self.entity_combo.blockSignals(True)
        self.entity_combo.clear()
        for row in self.ctx.image_library.entities(self.series_combo.currentData()):
            self.entity_combo.addItem(f"{row['name']} · {KIND_LABELS[row['entity_type']]}", (row["entity_type"], row["id"]))
        index = next((i for i in range(self.entity_combo.count())
                      if tuple(self.entity_combo.itemData(i) or ()) == tuple(current or ())), 0)
        self.entity_combo.setCurrentIndex(max(0, index))
        self.entity_combo.blockSignals(False)
        self._entity_changed()

    def _entity_changed(self, *_args):
        value = self.entity_combo.currentData()
        key = tuple(value) if value else None
        if key == self.entity_key and key is not None:
            self.refresh_assets(self.result_id)
            self._refresh_board()
            return
        self._loading = True
        try:
            self.entity_key = key
            self.source_id = self.result_id = None
            self.assets = {}
            self.comparison.set_source(None)
            self.comparison.set_result(None)
            self.details.clear()
            if key is None:
                self.body.setCurrentWidget(self.empty)
                return
            self.body.setCurrentWidget(self.splitter)
            self.controls.set_entity_type(key[0])
            master = self.ctx.repos.references.find_master(*key)
            self._refresh_board(preferred=[master.id] if master else [])
            self.refresh_assets()
            source_id = master.asset_id if master else next(iter(self.assets), None)
            if source_id:
                self.set_source(source_id)
        finally:
            self._loading = False
            self._controls_changed()

    def refresh_assets(self, selected_id=None):
        if self.entity_key is None:
            return
        rows = self.ctx.image_library.images(*self.entity_key)
        if selected_id and not any(asset.id == selected_id for asset in rows):
            asset = self.ctx.repos.assets.get(selected_id)
            if asset and self.ctx.repos.assets.belongs_to(selected_id, *self.entity_key):
                rows.append(asset)
        self.assets = {asset.id: asset for asset in rows}
        refs = self.ctx.repos.references.list(*self.entity_key)
        self.browser.set_assets(rows, refs, selected_id or self.result_id)
        if not rows:
            self.result_id = None
            self.comparison.set_result(None)
        self._refresh_state()

    def _refresh_board(self, preferred=None):
        if self.entity_key is not None:
            self.board.set_references(self.ctx.image_library.references(*self.entity_key), preferred)

    def _select_result(self, asset_id):
        asset = self.assets.get(asset_id)
        if asset is None:
            return
        try:
            self.comparison.set_result(self.ctx.store.absolute_path(asset.relative_path), f"Αποτέλεσμα · {asset.title}")
            self.result_id = asset_id
            self.details.set_details(self.ctx.image_library.details(asset_id))
        except Exception as exc:
            show_error(self, "Preview αποτελέσματος", str(exc), exception=exc)
        self._refresh_state()

    def set_source(self, asset_id):
        if not asset_id:
            return
        if self._busy:
            show_info(self, "Πηγή", "Περίμενε να ολοκληρωθεί η τρέχουσα εργασία πριν αλλάξεις πηγή.")
            return
        asset = self.ctx.repos.assets.get(asset_id)
        if asset is None or not self.entity_key or not self.ctx.repos.assets.belongs_to(asset_id, *self.entity_key):
            show_error(self, "Πηγή", "Η εικόνα δεν ανήκει στην επιλεγμένη οντότητα.")
            return
        try:
            self.comparison.set_source(self.ctx.store.absolute_path(asset.relative_path), f"Πηγή · {asset.title}")
            self.source_id = asset_id
        except Exception as exc:
            show_error(self, "Preview πηγής", str(exc), exception=exc)
        self._controls_changed()

    def _source_from_master(self):
        if self.entity_key:
            master = self.ctx.repos.references.find_master(*self.entity_key)
            if master:
                self.set_source(master.asset_id)

    def _mask_changed(self):
        self.controls.set_mask_present(self.canvas.has_mask)

    def _controls_changed(self):
        if self._loading:
            return
        self.tools.set_mode(self.controls.mode.currentData(), self.controls.caps.supports_masks)
        self._refresh_state()

    def _refresh_state(self, *_args):
        if self._loading:
            return
        mode, caps = self.controls.mode.currentData(), self.controls.caps
        self.board.set_limit(caps.max_references, self.source_id if mode == "edit" else None, active=mode != "crop")
        self.board.setEnabled(not self._busy and mode != "crop")
        self.right_tabs.setTabText(1, f"Refs ({len(self.board.selected_ids())})")
        self.import_button.setEnabled(self.entity_key is not None and not self._busy)
        self.focus_button.setEnabled(self.entity_key is not None)
        self.use_source_button.setEnabled(self.result_id is not None and not self._busy)
        master = self.ctx.repos.references.find_master(*self.entity_key) if self.entity_key else None
        self.master_source_button.setEnabled(master is not None and not self._busy)
        selected = self.assets.get(self.result_id)
        previous = bool(selected and ((selected.meta_json or {}).get("source_asset_id")
                                     or list(self.assets).index(selected.id) + 1 < len(self.assets)))
        self.previous_button.setEnabled(previous)
        ref = self.ctx.repos.references.find_by_asset(*self.entity_key, self.result_id) if self.entity_key and self.result_id else None
        self.approve_button.setEnabled(bool(self.result_id) and not self._busy and (ref is None or (not ref.approved and ref.role not in ("master", "master_archived"))))
        self.approve_master_button.setEnabled(bool(self.result_id) and not self._busy and (master is None or master.asset_id != self.result_id))
        reason = ""
        if mode != "crop" and not caps.supports_image_generation:
            reason = "Το μοντέλο δεν έχει δηλωμένες δυνατότητες εικόνας."
        elif mode == "edit" and (not caps.supports_edits or not self.source_id):
            reason = "Το edit χρειάζεται πηγή και μοντέλο με υποστήριξη editing."
        elif mode == "crop" and not self.canvas.crop_box():
            reason = "Σχεδίασε την περιοχή crop στο αριστερό preview."
        elif mode == "edit" and self.canvas.has_mask and not caps.supports_masks and not self.controls.unmasked_fallback.isChecked():
            reason = "Η μάσκα δεν υποστηρίζεται. Διάλεξε μοντέλο ή επίτρεψε ρητά edit χωρίς μάσκα."
        if mode != "crop" and not reason:
            inputs = {self.board.rows[ref_id]["asset_id"] for ref_id in self.board.selected_ids()}
            if mode == "edit" and self.source_id:
                inputs.add(self.source_id)
            if len(inputs) > caps.max_references:
                reason = f"Επιλέχθηκαν {len(inputs)} εικόνες με όριο {caps.max_references}. Άλλαξε την επιλογή στο Refs."
        hints = {
            "generate": "Generate: στέλνονται μόνο τα επιλεγμένα Refs.",
            "edit": "Edit: η αριστερή εικόνα στέλνεται ως πηγή.",
            "crop": "Crop: αποκόπτεται η αριστερή εικόνα τοπικά.",
        }
        self.controls.state_hint.setText(reason or hints[mode])
        self.controls.state_hint.setStyleSheet("color: #ffc857;" if reason else "color: #8e97ab;")
        self.controls.run_button.setEnabled(self.entity_key is not None and not self._busy and not reason)

    def _set_busy(self, busy):
        self._busy = busy
        for widget in (self.series_combo, self.entity_combo, self.import_button, self.controls, self.board, self.tools):
            widget.setEnabled(not busy)
        if busy:
            self.canvas.set_tool("pan")
        else:
            self._controls_changed()
        self._refresh_state()

    def _focus_preview(self, focused):
        self.browser.setVisible(not focused)
        self.right_tabs.setVisible(not focused)
        self.focus_button.setText("Επιστροφή στα panels" if focused else "Μεγάλο preview")

    @Slot()
    def _catalog_changed(self):
        if not self._busy:
            self._refresh_series()
            self.refresh_entities()

    @Slot()
    def _settings_changed(self):
        if not self._busy:
            self.controls.refresh_providers()
            self.controls._model_changed()

    def open_entity_asset(self, entity_type, entity_id, asset_id):
        if self._busy:
            show_info(self, "Image Studio", "Περίμενε να ολοκληρωθεί η τρέχουσα εργασία.")
            return
        row = next((row for row in self.ctx.image_library.entities() if (row["entity_type"], row["id"]) == (entity_type, entity_id)), None)
        if row is None:
            show_error(self, "Image Studio", "Η οντότητα δεν βρέθηκε.")
            return
        self.series_combo.blockSignals(True)
        self.series_combo.setCurrentIndex(max(0, self.series_combo.findData(row["series_id"])))
        self.series_combo.blockSignals(False)
        self.refresh_entities(wanted=(entity_type, entity_id))
        self.refresh_assets(asset_id)
        self.set_source(asset_id)
        self.controls.mode.setCurrentIndex(self.controls.mode.findData("edit"))

    def on_show(self):
        if not self._busy:
            self._refresh_series()
            self.refresh_entities()
