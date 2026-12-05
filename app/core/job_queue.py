"""Single-worker queue with main-thread callbacks and durable diagnostics."""

from __future__ import annotations

import queue
import threading
from typing import Any

from PySide6.QtCore import QObject, Qt, Signal, Slot

from app.ai.providers.base import ProviderError
from app.core.diagnostics import ErrorReport
from app.core.errors import JobCancelled
from app.core.job_types import JobCallbacks, JobContext, QueuedJob
from app.core.redaction import redact, sanitize_data
from app.database.repositories.jobs import JobRepository
from app.logging_setup import get_logger

__all__ = ["JobCallbacks", "JobContext", "JobQueue"]
log = get_logger("jobs")


class JobQueue(QObject):
    job_queued = Signal(str)
    job_started = Signal(str)
    job_progress = Signal(str, int, str)
    job_finished = Signal(str, object)
    job_failed = Signal(str, str)
    job_cancelled = Signal(str)
    queue_changed = Signal()
    error_reported = Signal(object)
    _dispatch_finished = Signal(str, object)
    _dispatch_failed = Signal(str, str)
    _dispatch_cancelled = Signal(str)

    def __init__(self, jobs: JobRepository, parent=None):
        super().__init__(parent)
        self.jobs = jobs
        self._pending = queue.Queue()
        self._active: dict[str, QueuedJob] = {}
        self._callbacks: dict[str, JobCallbacks] = {}
        self._running_id = None
        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._pause_event.set()
        self._dispatch_finished.connect(self._handle_finished, Qt.ConnectionType.QueuedConnection)
        self._dispatch_failed.connect(self._handle_failed, Qt.ConnectionType.QueuedConnection)
        self._dispatch_cancelled.connect(self._handle_cancelled, Qt.ConnectionType.QueuedConnection)
        self._thread = threading.Thread(target=self._run, name="studio-jobs", daemon=True)
        self._thread.start()

    def start(self) -> None:
        """The worker is already started on construction."""

    def submit(
        self, job_type: str, title: str, func, *, provider: str = "",
        meta: dict | None = None, callbacks: JobCallbacks | None = None,
        max_attempts: int = 1, initial_result: dict | None = None,
    ) -> str:
        with self._lock:
            if self._stop_event.is_set():
                raise RuntimeError("Η ουρά έχει κλείσει και δεν δέχεται νέες εργασίες.")
            row = self.jobs.create(
                job_type, title, provider=provider, payload=meta or {}, result=initial_result,
            )
            job = QueuedJob(row.id, job_type, redact(title), provider, func, max_attempts=max_attempts)
            self._active[job.id] = job
            self._callbacks[job.id] = callbacks or JobCallbacks()
            self._pending.put(job)
        self.job_queued.emit(job.id)
        self.queue_changed.emit()
        return job.id

    def cancel(self, job_id: str) -> None:
        with self._lock:
            job = self._active.get(job_id)
            if job is not None:
                job.cancel_event.set()
        self.queue_changed.emit()

    def cancel_all_queued(self) -> None:
        with self._lock:
            for job in self._active.values():
                if job.id != self._running_id:
                    job.cancel_event.set()
        self.queue_changed.emit()

    def pause(self) -> None:
        self._pause_event.clear()
        self.queue_changed.emit()

    def resume(self) -> None:
        self._pause_event.set()
        self.queue_changed.emit()

    def is_paused(self) -> bool:
        return not self._pause_event.is_set()

    def active_job_ids(self) -> list[str]:
        with self._lock:
            return list(self._active)

    def shutdown(self, timeout: float = 5.0) -> bool:
        self._stop_event.set()
        self._pause_event.set()
        with self._lock:
            for job in self._active.values():
                job.cancel_event.set()
        while True:
            try:
                job = self._pending.get_nowait()
            except queue.Empty:
                break
            if job is not None:
                self._cancel_job(job)
                self._finish_bookkeeping(job.id)
        self._pending.put(None)
        self._thread.join(timeout=timeout)
        return not self._thread.is_alive()

    def _run(self) -> None:
        while not self._stop_event.is_set():
            job = self._pending.get()
            if job is None:
                break
            try:
                while not self._pause_event.wait(0.1):
                    if job.cancel_event.is_set() or self._stop_event.is_set():
                        break
                if job.cancel_event.is_set() or self._stop_event.is_set():
                    self._cancel_job(job)
                else:
                    with self._lock:
                        self._running_id = job.id
                    self._execute(job)
            except Exception as exc:
                # Includes persistence errors outside the task itself; keep the queue alive.
                self._fail(job, exc)
            finally:
                self._finish_bookkeeping(job.id)

    def _execute(self, job: QueuedJob) -> None:
        context = JobContext(
            job.id, job.cancel_event,
            lambda value, message: self.job_progress.emit(job.id, value, redact(message)), self.jobs,
        )
        for attempt in range(max(1, job.max_attempts)):
            self.jobs.mark_running(job.id)
            self.job_started.emit(job.id)
            self.queue_changed.emit()
            try:
                context.check_cancelled()
                result = job.func(context)
                context.check_cancelled()
                safe = sanitize_data(result) if isinstance(result, dict) else {"value": redact(result)}
                cost = float(safe.get("cost_usd") or safe.get("estimated_cost_usd") or 0)
                self.jobs.mark_succeeded(job.id, safe, cost)
                self._finish_bookkeeping(job.id)
                self.job_finished.emit(job.id, result)
                self._dispatch_finished.emit(job.id, result)
                return
            except JobCancelled:
                self._cancel_job(job)
                return
            except ProviderError as exc:
                # Only an explicit rejected request is safe to repeat automatically.
                if exc.status_code == 429 and attempt + 1 < job.max_attempts:
                    delay = min(2 ** (attempt + 1), 10)
                    self.job_progress.emit(job.id, 0, f"Νέα προσπάθεια σε {delay}s…")
                    if job.cancel_event.wait(delay):
                        self._cancel_job(job)
                        return
                    continue
                self._fail(job, exc)
                return
            except Exception as exc:
                self._fail(job, exc)
                return

    def _cancel_job(self, job: QueuedJob) -> None:
        try:
            self.jobs.mark_cancelled(job.id)
        except Exception as exc:
            self._fail(job, exc)
            return
        self._finish_bookkeeping(job.id)
        self.job_cancelled.emit(job.id)
        self._dispatch_cancelled.emit(job.id)

    def _fail(self, job: QueuedJob, exc: Exception) -> None:
        report = ErrorReport.capture(
            job.title, exception=exc,
            context={"job_id": job.id, "job_type": job.job_type, "provider": job.provider},
        )
        try:
            self.jobs.mark_failed(job.id, report.message, report.to_dict())
        except Exception as storage_error:
            report = ErrorReport.capture(
                report.title, report.message, exception=exc,
                details=f"Η αποθήκευση της αναφοράς απέτυχε επίσης: {storage_error}",
                context=report.context,
            )
        log.error("%s", report.as_text())
        self._finish_bookkeeping(job.id)
        self.error_reported.emit(report)
        self.job_failed.emit(job.id, report.message)
        self._dispatch_failed.emit(job.id, report.message)

    def _finish_bookkeeping(self, job_id: str) -> None:
        with self._lock:
            changed = self._active.pop(job_id, None) is not None
            if self._running_id == job_id:
                self._running_id = None
                changed = True
        if changed:
            self.queue_changed.emit()

    def _callback(self, job_id: str, name: str, *args) -> None:
        with self._lock:
            callbacks = self._callbacks.pop(job_id, None)
        callback = getattr(callbacks, name, None)
        if callback is not None:
            try:
                callback(*args)
            except Exception as exc:
                report = ErrorReport.capture(
                    "Ενημέρωση οθόνης εργασίας", exception=exc,
                    context={"job_id": job_id, "callback": name},
                )
                log.error("%s", report.as_text())
                self.error_reported.emit(report)

    @Slot(str, object)
    def _handle_finished(self, job_id: str, result: Any) -> None:
        self._callback(job_id, "on_finished", result)

    @Slot(str, str)
    def _handle_failed(self, job_id: str, message: str) -> None:
        self._callback(job_id, "on_failed", message)

    @Slot(str)
    def _handle_cancelled(self, job_id: str) -> None:
        self._callback(job_id, "on_cancelled")
