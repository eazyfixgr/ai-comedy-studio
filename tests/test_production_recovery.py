import json
import threading

import pytest
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from app.ai.providers.base import ProviderError
from app.ai.providers.mock import MockImageProvider
from app.context import AppContext
from app.core.job_queue import JobCallbacks
from app.schemas.providers import ImageResult


def wait_for(predicate):
    for _ in range(500):
        QApplication.processEvents()
        if predicate():
            return True
        QTest.qWait(10)
    return predicate()


class CountingImages(MockImageProvider):
    def __init__(self, fail_at=None):
        self.calls = []
        self.fail_at = fail_at

    def generate(self, request):
        self.calls.append(request)
        if len(self.calls) == self.fail_at:
            raise ProviderError("Σφάλμα δοκιμής", retryable=True)
        result = super().generate(request)
        return ImageResult(**{**result.model_dump(), "estimated_cost_usd": 0.1})


def concepts(ctx, character, **kwargs):
    return ctx.production.submit_concepts(
        provider_name="mock", entity_type="character", entity_id=character.id,
        idea="Η αρχική οδηγία", count=2, size="512x512", quality="low", **kwargs,
    )


def test_inputs_are_frozen_and_credentials_never_persist(studio, character):
    provider = CountingImages()
    studio.production.resolve_provider = lambda *_args: provider
    studio.job_queue.pause()
    completed = []
    job_id = concepts(studio, character, callbacks=JobCallbacks(on_finished=completed.append))
    payload = studio.repos.jobs.get(job_id).payload_json
    studio.repos.characters.update(character.id, description="ΜΕΤΑΒΟΛΗ ΜΕΤΑ ΤΟ ENQUEUE")
    studio.settings.set("providers.image.size", "1536x1024")
    studio.secrets.set_api_key("openai", "sk-secret-never-persist-this-555")
    studio.job_queue.resume()
    assert wait_for(lambda: bool(completed))
    assert len(provider.calls) == 2
    assert all(req.size == "512x512" and req.quality == "low" for req in provider.calls)
    assert all("ΜΕΤΑΒΟΛΗ ΜΕΤΑ ΤΟ ENQUEUE" not in req.prompt for req in provider.calls)
    assert all("Η αρχική οδηγία" in req.prompt for req in provider.calls)
    assert "sk-secret" not in json.dumps(payload)
    assert payload["work"]["entity_version"] == character.version


def test_reopen_and_retry_reuses_successful_steps(studio, character):
    first = CountingImages(fail_at=2)
    studio.production.resolve_provider = lambda *_args: first
    old_id = concepts(studio, character)
    assert wait_for(lambda: studio.repos.jobs.get(old_id).status == "failed")
    assert len(first.calls) == 2  # A transport failure is NOT automatically retried.
    row = studio.repos.jobs.get(old_id)
    checkpoints = row.result_json["checkpoints"]
    assert len(checkpoints) == 1
    previous_asset = next(iter(checkpoints.values()))["asset_ids"][0]
    studio.repos.jobs.mark_running(old_id)  # Model a crash before terminal state persisted.
    assert studio.close()
    reopened = AppContext(studio.paths, studio.settings, studio.secrets)
    try:
        assert reopened.repos.jobs.get(old_id).status == "interrupted"
        assert reopened.interrupted_jobs == 1
        remaining = CountingImages()
        reopened.production.resolve_provider = lambda *_args: remaining
        done = []
        new_id = reopened.production.retry(old_id, callbacks=JobCallbacks(on_finished=done.append))
        assert wait_for(lambda: bool(done))
        assert len(remaining.calls) == 1
        assert len(done[0]["asset_ids"]) == 2
        assert done[0]["reused_asset_ids"] == [previous_asset]
        assert done[0]["cost_usd"] == 0.1
        assert reopened.repos.jobs.get(new_id).payload_json["retry_of"] == old_id
        with pytest.raises(ValueError, match="νεότερη προσπάθεια"):
            reopened.production.retry(old_id)
        with pytest.raises(ValueError):
            reopened.production.retry(new_id)
    finally:
        reopened.close()


def test_missing_successful_asset_blocks_recovery_without_new_call(studio, character):
    provider = CountingImages(fail_at=2)
    studio.production.resolve_provider = lambda *_args: provider
    job_id = concepts(studio, character)
    assert wait_for(lambda: studio.repos.jobs.get(job_id).status == "failed")
    checkpoint = next(iter(studio.repos.jobs.get(job_id).result_json["checkpoints"].values()))
    asset = studio.repos.assets.get(checkpoint["asset_ids"][0])
    studio.store.absolute_path(asset.relative_path).unlink()
    provider.fail_at = None
    retry_id = studio.production.retry(job_id)
    assert wait_for(lambda: studio.repos.jobs.get(retry_id).status == "failed")
    assert len(provider.calls) == 2
    assert "δεν θα παραχθεί ξανά" in studio.repos.jobs.get(retry_id).error.lower()


def test_uncertain_billable_step_needs_explicit_confirmation(studio, character):
    provider = CountingImages(fail_at=1)
    provider.name = "openai"
    provider.image_model = "gpt-image-1"
    studio.production.resolve_provider = lambda *_args: provider
    job_id = concepts(studio, character)
    assert wait_for(lambda: studio.repos.jobs.get(job_id).status == "failed")
    assert len(provider.calls) == 1
    with pytest.raises(ValueError, match="χρεώθηκε"):
        studio.production.retry(job_id)
    assert studio.repos.jobs.find_retry(job_id) is None


def test_cancel_queued_and_shutdown_cleanup(studio):
    studio.job_queue.pause()
    calls, cancelled = [], []
    job_id = studio.job_queue.submit(
        "test.queued", "Ακύρωση πριν ξεκινήσει", lambda _ctx: calls.append(True),
        callbacks=JobCallbacks(on_cancelled=lambda: cancelled.append(True)),
    )
    studio.job_queue.cancel(job_id)
    assert wait_for(lambda: bool(cancelled))
    assert calls == [] and job_id not in studio.job_queue.active_job_ids()
    assert studio.job_queue.shutdown()
    with pytest.raises(RuntimeError, match="κλείσει"):
        studio.job_queue.submit("test.after", "After close", lambda _ctx: {})


def test_cancellation_preserves_returned_paid_response(studio, character):
    started, release = threading.Event(), threading.Event()

    class InFlightImages(CountingImages):
        def generate(self, request):
            started.set()
            assert release.wait(3)
            return super().generate(request)

    provider = InFlightImages()
    studio.production.resolve_provider = lambda *_args: provider
    job_id = studio.production.submit_concepts(
        provider_name="mock", entity_type="character", entity_id=character.id,
        idea="", count=1, size="512x512", quality="low",
    )
    assert started.wait(3)
    studio.job_queue.cancel(job_id)
    release.set()
    assert wait_for(lambda: studio.repos.jobs.get(job_id).status == "cancelled")
    result = studio.repos.jobs.get(job_id).result_json
    assert len(result["checkpoints"]) == 1
    assert result["in_flight_step"] is None
    retry_id = studio.production.retry(job_id)
    assert wait_for(lambda: studio.repos.jobs.get(retry_id).status == "succeeded")
    assert len(provider.calls) == 1


def test_progress_widgets_are_updated_on_main_thread(studio, qapp):
    from PySide6.QtCore import QThread
    from app.ui.job_progress import JobProgressPanel

    studio.job_queue.pause()
    panel = JobProgressPanel(studio.job_queue)
    observed = []
    panel.progress.valueChanged.connect(lambda _value: observed.append(QThread.currentThread()))
    job_id = studio.job_queue.submit("test.progress", "Progress", lambda ctx: ctx.progress(50, "Μέση"))
    panel.bind(job_id, "Queued")
    studio.job_queue.resume()
    assert wait_for(lambda: studio.repos.jobs.get(job_id).status == "succeeded" and panel.job_id is None)
    assert observed and all(thread == qapp.thread() for thread in observed)
    panel.deleteLater()
