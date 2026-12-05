from __future__ import annotations

import time

from PySide6.QtCore import QEventLoop, QTimer

from app.ai.providers.base import ProviderError
from app.core.job_queue import JobCallbacks


def _wait_for(condition, timeout_ms: int = 5000) -> bool:
    started = time.monotonic()
    while time.monotonic() - started < timeout_ms / 1000:
        if condition():
            return True
        loop = QEventLoop()
        QTimer.singleShot(20, loop.quit)
        loop.exec()
    return condition()


def test_job_success_updates_database_and_callback(studio):
    results: list[object] = []
    callbacks = JobCallbacks(on_finished=results.append)
    job_id = studio.job_queue.submit(
        "test.success",
        "Successful test job",
        lambda _ctx: {"asset_ids": ["x"], "cost_usd": 0.25},
        callbacks=callbacks,
    )
    assert _wait_for(lambda: bool(results))
    record = studio.repos.jobs.get(job_id)
    assert record is not None
    assert record.status == "succeeded"
    assert abs(record.cost_usd - 0.25) < 1e-6
    assert results[0]["asset_ids"] == ["x"]


def test_job_failure_reports_message(studio):
    failures: list[str] = []
    callbacks = JobCallbacks(on_failed=failures.append)

    def fail(_ctx):
        raise ProviderError("Το API απέτυχε για δοκιμή.")

    job_id = studio.job_queue.submit(
        "test.failure", "Failing test job", fail, callbacks=callbacks
    )
    assert _wait_for(lambda: bool(failures))
    record = studio.repos.jobs.get(job_id)
    assert record is not None
    assert record.status == "failed"
    assert "δοκιμή" in record.error


def test_job_cancellation(studio):
    cancelled: list[bool] = []
    callbacks = JobCallbacks(on_cancelled=lambda: cancelled.append(True))

    def slow(job_ctx):
        for _ in range(200):
            job_ctx.check_cancelled()
            time.sleep(0.01)
        return {}

    job_id = studio.job_queue.submit(
        "test.cancel", "Slow test job", slow, callbacks=callbacks
    )
    QTimer.singleShot(50, lambda: studio.job_queue.cancel(job_id))
    assert _wait_for(lambda: bool(cancelled))
    record = studio.repos.jobs.get(job_id)
    assert record is not None
    assert record.status == "cancelled"
