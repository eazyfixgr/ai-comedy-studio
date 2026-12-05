"""Worker types and durable per-step checkpoints; no Qt widgets here."""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from app.core.errors import JobCancelled
from app.database.repositories.jobs import JobRepository


@dataclass
class JobCallbacks:
    on_finished: Callable[[Any], None] | None = None
    on_failed: Callable[[str], None] | None = None
    on_cancelled: Callable[[], None] | None = None


class JobContext:
    def __init__(self, job_id, cancel_event, progress_callback, jobs: JobRepository | None = None):
        self.job_id = job_id
        self._cancel_event = cancel_event
        self._progress_callback = progress_callback
        self._jobs = jobs

    def is_cancelled(self) -> bool:
        return self._cancel_event.is_set()

    def check_cancelled(self) -> None:
        if self.is_cancelled():
            raise JobCancelled("Η εργασία ακυρώθηκε από τον χρήστη.")

    def progress(self, percent: int, message: str = "") -> None:
        # Reporting progress must not discard a completed, possibly paid response.
        self._progress_callback(max(0, min(100, int(percent))), message)

    def checkpoint(self, step_id: str) -> dict | None:
        row = self._jobs.get(self.job_id)
        return (row.result_json or {}).get("checkpoints", {}).get(step_id) if row else None

    def begin_step(self, step_id: str) -> None:
        self.check_cancelled()
        self._jobs.update_result(self.job_id, {"in_flight_step": step_id})

    def complete_step(self, step_id: str, result: dict) -> None:
        self._jobs.save_checkpoint(self.job_id, step_id, result)


class StepProgress:
    def __init__(self, context: JobContext, index: int, total: int):
        self.context, self.index, self.total = context, index, total
        self.job_id = context.job_id

    def progress(self, percent: int, message: str = "") -> None:
        self.context.progress(int((self.index * 100 + percent) / self.total), message)

    def check_cancelled(self) -> None:
        self.context.check_cancelled()


@dataclass
class QueuedJob:
    id: str
    job_type: str
    title: str
    provider: str
    func: Callable[[JobContext], Any]
    cancel_event: threading.Event = field(default_factory=threading.Event)
    max_attempts: int = 1
