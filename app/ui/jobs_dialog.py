"""Inspect, cancel and explicitly recover jobs, preserving successful checkpoints."""

import json

from PySide6.QtCore import Qt, Slot
from PySide6.QtWidgets import (
    QDialog, QHeaderView, QHBoxLayout, QLabel, QMenu, QPlainTextEdit,
    QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
)

from app.ai.providers.pricing import estimate_image_cost
from app.core.diagnostics import ErrorReport
from app.core.redaction import redact
from app.schemas.jobs import ProductionRequest
from app.ui.error_dialog import ErrorDialog
from app.ui.helpers import check_budget_and_confirm, confirm, format_dt, open_path, show_error, status_label


class JobsDialog(QDialog):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.setWindowTitle("Εργασίες και ανάκτηση")
        self.resize(1000, 700)
        layout = QVBoxLayout(self)
        intro = QLabel(
            "Οι επιτυχημένες εικόνες διατηρούνται. Η συνέχεια εκτελεί μόνο τα εκκρεμή βήματα. "
            "Μετά από διακοπή δεν ξεκινά αυτόματα καμία API κλήση."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)
        toolbar = QHBoxLayout()
        self.pause_button = QPushButton("Παύση ουράς")
        self.pause_button.clicked.connect(self._pause_resume)
        toolbar.addWidget(self.pause_button)
        refresh = QPushButton("Ανανέωση")
        refresh.clicked.connect(self.refresh)
        toolbar.addWidget(refresh)
        toolbar.addStretch(1)
        layout.addLayout(toolbar)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Εργασία", "Κατάσταση", "Βήματα", "Provider", "Χρόνος"])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in range(1, 5):
            self.table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        self.table.currentCellChanged.connect(self._selected)
        layout.addWidget(self.table, 2)
        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setMaximumHeight(220)
        layout.addWidget(self.details, 1)
        actions = QHBoxLayout()
        self.error_button = QPushButton("Αναφορά σφάλματος…")
        self.error_button.clicked.connect(self._show_error)
        actions.addWidget(self.error_button)
        self.results_button = QPushButton("Αποτελέσματα…")
        self.results_button.clicked.connect(self._show_results)
        actions.addWidget(self.results_button)
        self.retry_button = QPushButton("Συνέχεια εκκρεμών βημάτων…")
        self.retry_button.setProperty("variant", "primary")
        self.retry_button.clicked.connect(self._retry)
        actions.addWidget(self.retry_button)
        self.cancel_button = QPushButton("Ακύρωση εργασίας")
        self.cancel_button.clicked.connect(self._cancel)
        actions.addWidget(self.cancel_button)
        actions.addStretch(1)
        close = QPushButton("Κλείσιμο")
        close.clicked.connect(self.accept)
        actions.addWidget(close)
        layout.addLayout(actions)
        ctx.job_queue.queue_changed.connect(self.refresh, Qt.ConnectionType.QueuedConnection)
        self.refresh()

    def _current(self):
        item = self.table.item(self.table.currentRow(), 0)
        return self.ctx.repos.jobs.get(item.data(Qt.ItemDataRole.UserRole)) if item else None

    @Slot()
    def refresh(self) -> None:
        current = self._current()
        selected = current.id if current else None
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        for index, job in enumerate(self.ctx.repos.jobs.list_recent(100)):
            work = (job.payload_json or {}).get("work", {})
            complete = len((job.result_json or {}).get("checkpoints", {}))
            total = len(work.get("steps", [])) or (1 if work.get("candidate") else 0)
            self.table.insertRow(index)
            values = [job.title, status_label(job.status), f"{complete}/{total}" if total else "—",
                      job.provider, format_dt(job.created_at)]
            for column, value in enumerate(values):
                self.table.setItem(index, column, QTableWidgetItem(value))
            self.table.item(index, 0).setData(Qt.ItemDataRole.UserRole, job.id)
            if job.id == selected:
                self.table.setCurrentCell(index, 0)
        self.table.blockSignals(False)
        self.pause_button.setText("Συνέχιση ουράς" if self.ctx.job_queue.is_paused() else "Παύση ουράς")
        self._selected()

    def _selected(self, *_args) -> None:
        row = self._current()
        for button in (self.error_button, self.results_button, self.retry_button, self.cancel_button):
            button.setEnabled(False)
        if row is None:
            self.details.clear()
            return
        result = row.result_json or {}
        self.details.setPlainText(redact(
            f"Job ID: {row.id}\n{row.error}\n\n"
            + json.dumps(result, ensure_ascii=False, indent=2)
        ))
        self.error_button.setEnabled(bool(row.error or result.get("error_report")))
        self.results_button.setEnabled(bool(self._result_ids(row)))
        self.retry_button.setEnabled(
            row.status in ("failed", "cancelled", "interrupted") and "work" in (row.payload_json or {})
        )
        self.cancel_button.setEnabled(row.id in self.ctx.job_queue.active_job_ids())

    def _show_error(self) -> None:
        row = self._current()
        if row is None:
            return
        data = (row.result_json or {}).get("error_report")
        report = ErrorReport.from_dict(data) if data else ErrorReport.capture(
            row.title, row.error, context={"job_id": row.id, "provider": row.provider},
        )
        ErrorDialog(report, self).exec()

    def _retry(self) -> None:
        row = self._current()
        if row is None:
            return
        try:
            work = ProductionRequest.model_validate(row.payload_json["work"])
            done = (row.result_json or {}).get("checkpoints", {})
            pending = [step for step in work.steps if step.step_id not in done]
            estimate = 0.0
            for step in pending:
                estimate += estimate_image_cost(work.provider, work.model, 1, step.quality) or 0
            if not check_budget_and_confirm(self, self.ctx, estimate, "Συνέχεια εκκρεμών βημάτων"):
                return
            uncertain = bool((row.result_json or {}).get("in_flight_step")) and work.provider not in ("mock", "local")
            text = f"Θα παραλειφθούν {len(done)} ολοκληρωμένα βήματα. Να συνεχιστούν τα εκκρεμή;"
            if uncertain:
                text += "\n\nΗ τελευταία API κλήση ενδέχεται να χρεώθηκε. Η νέα προσπάθεια μπορεί να χρεωθεί ξανά."
            if not confirm(self, "Συνέχεια εργασίας", text):
                return
            self.ctx.production.retry(row.id, allow_uncertain=uncertain)
            self.refresh()
        except Exception as exc:
            show_error(self, "Ανάκτηση εργασίας", str(exc), exception=exc)

    def _cancel(self) -> None:
        row = self._current()
        if row is not None:
            self.ctx.job_queue.cancel(row.id)

    def _pause_resume(self) -> None:
        if self.ctx.job_queue.is_paused():
            self.ctx.job_queue.resume()
        else:
            self.ctx.job_queue.pause()
        self.refresh()

    @staticmethod
    def _result_ids(row):
        result = row.result_json or {}
        ids = list(result.get("asset_ids", []))
        for checkpoint in result.get("checkpoints", {}).values():
            ids.extend(checkpoint.get("asset_ids", []))
        return list(dict.fromkeys(ids))

    def _show_results(self) -> None:
        row = self._current()
        if row is None:
            return
        menu = QMenu(self)
        for asset_id in self._result_ids(row):
            asset = self.ctx.repos.assets.get(asset_id)
            if asset is not None:
                path = self.ctx.store.absolute_path(asset.relative_path)
                action = menu.addAction(asset.title or asset.id)
                action.triggered.connect(lambda _checked=False, selected=path: open_path(selected))
        menu.exec(self.results_button.mapToGlobal(self.results_button.rect().bottomLeft()))
