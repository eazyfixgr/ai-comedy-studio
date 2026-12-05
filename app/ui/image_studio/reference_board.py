"""Explicit approved-reference selection; preserves selection order without truncation."""

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout, QWidget

from app.schemas.constants import role_label


class ReferenceBoard(QWidget):
    changed = Signal()
    inspect_requested = Signal(str)

    def __init__(self, store, assets, parent=None):
        super().__init__(parent)
        self.store, self.assets = store, assets
        self.rows = {}
        self._selected = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        note = QLabel("Εγκεκριμένα references της σειράς και της κοινής βιβλιοθήκης. Διπλό click για προεπισκόπηση.")
        note.setWordWrap(True)
        note.setObjectName("muted")
        layout.addWidget(note)
        self.counter = QLabel("")
        layout.addWidget(self.counter)
        buttons = QHBoxLayout()
        clear = QPushButton("Καθαρισμός επιλογής")
        clear.clicked.connect(self.clear_selection)
        buttons.addWidget(clear)
        layout.addLayout(buttons)
        self.list = QListWidget()
        self.list.setIconSize(QSize(48, 48))
        self.list.itemChanged.connect(self._changed)
        self.list.itemDoubleClicked.connect(lambda item: self.inspect_requested.emit(self.rows[item.data(Qt.ItemDataRole.UserRole)]["asset_id"]))
        layout.addWidget(self.list, 1)

    def set_references(self, rows, preferred=None):
        self.rows = {row["id"]: row for row in rows}
        self._selected = [ref_id for ref_id in (self._selected if preferred is None else preferred) if ref_id in self.rows]
        self.list.blockSignals(True)
        self.list.clear()
        for row in rows:
            item = QListWidgetItem(f"{row['owner_name']} · v{row['owner_version']}\n{role_label(row['role'])}")
            item.setData(Qt.ItemDataRole.UserRole, row["id"])
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if row["id"] in self._selected else Qt.CheckState.Unchecked)
            item.setToolTip(f"Reference: {row['id']}\nAsset: {row['asset_id']}")
            asset = self.assets.get(row["asset_id"])
            thumb = self.store.ensure_thumbnail(asset) if asset else None
            if thumb:
                item.setIcon(QIcon(str(thumb)))
            self.list.addItem(item)
        self.list.blockSignals(False)
        self.changed.emit()

    def _changed(self, item):
        ref_id = item.data(Qt.ItemDataRole.UserRole)
        if item.checkState() == Qt.CheckState.Checked and ref_id not in self._selected:
            self._selected.append(ref_id)
        elif item.checkState() != Qt.CheckState.Checked and ref_id in self._selected:
            self._selected.remove(ref_id)
        self.changed.emit()

    def selected_ids(self):
        return tuple(self._selected)

    def clear_selection(self):
        self.set_references(list(self.rows.values()), preferred=[])

    def set_limit(self, maximum, source_id=None, *, active=True):
        if not active:
            self.counter.setText("Το crop δεν χρησιμοποιεί references.")
            self.counter.setStyleSheet("")
            return
        images = {self.rows[ref_id]["asset_id"] for ref_id in self._selected if ref_id in self.rows}
        if source_id:
            images.add(source_id)
        self.counter.setText(f"{len(images)} / {maximum} εικόνες μαζί με την πηγή")
        self.counter.setStyleSheet("color: #ff8c99;" if len(images) > maximum else "")
