"""Shared reference browser for characters, locations and props."""

from __future__ import annotations

import shutil
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.ai.providers.base import ProviderError
from app.context import AppContext
from app.core.job_queue import JobCallbacks
from app.schemas.constants import role_label
from app.ui.dialogs import ConsistencyReportDialog
from app.ui.helpers import (
    confirm,
    format_dt,
    open_path,
    show_error,
    show_info,
    status_label,
)
from app.ui.widgets import (
    AssetCard,
    AssetGrid,
    InfoBanner,
    SectionHeader,
    make_ghost,
)

APPROVED_ACTIONS = [
    ("check", "Έλεγχος"),
    ("withdraw", "Απόσυρση"),
    ("export", "Εξαγωγή…"),
]
PENDING_ACTIONS = [
    ("approve", "Έγκριση"),
    ("reject", "Απόρριψη"),
    ("check", "Έλεγχος"),
]
REJECTED_ACTIONS = [("restore", "Επαναφορά"), ("delete", "Διαγραφή")]


class ReferencesPanel(QWidget):
    changed = Signal()

    def __init__(
        self,
        ctx: AppContext,
        entity_type: str,
        entity_id: str = "",
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.ctx = ctx
        self.entity_type = entity_type
        self.entity_id = entity_id
        self._check_job_id: str | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        header_row = QHBoxLayout()
        header_row.addWidget(
            SectionHeader(
                "Εικόνες αναφοράς",
                "Διπλό click για άνοιγμα στο Image Studio. Μόνο οι εγκεκριμένες εικόνες χρησιμοποιούνται ως references.",
            ),
            1,
        )
        reload_button = make_ghost("Ανανέωση", self.reload)
        header_row.addWidget(reload_button)
        layout.addLayout(header_row)

        self.banner = InfoBanner()
        layout.addWidget(self.banner)

        self.tabs = QTabWidget()
        self.approved_grid = AssetGrid(columns=2)
        self.pending_grid = AssetGrid(columns=2)
        self.rejected_grid = AssetGrid(columns=2)
        for grid in (self.approved_grid, self.pending_grid, self.rejected_grid):
            grid_container = QWidget()
            grid_layout = QVBoxLayout(grid_container)
            grid_layout.setContentsMargins(10, 10, 10, 10)
            grid_layout.addWidget(grid)
            grid_layout.addStretch(1)
            self.tabs.addTab(grid_container, "")
        layout.addWidget(self.tabs)
        self.reload()

    def set_entity(self, entity_type: str, entity_id: str) -> None:
        self.entity_type = entity_type
        self.entity_id = entity_id
        self.reload()

    def reload(self) -> None:
        if not self.entity_id:
            for grid in (self.approved_grid, self.pending_grid, self.rejected_grid):
                grid.clear()
            self.tabs.setTabText(0, "Εγκεκριμένες (0)")
            self.tabs.setTabText(1, "Προς έλεγχο (0)")
            self.tabs.setTabText(2, "Απορριφθείσες (0)")
            return
        views = self.ctx.repos.references.list(self.entity_type, self.entity_id)
        approved = [view for view in views if view.approved]
        pending = [
            view for view in views if not view.approved and view.review_status != "rejected"
        ]
        rejected = [view for view in views if view.review_status == "rejected"]

        self.approved_grid.set_widgets(
            [self._card(view, approved=True) for view in approved]
        )
        self.pending_grid.set_widgets([self._card(view, approved=False) for view in pending])
        self.rejected_grid.set_widgets(
            [self._card(view, approved=False, rejected=True) for view in rejected]
        )
        self.tabs.setTabText(0, f"Εγκεκριμένες ({len(approved)})")
        self.tabs.setTabText(1, f"Προς έλεγχο ({len(pending)})")
        self.tabs.setTabText(2, f"Απορριφθείσες ({len(rejected)})")
        if not pending and not approved:
            self.tabs.setCurrentIndex(1)

    def _card(self, view, approved: bool, rejected: bool = False) -> AssetCard:
        asset = self.ctx.repos.assets.get(view.asset_id)
        path: Path | None = None
        subtitle_parts = [role_label(view.role), format_dt(view.created_at)]
        if asset is not None:
            thumbnail = self.ctx.store.ensure_thumbnail(asset)
            path = thumbnail or self.ctx.store.absolute_path(asset.relative_path)
            if asset.provider:
                subtitle_parts.append(asset.provider)
            report = (asset.meta_json or {}).get("consistency") or {}
            score = report.get("overall_score") if isinstance(report, dict) else None
            if isinstance(score, (int, float)):
                subtitle_parts.append(f"consistency {score * 100:.0f}%")
        if rejected:
            actions = REJECTED_ACTIONS
            status_text, status_key = status_label("rejected"), "rejected"
        elif approved:
            actions = APPROVED_ACTIONS
            status_text, status_key = "Εγκεκριμένη", "approved"
        else:
            actions = PENDING_ACTIONS
            status_text, status_key = "Προς έλεγχο", "needs_review"

        card = AssetCard(
            view.asset_id,
            title=role_label(view.role),
            subtitle=" · ".join(subtitle_parts),
            image_path=path,
            badge_text=status_text,
            badge_status=status_key,
            actions=actions,
            image_height=160,
        )
        if view.role == "master" and approved:
            card.set_extra_badge("MASTER", "approved")
        elif view.role == "master_archived":
            card.set_extra_badge("Παλιό master", "draft")

        def handle(asset_id: str, key: str) -> None:
            self._handle_action(view, key)

        card.action_triggered.connect(handle)
        card.double_clicked.connect(
            lambda asset_id: self.ctx.events.image_requested.emit(self.entity_type, self.entity_id, asset_id)
        )
        return card

    def _handle_action(self, view, key: str) -> None:
        service = self.ctx.generation_service()
        if key == "approve":
            try:
                service.approve_reference(view.id)
            except ProviderError as exc:
                show_error(self, "Έγκριση", str(exc))
                return
            self._after_change("Η εικόνα εγκρίθηκε και μπορεί να χρησιμοποιηθεί ως reference.")
        elif key == "reject":
            service.reject_reference(view.id)
            self._after_change("Η εικόνα απορρίφθηκε. Το αρχείο παραμένει στον δίσκο.")
        elif key == "withdraw":
            if not confirm(
                self,
                "Απόσυρση έγκρισης",
                "Η εικόνα θα πάψει να χρησιμοποιείται ως reference. "
                "Αν είναι η master εικόνα, οι παραλλαγές θα μπλοκαριστούν μέχρι να "
                "εγκρίνεις νέα master.",
                dangerous=True,
            ):
                return
            service.restore_reference_pending(view.id)
            self._after_change("Η έγκριση ανακλήθηκε.")
        elif key == "restore":
            service.restore_reference_pending(view.id)
            self._after_change("Η εικόνα επέστρεψε σε κατάσταση προς έλεγχο.")
        elif key == "delete":
            if not confirm(
                self,
                "Διαγραφή reference",
                "Θα διαγραφεί η εγγραφή reference. Το αρχείο εικόνας δεν διαγράφεται "
                "από τον δίσκο. Συνέχεια;",
                dangerous=True,
            ):
                return
            service.delete_reference(view.id)
            self._after_change("Η εγγραφή reference διαγράφηκε.")
        elif key == "open":
            self._open_asset(view.asset_id)
        elif key == "export":
            self._export_asset(view.asset_id)
        elif key == "check":
            self._run_check(view.asset_id)

    def _after_change(self, message: str) -> None:
        self.banner.show_message(message, "success")
        self.reload()
        self.changed.emit()
        self.ctx.events.notify_entity(self.entity_type)

    def _open_asset(self, asset_id: str) -> None:
        asset = self.ctx.repos.assets.get(asset_id)
        if asset is None:
            show_error(self, "Άνοιγμα", "Το asset δεν βρέθηκε.")
            return
        open_path(self.ctx.store.absolute_path(asset.relative_path))

    def _export_asset(self, asset_id: str) -> None:
        asset = self.ctx.repos.assets.get(asset_id)
        if asset is None:
            show_error(self, "Εξαγωγή", "Το asset δεν βρέθηκε.")
            return
        source = self.ctx.store.absolute_path(asset.relative_path)
        if not source.is_file():
            show_error(self, "Εξαγωγή", "Το αρχείο δεν βρίσκεται στον δίσκο.")
            return
        suggested = Path.home() / "Pictures" / source.name
        filename, _filters = QFileDialog.getSaveFileName(
            self,
            "Εξαγωγή εικόνας",
            str(suggested),
            "Εικόνες (*.png *.jpg *.jpeg *.webp)",
        )
        if not filename:
            return
        try:
            shutil.copy2(source, filename)
        except OSError as exc:
            show_error(self, "Εξαγωγή", f"Η εξαγωγή απέτυχε: {exc}")
            return
        show_info(self, "Εξαγωγή", f"Η εικόνα αποθηκεύτηκε στο:\n{filename}")

    def _run_check(self, asset_id: str) -> None:
        try:
            provider = self.ctx.registry.resolve_vision()
        except ProviderError as exc:
            show_error(self, "Consistency check", str(exc))
            return
        self.banner.show_message(
            f"Οπτικός έλεγχος σε εξέλιξη με {provider.label}…", "warning"
        )
        callbacks = JobCallbacks(
            on_finished=self._on_check_finished,
            on_failed=self._on_check_failed,
        )
        try:
            self._check_job_id = self.ctx.production.submit_consistency(
                entity_type=self.entity_type, entity_id=self.entity_id, asset_id=asset_id,
                provider_name=provider.name, callbacks=callbacks,
            )
        except Exception as exc:
            self.banner.show_message("Ο έλεγχος δεν ξεκίνησε.", "error")
            show_error(self, "Consistency check", str(exc), exception=exc)

    def _on_check_finished(self, result: object) -> None:
        self._check_job_id = None
        if not isinstance(result, dict):
            return
        report = result.get("report") or {}
        self.banner.show_message("Το consistency report είναι έτοιμο.", "success")
        dialog = ConsistencyReportDialog(
            report,
            provider_label=str(result.get("provider_label", "")),
            warnings=list(result.get("warnings") or []),
            parent=self,
        )
        dialog.exec()
        self.reload()
        self.changed.emit()

    def _on_check_failed(self, message: str) -> None:
        self._check_job_id = None
        self.banner.show_message("Ο έλεγχος απέτυχε.", "error")
        # The shared job error handler displays the complete worker traceback.
