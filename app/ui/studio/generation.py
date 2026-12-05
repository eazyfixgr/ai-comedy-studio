"""UI-side job submission and presentation; worker inputs are captured beforehand."""

from app.core.job_queue import JobCallbacks
from app.ui.helpers import check_budget_and_confirm, format_money, show_error, show_info


class StudioGenerationMixin:
    def _refresh_estimates(self) -> None:
        # Signals can fire while the layout is still being constructed.
        if not hasattr(self, "role_checklist"):
            return
        self.concept_estimate.setText(
            f"Εκτίμηση: {format_money(self.image_bar.estimate_cost(self.count_spin.value()))}"
        )
        roles = self.role_checklist.selected_roles()
        cost = self.image_bar.estimate_cost(self.variant_count_spin.value() * len(roles))
        self.variant_estimate.setText(
            f"Εκτίμηση: {format_money(cost)} ({len(roles)} είδη)" if roles else ""
        )

    def _generation_inputs(self) -> dict:
        return {
            "entity_type": self.entity_type, "entity_id": self.entity.id,
            "provider_name": self.image_bar.provider_name(),
            "size": self.image_bar.size(), "quality": self.image_bar.quality(),
        }

    def _generate_concept(self) -> None:
        if self.entity is None or self._busy or not self._ensure_identity_saved():
            return
        count = self.count_spin.value()
        if not check_budget_and_confirm(
            self, self.ctx, self.image_bar.estimate_cost(count), f"Παραγωγή {count} concept εικόνων",
        ):
            return
        inputs = self._generation_inputs()
        inputs.update(idea=self.idea_edit.toPlainText().strip(), count=count)
        self._set_busy(True, "concept")
        try:
            job_id = self.ctx.production.submit_concepts(
                **inputs, callbacks=JobCallbacks(
                    on_finished=self._on_concept_finished, on_failed=self._on_concept_failed,
                    on_cancelled=self._on_job_cancelled,
                ),
            )
        except Exception as exc:
            self._set_busy(False)
            show_error(self, "Παραγωγή concept", str(exc), exception=exc)
            return
        self.progress_panel.bind(job_id, "Παραγωγή concept…")

    def _generate_variants(self) -> None:
        if self.entity is None or self._busy or not self._ensure_identity_saved():
            return
        if not self._master_exists():
            show_info(self, "Master εικόνα", "Πρέπει πρώτα να εγκρίνεις μία master εικόνα.")
            return
        roles = tuple(self.role_checklist.selected_roles())
        if not roles:
            show_info(self, "Παραλλαγές", "Επίλεξε τουλάχιστον ένα είδος παραλλαγής.")
            return
        count = self.variant_count_spin.value()
        if not check_budget_and_confirm(
            self, self.ctx, self.image_bar.estimate_cost(count * len(roles)), "Παραγωγή παραλλαγών",
        ):
            return
        inputs = self._generation_inputs()
        inputs.update(roles=roles, count_per_role=count)
        self._set_busy(True, "variants")
        try:
            job_id = self.ctx.production.submit_variants(
                **inputs, callbacks=JobCallbacks(
                    on_finished=self._on_variants_finished, on_failed=self._on_variants_failed,
                    on_cancelled=self._on_job_cancelled,
                ),
            )
        except Exception as exc:
            self._set_busy(False)
            show_error(self, "Παραγωγή παραλλαγών", str(exc), exception=exc)
            return
        self.progress_panel.bind(job_id, "Παραγωγή παραλλαγών…")

    def _on_concept_finished(self, result: object) -> None:
        self._set_busy(False)
        self.progress_panel.reset()
        if not isinstance(result, dict):
            return
        ids = result.get("asset_ids", [])
        assets = self.ctx.repos.assets.get_many(ids)
        self.candidates = {asset_id: assets[asset_id] for asset_id in ids if asset_id in assets}
        self.selected_asset_id = next(iter(self.candidates), None)
        self._rebuild_candidates()
        self.concept_banner.show_message(
            f"Δημιουργήθηκαν {len(ids)} προτάσεις. Εκτιμώμενο κόστος "
            f"{format_money(result.get('cost_usd', 0))}. " + " · ".join(result.get("warnings", [])),
            "success",
        )
        self.candidates_banner.show_message("Διάλεξε μία εικόνα και έγκρινέ την ως Master.")
        self.ctx.events.jobs_changed.emit()

    def _on_variants_finished(self, result: object) -> None:
        self._set_busy(False)
        self.progress_panel.reset()
        if isinstance(result, dict):
            self.variant_banner.show_message(
                f"{len(result.get('asset_ids', []))} εικόνες προστέθηκαν στα «Προς έλεγχο». "
                f"Εκτίμηση: {format_money(result.get('cost_usd', 0))}.", "success",
            )
        self.references_panel.reload()
        self.references_panel.tabs.setCurrentIndex(1)
        self.tabs.setCurrentIndex(1)
        self.ctx.events.jobs_changed.emit()

    def _on_concept_failed(self, message: str) -> None:
        self._set_busy(False)
        self.progress_panel.reset()
        self.concept_banner.show_message(message, "error")
        # The queue's error_reported signal opens one complete, copyable report.

    def _on_variants_failed(self, message: str) -> None:
        self._set_busy(False)
        self.progress_panel.reset()
        self.variant_banner.show_message(message, "error")
        self.references_panel.reload()

    def _on_job_cancelled(self) -> None:
        banner = self.variant_banner if self._busy_kind == "variants" else self.concept_banner
        self._set_busy(False)
        self.progress_panel.reset()
        self.references_panel.reload()
        banner.show_message("Η εργασία ακυρώθηκε. Τα ολοκληρωμένα αποτελέσματα διατηρούνται.", "warning")

    def _set_busy(self, busy: bool, kind: str = "") -> None:
        self._busy = busy
        if busy:
            self._busy_kind = kind
        self.generate_button.setEnabled(not busy)
        self.variant_generate_button.setEnabled(not busy and self._master_exists())
        self.approve_master_button.setEnabled(not busy and bool(self.selected_asset_id))
        for widget in (
            self.save_button, self.delete_button, self.list_pane, self.image_bar,
            self.import_reference_button, self.role_checklist, self.variant_count_spin,
            self.count_spin, self.idea_edit,
        ):
            widget.setEnabled(not busy)
        if busy:
            self.progress_panel.show()
