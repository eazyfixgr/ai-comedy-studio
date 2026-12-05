"""Dark studio theme and app icon."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QPixmap,
    QPolygonF,
)
from PySide6.QtWidgets import QApplication, QPushButton, QWidget

ACCENT = "#f4a623"
ACCENT_HOVER = "#ffbb52"
BG = "#0e1117"
SIDEBAR = "#12161f"
PANEL = "#161b26"
CARD = "#171d29"
BORDER = "#272f40"
TEXT = "#e8ebf3"
MUTED = "#8e97ab"
GREEN = "#3ecf8e"
RED = "#ff5c6c"
BLUE = "#5c8dff"
YELLOW = "#ffc857"

STYLESHEET = f"""
* {{
    font-family: "Segoe UI", "Noto Sans", sans-serif;
    font-size: 13px;
    color: {TEXT};
    outline: none;
}}
QMainWindow, QDialog {{
    background: {BG};
}}
QWidget#sidebar {{
    background: {SIDEBAR};
    border-right: 1px solid {BORDER};
}}
QWidget#contentArea {{
    background: {BG};
}}
QLabel#appName {{
    font-size: 17px;
    font-weight: 700;
    color: {TEXT};
}}
QLabel#appTagline, QLabel#muted {{
    color: {MUTED};
    font-size: 12px;
}}
QLabel#pageTitle {{
    font-size: 24px;
    font-weight: 700;
}}
QLabel#pageSubtitle {{
    color: {MUTED};
    font-size: 13px;
}}
QLabel#sectionTitle {{
    font-size: 15px;
    font-weight: 600;
}}
QLabel#heroTitle {{
    font-size: 20px;
    font-weight: 700;
}}
QLabel#valueBig {{
    font-size: 22px;
    font-weight: 700;
}}
QLabel#mono {{
    font-family: "Cascadia Mono", "Consolas", monospace;
    color: {MUTED};
    font-size: 11px;
}}
QFrame[card="true"] {{
    background: {PANEL};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}
QFrame[card="true"][selectable="true"]:hover {{
    border-color: #3a465d;
}}
QFrame[card="true"][selected="true"] {{
    border: 2px solid {ACCENT};
    background: #1d2432;
}}
QFrame[panel="true"] {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 10px;
}}
QFrame[section="true"] {{
    background: {PANEL};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}
QPushButton {{
    background: #222a3a;
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 7px 14px;
    color: {TEXT};
}}
QPushButton:hover {{
    background: #2a3447;
    border-color: #3a465d;
}}
QPushButton:pressed {{
    background: #1c2330;
}}
QPushButton:disabled {{
    color: #5c6578;
    background: #181e29;
    border-color: #232b3a;
}}
QPushButton[variant="primary"] {{
    background: {ACCENT};
    border: 1px solid {ACCENT};
    color: #1b1305;
    font-weight: 600;
}}
QPushButton[variant="primary"]:hover {{
    background: {ACCENT_HOVER};
    border-color: {ACCENT_HOVER};
}}
QPushButton[variant="primary"]:disabled {{
    background: #4a3a1c;
    border-color: #4a3a1c;
    color: #8b7340;
}}
QPushButton[variant="danger"] {{
    background: transparent;
    border: 1px solid #5a2a33;
    color: {RED};
}}
QPushButton[variant="danger"]:hover {{
    background: #2a171d;
    border-color: {RED};
}}
QPushButton[variant="ghost"] {{
    background: transparent;
    border: 1px solid transparent;
    color: {MUTED};
    padding: 5px 9px;
}}
QPushButton[variant="ghost"]:hover {{
    background: #202838;
    color: {TEXT};
}}
QPushButton[variant="chip"] {{
    background: #1a2130;
    border: 1px solid {BORDER};
    border-radius: 13px;
    padding: 5px 12px;
    color: {MUTED};
    font-size: 12px;
}}
QPushButton[variant="chip"]:hover {{
    color: {TEXT};
    border-color: {ACCENT};
}}
QPushButton#navButton {{
    background: transparent;
    border: none;
    border-left: 3px solid transparent;
    border-radius: 0;
    padding: 10px 14px;
    text-align: left;
    color: {MUTED};
    font-size: 13px;
}}
QPushButton#navButton:hover {{
    background: #1a202d;
    color: {TEXT};
}}
QPushButton#navButton:checked {{
    background: #1e2533;
    border-left: 3px solid {ACCENT};
    color: {TEXT};
    font-weight: 600;
}}
QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox {{
    background: #10151f;
    border: 1px solid {BORDER};
    border-radius: 7px;
    padding: 6px 9px;
    selection-background-color: {ACCENT};
    selection-color: #1b1305;
}}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus,
QSpinBox:focus, QDoubleSpinBox:focus {{
    border-color: {ACCENT};
}}
QLineEdit::placeholder {{
    color: #5f687b;
}}
QComboBox::drop-down {{
    border: none;
    width: 22px;
}}
QComboBox QAbstractItemView {{
    background: #151b26;
    border: 1px solid {BORDER};
    selection-background-color: #293346;
    outline: none;
    padding: 4px;
}}
QListWidget, QTableWidget, QTreeWidget {{
    background: #10151f;
    border: 1px solid {BORDER};
    border-radius: 8px;
    alternate-background-color: #121824;
}}
QListWidget::item {{
    padding: 8px 10px;
    border-bottom: 1px solid #1a2130;
    border-radius: 6px;
}}
QListWidget::item:selected {{
    background: #263044;
    color: {TEXT};
}}
QListWidget::item:hover {{
    background: #1c2433;
}}
QHeaderView::section {{
    background: #161c28;
    color: {MUTED};
    border: none;
    border-bottom: 1px solid {BORDER};
    padding: 7px 8px;
    font-size: 12px;
}}
QTableWidget {{
    gridline-color: #1e2635;
}}
QTableWidget::item {{
    padding: 6px;
}}
QTableWidget::item:selected {{
    background: #263044;
    color: {TEXT};
}}
QTabWidget::pane {{
    border: 1px solid {BORDER};
    border-radius: 10px;
    background: {PANEL};
    top: -1px;
}}
QTabBar {{
    background: transparent;
}}
QTabBar::tab {{
    background: transparent;
    color: {MUTED};
    padding: 8px 16px;
    border: none;
    border-bottom: 2px solid transparent;
    margin-right: 4px;
}}
QTabBar::tab:selected {{
    color: {TEXT};
    border-bottom: 2px solid {ACCENT};
    font-weight: 600;
}}
QTabBar::tab:hover {{
    color: {TEXT};
}}
QGroupBox {{
    border: 1px solid {BORDER};
    border-radius: 10px;
    margin-top: 14px;
    padding: 14px 12px 10px 12px;
    font-weight: 600;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: {MUTED};
}}
QLabel[badge] {{
    border-radius: 10px;
    padding: 3px 9px;
    font-size: 11px;
    font-weight: 600;
    background: #232b3a;
    color: {MUTED};
}}
QLabel[badge="approved"] {{
    background: #153328;
    color: {GREEN};
}}
QLabel[badge="needs_review"] {{
    background: #332a14;
    color: {YELLOW};
}}
QLabel[badge="draft"] {{
    background: #202838;
    color: #aeb7c9;
}}
QLabel[badge="rejected"], QLabel[badge="failed"] {{
    background: #341820;
    color: {RED};
}}
QLabel[badge="running"] {{
    background: #172b44;
    color: #82b4ff;
}}
QLabel[badge="succeeded"] {{
    background: #153328;
    color: {GREEN};
}}
QLabel[badge="queued"], QLabel[badge="cancelled"], QLabel[badge="interrupted"] {{
    background: #242b39;
    color: #aeb7c9;
}}
QLabel[banner] {{
    border-radius: 8px;
    padding: 8px 12px;
    background: #1a2230;
    color: {MUTED};
}}
QLabel[banner="warning"] {{
    background: #2b2413;
    color: #ffd479;
}}
QLabel[banner="error"] {{
    background: #2c161c;
    color: #ff8c99;
}}
QLabel[banner="success"] {{
    background: #133024;
    color: {GREEN};
}}
QLabel[dot] {{
    font-size: 14px;
}}
QProgressBar {{
    background: #0f141d;
    border: 1px solid {BORDER};
    border-radius: 5px;
    height: 8px;
    text-align: center;
    font-size: 0px;
}}
QProgressBar::chunk {{
    background: {ACCENT};
    border-radius: 4px;
}}
QScrollArea {{
    border: none;
    background: transparent;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: #2b3446;
    border-radius: 4px;
    min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{
    background: #3a465d;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
}}
QScrollBar::handle:horizontal {{
    background: #2b3446;
    border-radius: 4px;
    min-width: 30px;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0px;
}}
QSplitter::handle {{
    background: transparent;
    width: 4px;
}}
QSplitter::handle:hover {{
    background: #232c3c;
}}
QStatusBar {{
    background: {SIDEBAR};
    border-top: 1px solid {BORDER};
    color: {MUTED};
    font-size: 11px;
}}
QToolTip {{
    background: #0b0e14;
    color: {TEXT};
    border: 1px solid {BORDER};
    padding: 5px;
}}
QCheckBox {{
    spacing: 7px;
    color: {TEXT};
}}
QCheckBox::indicator {{
    width: 15px;
    height: 15px;
    border-radius: 4px;
    border: 1px solid #3a465d;
    background: #10151f;
}}
QCheckBox::indicator:checked {{
    background: {ACCENT};
    border-color: {ACCENT};
}}
QCheckBox::indicator:hover {{
    border-color: {ACCENT};
}}
QRadioButton {{
    spacing: 7px;
}}
QMenu {{
    background: #151b26;
    border: 1px solid {BORDER};
    padding: 4px;
}}
QMenu::item {{
    padding: 6px 18px;
    border-radius: 5px;
}}
QMenu::item:selected {{
    background: #263044;
}}
QMessageBox {{
    background: {PANEL};
}}
"""


def apply_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(BG))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.Base, QColor("#10151f"))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#121824"))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor("#0b0e14"))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.Text, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.Button, QColor("#222a3a"))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.BrightText, QColor(RED))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(ACCENT))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#1b1305"))
    palette.setColor(QPalette.ColorRole.Link, QColor(BLUE))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(MUTED))
    disabled = QPalette.ColorGroup.Disabled
    palette.setColor(disabled, QPalette.ColorRole.Text, QColor("#5c6578"))
    palette.setColor(disabled, QPalette.ColorRole.WindowText, QColor("#5c6578"))
    palette.setColor(disabled, QPalette.ColorRole.ButtonText, QColor("#5c6578"))
    app.setPalette(palette)
    app.setStyleSheet(STYLESHEET)
    font = QFont("Segoe UI", 10)
    font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    app.setFont(font)


def repolish(widget: QWidget) -> None:
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


def set_button_variant(button: QPushButton, variant: str) -> None:
    button.setProperty("variant", variant)
    repolish(button)


def make_app_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(_icon_pixmap(size))
    return icon


def _icon_pixmap(size: int) -> QPixmap:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    rect = QRectF(1, 1, size - 2, size - 2)

    gradient = QLinearGradient(0, 0, size, size)
    gradient.setColorAt(0, QColor("#1b2434"))
    gradient.setColorAt(1, QColor("#0c0f16"))
    path = QPainterPath()
    radius = size * 0.22
    path.addRoundedRect(rect, radius, radius)
    painter.fillPath(path, gradient)
    painter.setPen(QPen(QColor(ACCENT), max(1.0, size * 0.045)))
    painter.drawPath(path)

    # Clapperboard stripes
    stripe_rect = QRectF(size * 0.22, size * 0.22, size * 0.56, size * 0.16)
    painter.save()
    painter.setClipPath(path)
    painter.fillRect(stripe_rect, QColor("#222b3c"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(ACCENT))
    step = size * 0.10
    x = size * 0.16
    while x < size * 0.82:
        painter.drawPolygon(
            QPolygonF(
                [
                    QPointF(x, size * 0.22),
                    QPointF(x + step * 0.55, size * 0.22),
                    QPointF(x + step * 0.25, size * 0.38),
                    QPointF(x - step * 0.30, size * 0.38),
                ]
            )
        )
        x += step
    painter.restore()

    play = QPainterPath()
    play.moveTo(size * 0.40, size * 0.48)
    play.lineTo(size * 0.40, size * 0.80)
    play.lineTo(size * 0.68, size * 0.64)
    play.closeSubpath()
    painter.fillPath(play, QColor(ACCENT))

    painter.end()
    return pixmap
