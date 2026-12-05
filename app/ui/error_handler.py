"""Main-thread delivery for unhandled errors and background job failures."""

from __future__ import annotations

import sys
import threading
from collections import deque

from PySide6.QtCore import QObject, Qt, Signal, Slot
from PySide6.QtWidgets import QApplication

from app.core.diagnostics import ErrorReport
from app.logging_setup import get_logger
from app.ui.error_dialog import ErrorDialog

log = get_logger("diagnostics")


class ErrorHandler(QObject):
    reported = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pending = deque()
        self._seen: set[str] = set()
        self.dialog: ErrorDialog | None = None
        self._old_hooks = None
        self.reported.connect(self._deliver, Qt.ConnectionType.QueuedConnection)

    def report(self, report: ErrorReport) -> None:
        self.reported.emit(report)

    @Slot(object)
    def _deliver(self, report: ErrorReport) -> None:
        if report.report_id in self._seen:
            return
        self._seen.add(report.report_id)
        log.error("%s", report.as_text())
        self._pending.append(report)
        self._show_next()

    def _show_next(self) -> None:
        if self.dialog is not None or not self._pending:
            return
        parent = QApplication.activeWindow()
        if isinstance(parent, ErrorDialog):
            parent = parent.parentWidget()
        self.dialog = ErrorDialog(self._pending.popleft(), parent)
        self.dialog.finished.connect(self._dismissed)
        self.dialog.open()

    def _dismissed(self, _result: int) -> None:
        if self.dialog is not None:
            self.dialog.deleteLater()
        self.dialog = None
        self._show_next()

    def install_hooks(self) -> None:
        if self._old_hooks is not None:
            return
        self._old_hooks = (sys.excepthook, threading.excepthook)
        sys.excepthook = self._unhandled
        threading.excepthook = self._thread_unhandled

    def restore_hooks(self) -> None:
        if self._old_hooks is not None:
            sys.excepthook, threading.excepthook = self._old_hooks
            self._old_hooks = None

    def _unhandled(self, exc_type, exc_value, tb) -> None:
        if issubclass(exc_type, (KeyboardInterrupt, SystemExit)):
            return
        self.report(ErrorReport.capture(
            "Μη αναμενόμενο σφάλμα", exception=exc_value, tb=tb,
            context={"source": "Qt / main thread"},
        ))

    def _thread_unhandled(self, args) -> None:
        if issubclass(args.exc_type, SystemExit):
            return
        self.report(ErrorReport.capture(
            "Σφάλμα background thread", exception=args.exc_value, tb=args.exc_traceback,
            context={"thread": args.thread.name if args.thread else "unknown"},
        ))


def error_handler() -> ErrorHandler:
    app = QApplication.instance()
    if app is None:
        raise RuntimeError("A QApplication is required to display an error report.")
    handler = getattr(app, "_studio_error_handler", None)
    if handler is None:
        handler = ErrorHandler(app)
        app._studio_error_handler = handler
    return handler
