"""Reusable background task progress and cancellation display."""

from PySide6.QtCore import Signal, Slot, Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget

from app.ui.theme import set_button_variant


class JobProgressPanel(QWidget):
    finished = Signal(object)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, job_queue, parent=None):
        super().__init__(parent)
        self.job_queue = job_queue
        self.job_id = None
        self.hide()
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        column = QVBoxLayout()
        self.title_label = QLabel("")
        self.title_label.setObjectName("muted")
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(8)
        column.addWidget(self.title_label)
        column.addWidget(self.progress)
        row.addLayout(column, 1)
        self.cancel_button = QPushButton("Ακύρωση")
        self.cancel_button.setToolTip("Μία ήδη απεσταλμένη API κλήση μπορεί να ολοκληρωθεί πριν την ακύρωση.")
        set_button_variant(self.cancel_button, "ghost")
        self.cancel_button.clicked.connect(self._cancel)
        row.addWidget(self.cancel_button)
        job_queue.job_progress.connect(self._on_progress, Qt.ConnectionType.QueuedConnection)
        job_queue.job_finished.connect(self._on_finished, Qt.ConnectionType.QueuedConnection)
        job_queue.job_failed.connect(self._on_failed, Qt.ConnectionType.QueuedConnection)
        job_queue.job_cancelled.connect(self._on_cancelled, Qt.ConnectionType.QueuedConnection)

    @property
    def is_running(self):
        return self.job_id is not None

    def bind(self, job_id: str, title: str) -> None:
        self.job_id = job_id
        self.title_label.setText(title)
        self.progress.setValue(0)
        self.cancel_button.setEnabled(True)
        self.cancel_button.setText("Ακύρωση")
        self.cancel_button.show()
        self.show()

    def reset(self) -> None:
        self.job_id = None
        self.progress.setValue(0)
        self.title_label.clear()
        self.hide()

    def finish_message(self, text: str, success: bool) -> None:
        self.job_id = None
        self.title_label.setText(text)
        if success:
            self.progress.setValue(100)
        self.cancel_button.hide()
        self.show()

    def _cancel(self) -> None:
        if self.job_id:
            self.job_queue.cancel(self.job_id)
            self.cancel_button.setEnabled(False)
            self.cancel_button.setText("Ακύρωση…")

    @Slot(str, int, str)
    def _on_progress(self, job_id: str, percent: int, message: str) -> None:
        if job_id == self.job_id:
            self.progress.setValue(percent)
            if message:
                self.title_label.setText(message)

    @Slot(str, object)
    def _on_finished(self, job_id: str, result: object) -> None:
        if job_id == self.job_id:
            self.finish_message("Η εργασία ολοκληρώθηκε.", True)
            self.finished.emit(result)

    @Slot(str, str)
    def _on_failed(self, job_id: str, message: str) -> None:
        if job_id == self.job_id:
            self.finish_message("Η εργασία απέτυχε.", False)
            self.failed.emit(message)

    @Slot(str)
    def _on_cancelled(self, job_id: str) -> None:
        if job_id == self.job_id:
            self.finish_message("Η εργασία ακυρώθηκε.", False)
            self.cancelled.emit()
