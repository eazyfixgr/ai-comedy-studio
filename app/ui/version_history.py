"""Version history table with restore support."""

from __future__ import annotations

import json

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.context import AppContext
from app.ui.helpers import confirm, format_dt, show_info
from app.ui.theme import set_button_variant


class VersionHistoryPanel(QWidget):
    restored = Signal()

    def __init__(
        self,
        ctx: AppContext,
        entity_type: str,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.ctx = ctx
        self.entity_type = entity_type
        self.entity_id = ""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        note = QLabel(
            "Κάθε αποθήκευση δημιουργεί έκδοση. Η επαναφορά δεν διαγράφει εικόνες ή "
            "assets· αλλάζει μόνο τα πεδία της ταυτότητας."
        )
        note.setObjectName("muted")
        note.setWordWrap(True)
        layout.addWidget(note)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["Έκδοση", "Ημερομηνία", "Σημείωση", ""]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        self.table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )
        self.table.horizontalHeader().setSectionResizeMode(
            3, QHeaderView.ResizeMode.ResizeToContents
        )
        layout.addWidget(self.table)

    def set_entity(self, entity_type: str, entity_id: str) -> None:
        self.entity_type = entity_type
        self.entity_id = entity_id
        self.reload()

    def reload(self) -> None:
        self.table.setRowCount(0)
        if not self.entity_id:
            return
        versions = self.ctx.repos.versions.list_for(self.entity_type, self.entity_id)
        for row_index, version in enumerate(versions):
            self.table.insertRow(row_index)
            version_item = QTableWidgetItem(f"v{version.version}")
            version_item.setToolTip(
                json.dumps(version.snapshot_json, ensure_ascii=False, indent=2)[:1200]
            )
            self.table.setItem(row_index, 0, version_item)
            self.table.setItem(
                row_index, 1, QTableWidgetItem(format_dt(version.created_at))
            )
            self.table.setItem(row_index, 2, QTableWidgetItem(version.note))
            button = QPushButton("Επαναφορά")
            set_button_variant(button, "ghost")
            button.clicked.connect(
                lambda _checked=False, v=version: self._restore(v)
            )
            self.table.setCellWidget(row_index, 3, button)

    def _restore(self, version) -> None:
        if not confirm(
            self,
            "Επαναφορά έκδοσης",
            f"Να επαναφερθεί η έκδοση v{version.version}; Θα δημιουργηθεί νέα έκδοση "
            "με τα πεδία της παλιάς και δεν θα διαγραφεί κανένα asset.",
        ):
            return
        repo = {
            "character": self.ctx.repos.characters,
            "location": self.ctx.repos.locations,
            "prop": self.ctx.repos.props,
        }.get(self.entity_type)
        if repo is None:
            return
        repo.restore(
            self.entity_id,
            version.snapshot_json,
            note=f"Επαναφορά από v{version.version}",
        )
        self.reload()
        self.restored.emit()
        show_info(self, "Επαναφορά", "Η έκδοση επαναφέρθηκε με επιτυχία.")
