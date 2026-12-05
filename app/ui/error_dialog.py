"""Shared error window with complete, sanitized copyable diagnostics."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QDialog, QHBoxLayout, QLabel, QPlainTextEdit,
    QPushButton, QToolButton, QVBoxLayout, QWidget,
)

from app.core.diagnostics import ErrorReport
from app.core.redaction import redact


class ErrorDialog(QDialog):
    def __init__(self, report: ErrorReport, parent: QWidget | None = None):
        super().__init__(parent)
        self.report = report
        self.setObjectName("errorDialog")
        self.setWindowTitle(f"Σφάλμα — {report.title}")
        self.setMinimumSize(540, 280)
        self.resize(740, 340)
        self.setWindowModality(Qt.WindowModality.WindowModal)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(12)

        title = QLabel(report.title)
        title.setObjectName("heroTitle")
        title.setTextFormat(Qt.TextFormat.PlainText)
        title.setWordWrap(True)
        layout.addWidget(title)
        message = QLabel(report.message)
        message.setTextFormat(Qt.TextFormat.PlainText)
        message.setWordWrap(True)
        message.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(message)
        label = QLabel(f"Αναφορά: {report.report_id} · {report.occurred_at}")
        label.setObjectName("muted")
        layout.addWidget(label)

        self.toggle_details = QToolButton()
        self.toggle_details.setText("Τεχνικές λεπτομέρειες")
        self.toggle_details.setCheckable(True)
        self.toggle_details.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.toggle_details.setArrowType(Qt.ArrowType.RightArrow)
        layout.addWidget(self.toggle_details)
        self.details = QPlainTextEdit()
        self.details.setObjectName("errorDetails")
        self.details.setReadOnly(True)
        self.details.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.details.setStyleSheet("font-family: Consolas; font-size: 12px;")
        self.details.setPlainText(report.as_text())
        self.details.setMinimumHeight(240)
        self.details.hide()
        layout.addWidget(self.details, 1)
        self.toggle_details.toggled.connect(self._toggle_details)

        buttons = QHBoxLayout()
        self.copy_button = QPushButton("Αντιγραφή σφάλματος")
        self.copy_button.setObjectName("copyErrorButton")
        self.copy_button.setProperty("variant", "primary")
        self.copy_button.clicked.connect(self.copy_report)
        buttons.addWidget(self.copy_button)
        self.copy_status = QLabel("")
        self.copy_status.setObjectName("muted")
        buttons.addWidget(self.copy_status, 1)
        close = QPushButton("Κλείσιμο")
        close.clicked.connect(self.accept)
        buttons.addWidget(close)
        layout.addLayout(buttons)

    def _toggle_details(self, expanded: bool) -> None:
        self.details.setVisible(expanded)
        self.toggle_details.setArrowType(
            Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow
        )
        self.resize(self.width(), 620 if expanded else 340)

    def copy_report(self) -> None:
        # Redact again in case a newly registered key appears in an older report.
        QApplication.clipboard().setText(redact(self.report.as_text()))
        self.copy_status.setText("Αντιγράφηκε ολόκληρη η αναφορά.")
