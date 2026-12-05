"""Master approval, imported references and candidate presentation."""

from PySide6.QtWidgets import QLabel

from app.schemas.constants import role_label
from app.ui.dialogs import ImportReferenceDialog
from app.ui.helpers import confirm, format_dt, show_error, show_info
from app.ui.widgets import AssetCard


class StudioReferenceMixin:
    def _refresh_master(self) -> None:
        while self.master_layout.count():
            widget = self.master_layout.takeAt(0).widget()
            if widget is not None:
                widget.deleteLater()
        if self.entity is None:
            return
        master = self.ctx.repos.references.find_master(self.entity_type, self.entity.id)
        if master is None:
            hint = QLabel("Δεν υπάρχει master. Δημιούργησε concept και έγκρινε μία εικόνα.")
            hint.setObjectName("muted")
            hint.setWordWrap(True)
            self.master_layout.addWidget(hint, 1)
        else:
            asset = self.ctx.repos.assets.get(master.asset_id)
            path = None if asset is None else (
                self.ctx.store.ensure_thumbnail(asset)
                or self.ctx.store.absolute_path(asset.relative_path)
            )
            card = AssetCard(
                master.asset_id, "Master ταυτότητα",
                subtitle=f"{role_label(master.role)} · {format_dt(master.created_at)}",
                image_path=path, badge_text="Εγκεκριμένη", badge_status="approved",
                actions=[("open", "Άνοιγμα")], image_height=170,
            )
            card.action_triggered.connect(lambda asset_id, _key: self._open_asset(asset_id))
            card.clicked.connect(self._open_image_studio)
            card.setMaximumWidth(340)
            self.master_layout.addWidget(card)
            note = QLabel(
                "Αυτή η εικόνα ορίζει την ταυτότητα σε κάθε νέα παραγωγή. "
                "Τα παλαιότερα master διατηρούνται ως αρχειοθετημένες αναφορές."
            )
            note.setObjectName("muted")
            note.setWordWrap(True)
            self.master_layout.addWidget(note, 1)
        self.view_variant_hint(master is not None)

    def view_variant_hint(self, has_master: bool) -> None:
        self.variant_hint.show_message(
            "Οι νέες εικόνες προστίθενται στα «Προς έλεγχο», χωρίς αντικατάσταση εγκεκριμένων."
            if has_master else "Απαιτείται εγκεκριμένη master εικόνα πριν από παραλλαγές.",
            "info" if has_master else "warning",
        )
        self.variant_generate_button.setEnabled(has_master and not self._busy)

    def _master_exists(self) -> bool:
        return self.entity is not None and self.ctx.repos.references.find_master(
            self.entity_type, self.entity.id
        ) is not None

    def _approve_selected_master(self) -> None:
        if self.entity is None or not self.selected_asset_id:
            show_info(self, "Master", "Επίλεξε πρώτα μία υποψήφια εικόνα.")
            return
        if not confirm(
            self, "Έγκριση ως Master",
            "Η επιλεγμένη εικόνα θα ορίζει την ταυτότητα. Τα παλαιότερα master διατηρούνται. Συνέχεια;",
        ):
            return
        try:
            self.ctx.generation_service().approve_asset_as_master(
                self.entity_type, self.entity.id, self.selected_asset_id
            )
        except Exception as exc:
            show_error(self, "Master", "Η έγκριση απέτυχε.", exception=exc)
            return
        self._refresh_header()
        self._refresh_master()
        self.references_panel.reload()
        self._refresh_list()
        self._rebuild_candidates()
        self.candidates_banner.show_message("Η master εικόνα εγκρίθηκε.", "success")
        self.ctx.events.notify_entity(self.entity_type)

    def _clear_candidates(self) -> None:
        self.candidates = {}
        self.selected_asset_id = None
        self.candidate_grid.clear()
        self.candidates_section.hide()
        self.approve_master_button.setEnabled(False)
        self.clear_candidates_button.hide()

    def _rebuild_candidates(self) -> None:
        if self.entity is None or not self.candidates:
            self._clear_candidates()
            return
        master = self.ctx.repos.references.find_master(self.entity_type, self.entity.id)
        cards = []
        for index, (asset_id, asset) in enumerate(self.candidates.items()):
            path = self.ctx.store.ensure_thumbnail(asset) or self.ctx.store.absolute_path(asset.relative_path)
            card = AssetCard(
                asset_id, f"Πρόταση {index + 1:02d}",
                subtitle=f"{asset.provider} · {asset.model}", image_path=path,
                badge_text="Πρόταση", badge_status="draft", actions=[("open", "Άνοιγμα")],
                image_height=150,
            )
            card.set_selected(asset_id == self.selected_asset_id)
            if master is not None and master.asset_id == asset_id:
                card.set_extra_badge("Master", "approved")
                card.set_status("Εγκεκριμένη", "approved")
            card.clicked.connect(self._select_candidate)
            card.double_clicked.connect(self._open_image_studio)
            card.action_triggered.connect(lambda clicked_asset, _key: self._open_asset(clicked_asset))
            cards.append(card)
        self.candidate_grid.set_widgets(cards)
        self.candidates_section.show()
        self.clear_candidates_button.show()
        self.approve_master_button.setEnabled(bool(self.selected_asset_id) and not self._busy)

    def _select_candidate(self, asset_id: str) -> None:
        self.selected_asset_id = asset_id
        self.approve_master_button.setEnabled(not self._busy)
        for card in self.candidate_grid._widgets:
            card.set_selected(card.asset_id == asset_id)

    def _open_image_studio(self, asset_id):
        if self.entity is not None:
            self.ctx.events.image_requested.emit(self.entity_type, self.entity.id, asset_id)

    def _import_reference(self) -> None:
        if self.entity is None or self._busy:
            return
        dialog = ImportReferenceDialog(self.entity_type, self)
        if dialog.exec() != dialog.DialogCode.Accepted:
            return
        path, role, approve = dialog.values()
        if path is None:
            return
        try:
            self.ctx.generation_service().import_reference(
                entity_type=self.entity_type, entity_id=self.entity.id,
                source_path=path, role=role, approve=approve,
            )
        except Exception as exc:
            show_error(self, "Εισαγωγή εικόνας", str(exc), exception=exc)
            return
        self._on_references_changed()
        self.references_panel.reload()
        self.tabs.setCurrentIndex(1)
        self.references_panel.tabs.setCurrentIndex(0 if approve else 1)
        self.variant_banner.show_message(
            f"Η εικόνα εισήχθη ως «{role_label(role)}»"
            + (" και εγκρίθηκε." if approve else " και περιμένει έλεγχο."), "success",
        )
        self.ctx.events.notify_entity(self.entity_type)
