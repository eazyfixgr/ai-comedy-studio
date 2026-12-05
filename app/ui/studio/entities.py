"""Manual entity editing, selection and local persistence."""

from app.ui.dialogs import NewEntityDialog
from app.ui.helpers import confirm, format_dt, open_path, series_name, short_id, show_error, show_info, status_label

ENTITY_FOLDERS = {"character": "characters", "location": "locations", "prop": "props"}


class StudioEntityMixin:
    def repo(self):
        return {
            "character": self.ctx.repos.characters,
            "location": self.ctx.repos.locations,
            "prop": self.ctx.repos.props,
        }[self.entity_type]

    def _refresh_series(self) -> None:
        current = self.list_pane.selected_series_id()
        self.list_pane.populate_series(self.ctx.repos.series.list(), active=current)
        active = self.ctx.active_series_id
        if active and active != self._last_active_series:
            self.list_pane.set_series(active)
        self._last_active_series = active

    def _on_settings_changed(self) -> None:
        self.image_bar.refresh(reset_defaults=True)
        self._refresh_estimates()

    def _refresh_list(self, select_id: str | None = None) -> None:
        entities = self.repo().list(
            series_id=self.list_pane.selected_series_id() or None,
            search=self.list_pane.search_text(),
        )
        self.list_pane.set_items([
            (entity.id, entity.name,
             f"{status_label(entity.status)} · v{entity.version} · {short_id(self.prefix, entity.id)}")
            for entity in entities
        ])
        if select_id:
            self.list_pane.select(select_id)
        if not entities:
            self.entity = None
            self.stack.setCurrentWidget(self.empty_state)

    def _select_entity(self, entity_id: str) -> None:
        if not entity_id:
            self.entity = None
            self.stack.setCurrentWidget(self.empty_state)
            return
        if self.entity is not None and self.entity.id == entity_id:
            return
        if self._busy and self.entity is not None:
            show_info(self, "Εργασία σε εξέλιξη", "Περίμενε πριν αλλάξεις εγγραφή.")
            self.list_pane.select(self.entity.id)
            return
        entity = self.repo().get(entity_id)
        if entity is not None:
            self._load_entity(entity)
        else:
            self._refresh_list()

    def _display_header(self, entity) -> None:
        self.entity_title.setText(entity.name)
        self.entity_badge.set_state(status_label(entity.status), entity.status)
        self.entity_meta.setText(
            f"{short_id(self.prefix, entity.id)} · v{entity.version} · "
            f"{series_name(self.ctx, entity.series_id)} · τελευταία αλλαγή {format_dt(entity.updated_at)}"
        )

    def _load_entity(self, entity, preserve_view: bool = False) -> None:
        self.entity = entity
        self._display_header(entity)
        self.load_identity_form(entity)
        self.references_panel.set_entity(self.entity_type, entity.id)
        self.history_panel.set_entity(self.entity_type, entity.id)
        self.identity_banner.clear()
        if not preserve_view:
            self.concept_banner.clear()
            self.variant_banner.clear()
            self.idea_edit.clear()
            self._clear_candidates()
            self.progress_panel.reset()
        self._refresh_master()
        self._refresh_estimates()
        self.stack.setCurrentWidget(self.editor_scroll)
        self.on_entity_loaded(entity)

    def _new_entity(self) -> None:
        if self._busy:
            return
        dialog = NewEntityDialog(
            self.ctx, self.entity_type, parent=self,
            default_series_id=self.list_pane.selected_series_id() or self.ctx.active_series_id,
        )
        if dialog.exec() != dialog.DialogCode.Accepted:
            return
        values = dialog.values()
        if not values["name"]:
            show_error(self, "Δημιουργία", "Το όνομα είναι υποχρεωτικό.")
            return
        fields = {key: values[key] for key in ("name", "series_id", "description")}
        if self.entity_type == "location":
            fields["location_type"] = values.get("type_key") or "house"
        elif self.entity_type == "prop":
            fields["prop_type"] = values.get("type_key") or "object"
        try:
            entity = self.repo().create(**fields)
        except Exception as exc:
            show_error(self, "Δημιουργία", "Δεν ήταν δυνατή η δημιουργία.", exception=exc)
            return
        self.ctx.events.notify_entity(self.entity_type)
        self.list_pane.set_series(entity.series_id)
        self._refresh_list(select_id=entity.id)
        self.identity_banner.show_message("Η εγγραφή δημιουργήθηκε. Συμπλήρωσε την ταυτότητα.", "success")

    def _save_identity(self, auto: bool = False) -> bool:
        if self.entity is None:
            return False
        fields = self.collect_identity()
        if not str(fields.get("name", "")).strip():
            show_error(self, "Αποθήκευση", "Το όνομα δεν μπορεί να είναι κενό.")
            return False
        try:
            updated = self.repo().update(
                self.entity.id, note="Χειροκίνητη επεξεργασία από το Studio", **fields
            )
        except Exception as exc:
            show_error(self, "Αποθήκευση", "Η αποθήκευση απέτυχε.", exception=exc)
            return False
        if updated is None:
            show_error(self, "Αποθήκευση", "Η εγγραφή δεν βρέθηκε.")
            return False
        self._load_entity(updated, preserve_view=True)
        self._refresh_list()
        self.identity_banner.show_message(
            "Οι αλλαγές αποθηκεύτηκαν πριν την παραγωγή." if auto
            else "Οι αλλαγές αποθηκεύτηκαν ως νέα έκδοση.", "success",
        )
        self.ctx.events.notify_entity(self.entity_type)
        return True

    def _identity_dirty(self) -> bool:
        if self.entity is None:
            return False
        return any(value != getattr(self.entity, key, None)
                   for key, value in self.collect_identity().items())

    def _ensure_identity_saved(self) -> bool:
        return not self._identity_dirty() or self._save_identity(auto=True)

    def _reset_identity_form(self) -> None:
        if self.entity is not None:
            fresh = self.repo().get(self.entity.id)
            if fresh is not None:
                self.load_identity_form(fresh)
                self.identity_banner.show_message("Τα πεδία επαναφέρθηκαν.", "info")

    def _delete_entity(self) -> None:
        if self.entity is None or self._busy:
            return
        if not confirm(
            self, "Διαγραφή εγγραφής",
            f"Να διαγραφεί «{self.entity.name}»; Τα αρχεία εικόνων παραμένουν στον δίσκο.",
            dangerous=True,
        ):
            return
        self.repo().delete(self.entity.id)
        self.ctx.events.notify_entity(self.entity_type)
        self.entity = None
        self._refresh_list()
        if not self.list_pane.current_id():
            self.stack.setCurrentWidget(self.empty_state)

    def _open_entity_folder(self) -> None:
        if self.entity is not None:
            folder = self.ctx.paths.library_dir / ENTITY_FOLDERS[self.entity_type] / self.entity.id
            folder.mkdir(parents=True, exist_ok=True)
            open_path(folder)

    def _open_asset(self, asset_id: str) -> None:
        asset = self.ctx.repos.assets.get(asset_id)
        if asset is not None:
            open_path(self.ctx.store.absolute_path(asset.relative_path))
        else:
            show_error(self, "Άνοιγμα εικόνας", "Το asset δεν βρέθηκε.")

    def _refresh_header(self) -> None:
        if self.entity is None:
            return
        fresh = self.repo().get(self.entity.id)
        if fresh is not None:
            self.entity = fresh
            self._display_header(fresh)
            self.history_panel.reload()

    def _on_references_changed(self) -> None:
        self._refresh_header()
        self._refresh_master()
        self._refresh_list()

    def _on_history_restored(self) -> None:
        if self.entity is not None:
            fresh = self.repo().get(self.entity.id)
            if fresh is not None:
                self._load_entity(fresh, preserve_view=True)
                self._refresh_list()
                self.identity_banner.show_message("Η παλιά έκδοση επαναφέρθηκε ως νέα.", "success")

    def on_show(self) -> None:
        self._refresh_series()
        self.image_bar.refresh()
        self._refresh_list()
