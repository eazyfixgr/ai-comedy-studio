"""Target-scoped immutable image history, including imported and cropped assets."""

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QLabel, QListWidget, QListWidgetItem, QVBoxLayout, QWidget

from app.ui.helpers import format_dt


class ImageBrowser(QWidget):
    image_selected = Signal(str)
    source_requested = Signal(str)

    def __init__(self, store, parent=None):
        super().__init__(parent)
        self.store = store
        self.setMinimumWidth(170)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        title = QLabel("Ιστορικό εικόνων")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)
        hint = QLabel("Click: αποτέλεσμα\nΔιπλό click: πηγή για edit")
        hint.setObjectName("muted")
        layout.addWidget(hint)
        self.list = QListWidget()
        self.list.setIconSize(QSize(56, 56))
        self.list.currentItemChanged.connect(self._selected)
        self.list.itemDoubleClicked.connect(lambda item: self.source_requested.emit(item.data(Qt.ItemDataRole.UserRole)))
        layout.addWidget(self.list, 1)
        self.empty = QLabel("Δεν υπάρχουν εικόνες.\nΚάνε import ή παραγωγή.")
        self.empty.setObjectName("muted")
        self.empty.setWordWrap(True)
        layout.addWidget(self.empty)

    def set_assets(self, assets, refs, selected_id=None):
        current = self.list.currentItem()
        selected = selected_id or (current.data(Qt.ItemDataRole.UserRole) if current else None)
        states = {ref.asset_id: (
            "MASTER" if ref.role == "master" and ref.approved else
            "Παλιό master" if ref.role == "master_archived" and ref.approved else
            "Εγκεκριμένη" if ref.approved else
            "Απορρίφθηκε" if ref.review_status == "rejected" else "Προς έλεγχο"
        ) for ref in refs}
        self.list.blockSignals(True)
        self.list.clear()
        for asset in assets:
            item = QListWidgetItem(f"{asset.title or asset.id[:8]}\n{states.get(asset.id, 'Πρόταση')} · {format_dt(asset.created_at)}")
            item.setData(Qt.ItemDataRole.UserRole, asset.id)
            item.setSizeHint(QSize(180, 78))
            item.setToolTip(f"{asset.title}\n{format_dt(asset.created_at)}\n{asset.provider} / {asset.model}\n{asset.id}")
            thumb = self.store.ensure_thumbnail(asset)
            if thumb:
                item.setIcon(QIcon(str(thumb)))
            self.list.addItem(item)
            if asset.id == selected:
                self.list.setCurrentItem(item)
        if self.list.currentRow() < 0 and self.list.count():
            self.list.setCurrentRow(0)
        self.list.blockSignals(False)
        self.empty.setVisible(not assets)
        if self.list.currentItem():
            self.image_selected.emit(self.list.currentItem().data(Qt.ItemDataRole.UserRole))

    def select(self, asset_id):
        for row in range(self.list.count()):
            item = self.list.item(row)
            if item.data(Qt.ItemDataRole.UserRole) == asset_id:
                self.list.setCurrentItem(item)
                return

    def _selected(self, item, _previous):
        if item:
            self.image_selected.emit(item.data(Qt.ItemDataRole.UserRole))
