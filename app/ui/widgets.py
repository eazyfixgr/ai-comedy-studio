"""Reusable UI building blocks."""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Iterable

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.ai.providers.registry import provider_label
from app.context import AppContext
from app.ui.image_settings import ImageSettingsBar as ImageSettingsBar
from app.ui.job_progress import JobProgressPanel as JobProgressPanel
from app.ui.theme import ACCENT, MUTED, repolish, set_button_variant

_PIXMAP_CACHE: dict[str, QPixmap] = {}


def placeholder_pixmap(text: str = "Χωρίς εικόνα", width: int = 480, height: int = 280) -> QPixmap:
    pixmap = QPixmap(width, height)
    gradient = QLinearGradient(0, 0, 0, height)
    gradient.setColorAt(0, QColor("#1b2231"))
    gradient.setColorAt(1, QColor("#111621"))
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.fillRect(pixmap.rect(), gradient)
    painter.setPen(QPen(QColor("#2b3548"), 2))
    painter.drawRoundedRect(6, 6, width - 12, height - 12, 12, 12)
    painter.setPen(QColor(MUTED))
    font = QFont("Segoe UI", max(10, int(height / 22)))
    painter.setFont(font)
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, text)
    painter.end()
    return pixmap


def thumbnail_pixmap(
    path: Path | None, max_size: QSize = QSize(480, 280)
) -> QPixmap:
    if path is None:
        return placeholder_pixmap()
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return placeholder_pixmap("Το αρχείο δεν βρέθηκε")
    key = f"{path}|{mtime}|{max_size.width()}x{max_size.height()}"
    cached = _PIXMAP_CACHE.get(key)
    if cached is not None:
        return cached
    pixmap = QPixmap(str(path))
    if pixmap.isNull():
        return placeholder_pixmap("Μη αναγνώσιμη εικόνα")
    pixmap = pixmap.scaled(
        max_size,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    _PIXMAP_CACHE[key] = pixmap
    return pixmap


class Card(QFrame):
    def __init__(self, parent: QWidget | None = None, section: bool = False):
        super().__init__(parent)
        self.setProperty("card" if not section else "section", True)


class Badge(QLabel):
    def __init__(self, text: str = "", status: str = "draft", parent: QWidget | None = None):
        super().__init__(text, parent)
        self.setProperty("badge", status)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)

    def set_state(self, text: str, status: str) -> None:
        self.setText(text)
        self.setProperty("badge", status)
        repolish(self)


class PageHeader(QWidget):
    def __init__(
        self,
        title: str,
        subtitle: str = "",
        actions: Iterable[QWidget] | None = None,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        text_column = QVBoxLayout()
        text_column.setSpacing(2)
        title_label = QLabel(title)
        title_label.setObjectName("pageTitle")
        text_column.addWidget(title_label)
        if subtitle:
            subtitle_label = QLabel(subtitle)
            subtitle_label.setObjectName("pageSubtitle")
            subtitle_label.setWordWrap(True)
            text_column.addWidget(subtitle_label)
        row.addLayout(text_column, 1)
        for widget in actions or []:
            row.addWidget(widget)


class SectionHeader(QWidget):
    def __init__(
        self,
        title: str,
        subtitle: str = "",
        actions: Iterable[QWidget] | None = None,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        titles = QVBoxLayout()
        titles.setSpacing(1)
        label = QLabel(title)
        label.setObjectName("sectionTitle")
        titles.addWidget(label)
        if subtitle:
            sub = QLabel(subtitle)
            sub.setObjectName("muted")
            sub.setWordWrap(True)
            titles.addWidget(sub)
        row.addLayout(titles, 1)
        for widget in actions or []:
            row.addWidget(widget)


class InfoBanner(QLabel):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setProperty("banner", "")
        self.setWordWrap(True)
        self.hide()

    def show_message(self, text: str, kind: str = "info") -> None:
        self.setProperty("banner", "" if kind == "info" else kind)
        repolish(self)
        self.setText(text)
        self.show()

    def clear(self) -> None:
        self.hide()
        self.setText("")


class EmptyState(QWidget):
    action_clicked = Signal()

    def __init__(
        self,
        title: str,
        body: str,
        action_text: str = "",
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(10)
        layout.addStretch(1)
        icon = QLabel("AI")
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setFixedSize(64, 64)
        icon.setStyleSheet(
            f"background: #1c2433; color: {ACCENT}; border: 1px solid #2c3548; "
            "border-radius: 18px; font-size: 20px; font-weight: 700;"
        )
        layout.addWidget(icon, 0, Qt.AlignmentFlag.AlignHCenter)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("heroTitle")
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title_label.setWordWrap(True)
        layout.addWidget(self.title_label)
        self.body_label = QLabel(body)
        self.body_label.setObjectName("muted")
        self.body_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.body_label.setWordWrap(True)
        layout.addWidget(self.body_label)
        if action_text:
            button = QPushButton(action_text)
            set_button_variant(button, "primary")
            button.clicked.connect(self.action_clicked.emit)
            layout.addWidget(button, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch(2)

    def set_text(self, title: str, body: str) -> None:
        self.title_label.setText(title)
        self.body_label.setText(body)


class AssetCard(QFrame):
    clicked = Signal(str)
    double_clicked = Signal(str)
    action_triggered = Signal(str, str)

    def __init__(
        self,
        asset_id: str,
        title: str,
        subtitle: str = "",
        image_path: Path | None = None,
        badge_text: str = "",
        badge_status: str = "draft",
        actions: list[tuple[str, str]] | None = None,
        image_height: int = 170,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.asset_id = asset_id
        self.setProperty("card", True)
        self.setProperty("selectable", True)
        self.setProperty("selected", False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumWidth(210)
        self.setMaximumWidth(420)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(7)

        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setMinimumHeight(image_height)
        self.image_label.setMaximumHeight(image_height)
        self.image_label.setStyleSheet(
            "background: #0d121a; border-radius: 7px; border: 1px solid #202838;"
        )
        layout.addWidget(self.image_label)
        if image_path is not None:
            self.image_label.setPixmap(
                thumbnail_pixmap(
                    image_path, QSize(420, max(120, image_height))
                )
            )
        else:
            self.image_label.setPixmap(placeholder_pixmap(width=420, height=image_height))

        top_row = QHBoxLayout()
        top_row.setSpacing(6)
        self.badge = Badge(badge_text, badge_status)
        self.badge.setVisible(bool(badge_text))
        top_row.addWidget(self.badge)
        top_row.addStretch(1)
        self.extra_badge = Badge("", "draft")
        self.extra_badge.hide()
        top_row.addWidget(self.extra_badge)
        layout.addLayout(top_row)

        self.title_label = QLabel(title)
        self.title_label.setWordWrap(True)
        font = self.title_label.font()
        font.setWeight(QFont.Weight.DemiBold)
        self.title_label.setFont(font)
        layout.addWidget(self.title_label)

        self.subtitle_label = QLabel(subtitle)
        self.subtitle_label.setObjectName("muted")
        self.subtitle_label.setWordWrap(True)
        self.subtitle_label.setVisible(bool(subtitle))
        layout.addWidget(self.subtitle_label)

        if actions:
            action_row = QHBoxLayout()
            action_row.setSpacing(4)
            for key, label in actions:
                button = QPushButton(label)
                set_button_variant(button, "ghost")
                button.setCursor(Qt.CursorShape.PointingHandCursor)
                button.clicked.connect(
                    lambda _checked=False, action_key=key: self.action_triggered.emit(
                        self.asset_id, action_key
                    )
                )
                action_row.addWidget(button)
            action_row.addStretch(1)
            layout.addLayout(action_row)

    def set_selected(self, selected: bool) -> None:
        self.setProperty("selected", selected)
        repolish(self)

    def set_status(self, text: str, status: str) -> None:
        self.badge.setText(text)
        self.badge.setProperty("badge", status)
        self.badge.setVisible(bool(text))
        repolish(self.badge)

    def set_extra_badge(self, text: str, status: str = "draft") -> None:
        self.extra_badge.setText(text)
        self.extra_badge.setProperty("badge", status)
        self.extra_badge.setVisible(bool(text))
        repolish(self.extra_badge)

    def mousePressEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.asset_id)
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        if event.button() == Qt.MouseButton.LeftButton:
            self.double_clicked.emit(self.asset_id)
        super().mouseDoubleClickEvent(event)


class AssetGrid(QWidget):
    def __init__(self, columns: int = 3, parent: QWidget | None = None):
        super().__init__(parent)
        self.columns = columns
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(12)
        for column in range(columns):
            self.grid.setColumnStretch(column, 1)
        self._widgets: list[QWidget] = []

    def clear(self) -> None:
        while self.grid.count():
            item = self.grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self._widgets = []

    def set_widgets(self, widgets: list[QWidget], columns: int | None = None) -> None:
        self.clear()
        cols = max(1, columns or self.columns)
        for index, widget in enumerate(widgets):
            row, column = divmod(index, cols)
            self.grid.addWidget(widget, row, column)
            self._widgets.append(widget)
        self.grid.setRowStretch(self.grid.rowCount(), 1)


class RoleChecklist(QWidget):
    selection_changed = Signal()

    def __init__(
        self,
        roles: dict[str, str],
        columns: int = 3,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        toolbar = QHBoxLayout()
        toolbar.setSpacing(4)
        select_all = QPushButton("Όλα")
        set_button_variant(select_all, "chip")
        select_all.clicked.connect(lambda: self._set_all(True))
        clear_all = QPushButton("Κανένα")
        set_button_variant(clear_all, "chip")
        clear_all.clicked.connect(lambda: self._set_all(False))
        toolbar.addWidget(select_all)
        toolbar.addWidget(clear_all)
        toolbar.addStretch(1)
        layout.addLayout(toolbar)

        self._checkboxes: list[QCheckBox] = []
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(6)
        items = [(role, label) for role, label in roles.items() if role != "master"]
        for index, (role, label) in enumerate(items):
            checkbox = QCheckBox(label)
            checkbox.setProperty("role", role)
            checkbox.stateChanged.connect(lambda _state: self.selection_changed.emit())
            row, column = divmod(index, columns)
            grid.addWidget(checkbox, row, column)
            self._checkboxes.append(checkbox)
        grid.setColumnStretch(columns, 1)
        layout.addLayout(grid)

    def _set_all(self, checked: bool) -> None:
        for checkbox in self._checkboxes:
            checkbox.setChecked(checked)

    def selected_roles(self) -> list[str]:
        return [
            str(checkbox.property("role"))
            for checkbox in self._checkboxes
            if checkbox.isChecked()
        ]

    def set_selected_roles(self, roles: list[str]) -> None:
        wanted = set(roles)
        for checkbox in self._checkboxes:
            checkbox.setChecked(str(checkbox.property("role")) in wanted)

    def set_enabled(self, enabled: bool) -> None:
        for checkbox in self._checkboxes:
            checkbox.setEnabled(enabled)


def provider_chips(ctx: AppContext) -> QWidget:
    widget = QWidget()
    row = QHBoxLayout(widget)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(6)
    for name in ("openai", "gemini", "elevenlabs"):
        available = ctx.secrets.has_api_key(name)
        badge = Badge(
            f"{provider_label(name)} · {'έτοιμο' if available else 'χωρίς key'}",
            "approved" if available else "draft",
        )
        row.addWidget(badge)
    row.addStretch(1)
    return widget


def labeled_value(label_text: str, value_text: str, hint: str = "") -> QWidget:
    widget = QWidget()
    column = QVBoxLayout(widget)
    column.setContentsMargins(0, 0, 0, 0)
    column.setSpacing(1)
    label = QLabel(label_text)
    label.setObjectName("muted")
    value = QLabel(value_text)
    value.setObjectName("heroTitle")
    column.addWidget(label)
    column.addWidget(value)
    if hint:
        hint_label = QLabel(hint)
        hint_label.setObjectName("muted")
        hint_label.setWordWrap(True)
        column.addWidget(hint_label)
    return widget


def stat_card(label: str, value: str, hint: str = "") -> Card:
    card = Card()
    layout = QVBoxLayout(card)
    layout.setContentsMargins(16, 12, 16, 12)
    layout.setSpacing(2)
    label_widget = QLabel(label)
    label_widget.setObjectName("muted")
    value_widget = QLabel(value)
    value_widget.setObjectName("valueBig")
    layout.addWidget(label_widget)
    layout.addWidget(value_widget)
    if hint:
        hint_widget = QLabel(hint)
        hint_widget.setObjectName("muted")
        layout.addWidget(hint_widget)
    return card


def make_primary(text: str, slot: Callable | None = None) -> QPushButton:
    button = QPushButton(text)
    set_button_variant(button, "primary")
    if slot is not None:
        button.clicked.connect(slot)
    return button


def make_ghost(text: str, slot: Callable | None = None) -> QPushButton:
    button = QPushButton(text)
    set_button_variant(button, "ghost")
    if slot is not None:
        button.clicked.connect(slot)
    return button
