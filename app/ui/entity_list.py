"""Left-hand entity list used by the studio pages."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.database.models import Series
from app.ui.theme import set_button_variant
from app.ui.widgets import Card


class EntityItem(QWidget):
    def __init__(self, name: str, subtitle: str):
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(1)
        name_label = QLabel(name)
        name_label.setStyleSheet("background: transparent; font-weight: 600;")
        subtitle_label = QLabel(subtitle)
        subtitle_label.setObjectName("muted")
        subtitle_label.setStyleSheet("background: transparent; font-size: 11px;")
        layout.addWidget(name_label)
        layout.addWidget(subtitle_label)


class EntityListPane(Card):
    selection_changed = Signal(str)
    create_requested = Signal()
    filter_changed = Signal()

    def __init__(
        self,
        create_text: str,
        empty_hint: str = "Δεν υπάρχουν εγγραφές ακόμη.",
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.empty_hint = empty_hint
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        top = QHBoxLayout()
        title = QLabel("Βιβλιοθήκη")
        title.setObjectName("sectionTitle")
        top.addWidget(title, 1)
        self.new_button = QPushButton(create_text)
        set_button_variant(self.new_button, "primary")
        self.new_button.clicked.connect(self.create_requested.emit)
        top.addWidget(self.new_button)
        layout.addLayout(top)

        self.series_combo = QComboBox()
        self.series_combo.addItem("Όλες οι σειρές", None)
        self.series_combo.currentIndexChanged.connect(lambda: self.filter_changed.emit())
        layout.addWidget(self.series_combo)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Αναζήτηση…")
        self.search_edit.textChanged.connect(lambda: self.filter_changed.emit())
        layout.addWidget(self.search_edit)

        self.list_widget = QListWidget()
        self.list_widget.setAlternatingRowColors(False)
        self.list_widget.currentItemChanged.connect(self._on_selection)
        layout.addWidget(self.list_widget, 1)

        self.hint_label = QLabel(empty_hint)
        self.hint_label.setObjectName("muted")
        self.hint_label.setWordWrap(True)
        self.hint_label.hide()
        layout.addWidget(self.hint_label)

    def populate_series(self, series_list: list[Series], active: str | None = None) -> None:
        current = active if active is not None else self.series_combo.currentData()
        self.series_combo.blockSignals(True)
        self.series_combo.clear()
        self.series_combo.addItem("Όλες οι σειρές", None)
        for series in series_list:
            self.series_combo.addItem(series.name, series.id)
        index = self.series_combo.findData(current)
        self.series_combo.setCurrentIndex(index if index >= 0 else 0)
        self.series_combo.blockSignals(False)

    def selected_series_id(self) -> str | None:
        return self.series_combo.currentData()

    def set_series(self, series_id: str | None) -> None:
        index = self.series_combo.findData(series_id)
        if index >= 0:
            self.series_combo.setCurrentIndex(index)

    def set_items(self, items: list[tuple[str, str, str]]) -> None:
        current_id = self.current_id()
        self.list_widget.blockSignals(True)
        self.list_widget.clear()
        for entity_id, name, subtitle in items:
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, entity_id)
            widget = EntityItem(name, subtitle)
            item.setSizeHint(QSize(200, 46))
            self.list_widget.addItem(item)
            self.list_widget.setItemWidget(item, widget)
        self.list_widget.blockSignals(False)
        self.hint_label.setVisible(not items)
        if current_id:
            self.select(current_id)
        elif items:
            self.list_widget.setCurrentRow(0)

    def current_id(self) -> str:
        item = self.list_widget.currentItem()
        if item is None:
            return ""
        return str(item.data(Qt.ItemDataRole.UserRole) or "")

    def select(self, entity_id: str) -> None:
        for row in range(self.list_widget.count()):
            item = self.list_widget.item(row)
            if str(item.data(Qt.ItemDataRole.UserRole)) == entity_id:
                self.list_widget.setCurrentItem(item)
                return

    def clear_selection(self) -> None:
        self.list_widget.blockSignals(True)
        self.list_widget.clearSelection()
        self.list_widget.setCurrentItem(None)
        self.list_widget.blockSignals(False)

    def search_text(self) -> str:
        return self.search_edit.text().strip()

    def _on_selection(self, current: QListWidgetItem | None, _previous) -> None:
        if current is None:
            self.selection_changed.emit("")
            return
        self.selection_changed.emit(str(current.data(Qt.ItemDataRole.UserRole) or ""))
