"""Explicit Image Studio actions: production, approval, import and view restoration."""

from pathlib import Path

from PySide6.QtWidgets import QDialog, QFileDialog, QVBoxLayout

from app.core.job_queue import JobCallbacks
from app.ui.helpers import check_budget_and_confirm, confirm, count_label, format_money, show_error, show_info
from app.ui.image_studio.viewer import ImageView


class ImageStudioActions:
    def _submit(self):
        if self._busy or self.entity_key is None:
            return
        parameters = self.controls.parameters()
        mode = parameters["action"]
        if mode == "crop":
            parameters.update(count=1, reference_ids=(), crop_box=self.canvas.crop_box())
        else:
            parameters.update(reference_ids=self.board.selected_ids())
        parameters.update(
            entity_type=self.entity_key[0], entity_id=self.entity_key[1],
            source_asset_id=self.source_id if mode != "generate" else None,
            mask_png=self.canvas.mask_png() if mode == "edit" else None,
        )
        if not check_budget_and_confirm(self, self.ctx, self.controls.estimated_cost(), "Παραγωγή Image Studio"):
            return
        self._set_busy(True)
        try:
            self._job_id = self.ctx.production.submit_image_studio(
                **parameters, callbacks=JobCallbacks(
                    on_finished=self._completed, on_failed=self._failed, on_cancelled=self._cancelled,
                ),
            )
        except Exception as exc:
            self._set_busy(False)
            show_error(self, "Image Studio", str(exc), exception=exc)
            return
        self.progress.bind(self._job_id, "Εκτέλεση Image Studio…")

    def _completed(self, result):
        self._set_busy(False)
        self.progress.reset()
        ids = result.get("asset_ids", [])
        self.refresh_assets(ids[0] if ids else None)
        self._refresh_board()
        message = f"{count_label(len(ids), 'νέο αποτέλεσμα', 'νέα αποτελέσματα')} προς έλεγχο. Εκτίμηση: {format_money(result.get('cost_usd'))}."
        warnings = result.get("warnings", [])
        self.banner.show_message(message + " " + " · ".join(warnings), "warning" if warnings else "success")
        self.ctx.events.notify_entity(self.entity_key[0])

    def _partial_outputs(self):
        row = self.ctx.repos.jobs.get(self._job_id) if self._job_id else None
        checkpoints = (row.result_json or {}).get("checkpoints", {}) if row else {}
        return [asset_id for result in checkpoints.values() for asset_id in result.get("asset_ids", [])]

    def _failed(self, message):
        self._set_busy(False)
        self.progress.reset()
        ids = self._partial_outputs()
        self.refresh_assets(ids[0] if ids else None)
        self.banner.show_message(message, "error")
        # JobQueue delivers the full error dialog once, including worker traceback.

    def _cancelled(self):
        self._set_busy(False)
        self.progress.reset()
        ids = self._partial_outputs()
        self.refresh_assets(ids[0] if ids else None)
        self.banner.show_message("Η εργασία ακυρώθηκε. Τα ολοκληρωμένα αποτελέσματα διατηρούνται.", "warning")

    def _import(self):
        if self.entity_key is None or self._busy:
            return
        filename, _ = QFileDialog.getOpenFileName(self, "Εισαγωγή εικόνας", str(Path.home() / "Pictures"), "Εικόνες (*.png *.jpg *.jpeg *.webp)")
        if not filename:
            return
        try:
            result = self.ctx.generation_service().import_reference(
                entity_type=self.entity_key[0], entity_id=self.entity_key[1],
                source_path=filename, role="variation", approve=False,
            )
            self.refresh_assets(result["asset_id"])
            self.set_source(result["asset_id"])
            self.controls.mode.setCurrentIndex(self.controls.mode.findData("edit"))
            self.banner.show_message("Η εικόνα εισήχθη ως νέα πρόταση προς έλεγχο.", "success")
            self.ctx.events.notify_entity(self.entity_key[0])
        except Exception as exc:
            show_error(self, "Εισαγωγή εικόνας", str(exc), exception=exc)

    def _approve(self, master=False):
        if self.result_id is None or self.entity_key is None or self._busy:
            return
        kind, entity_id = self.entity_key
        try:
            service = self.ctx.generation_service()
            if master:
                if not confirm(self, "Έγκριση ως Master", "Η επιλεγμένη εικόνα θα ορίζει την ταυτότητα. Το προηγούμενο master αρχειοθετείται και το αρχείο του διατηρείται. Συνέχεια;"):
                    return
                service.approve_asset_as_master(kind, entity_id, self.result_id)
            else:
                ref = self.ctx.repos.references.find_by_asset(kind, entity_id, self.result_id)
                if ref is None:
                    ref = self.ctx.repos.references.add(kind, entity_id, self.result_id, role=self.controls.role.currentData())
                if ref.role in ("master", "master_archived"):
                    show_info(self, "Έγκριση", "Για master εικόνα χρησιμοποίησε τη ρητή επιλογή «Έγκριση ως Master».")
                    return
                service.approve_reference(ref.id)
            self.refresh_assets(self.result_id)
            self._refresh_board()
            self.banner.show_message("Η εικόνα εγκρίθηκε.", "success")
            self.ctx.events.notify_entity(kind)
        except Exception as exc:
            show_error(self, "Έγκριση εικόνας", str(exc), exception=exc)

    def _previous(self):
        asset = self.assets.get(self.result_id)
        if asset is None:
            return
        parent = (asset.meta_json or {}).get("source_asset_id")
        ids = list(self.assets)
        index = ids.index(asset.id)
        previous = parent or (ids[index + 1] if index + 1 < len(ids) else None)
        if previous:
            self.refresh_assets(previous)
            self.banner.show_message("Προβολή προηγούμενης εικόνας από το ιστορικό. Δεν έγινε νέα παραγωγή.")

    def _inspect_reference(self, asset_id):
        asset = self.ctx.repos.assets.get(asset_id)
        if asset is None:
            show_error(self, "Preview reference", "Η εικόνα δεν βρέθηκε.")
            return
        try:
            dialog = QDialog(self)
            dialog.setWindowTitle(f"Reference — {asset.title}")
            dialog.resize(900, 650)
            layout = QVBoxLayout(dialog)
            viewer = ImageView()
            viewer.set_path(self.ctx.store.absolute_path(asset.relative_path))
            layout.addWidget(viewer)
            self.reference_preview = dialog
            dialog.open()
        except Exception as exc:
            show_error(self, "Preview reference", str(exc), exception=exc)
