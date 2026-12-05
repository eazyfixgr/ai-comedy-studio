import io
import hashlib

import pytest
from PIL import Image
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from app.ai.providers.base import ProviderError
from app.ai.providers.image_capabilities import image_capabilities
from app.ai.providers.mock import MockImageProvider
from app.core.job_queue import JobCallbacks
from app.media.image_edits import load_rgba


def wait_for(predicate):
    for _ in range(500):
        QApplication.processEvents()
        if predicate():
            return True
        QTest.qWait(10)
    return predicate()


def png(image):
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


def mask_bytes(size=(80, 60)):
    mask = Image.new("RGBA", size, (0, 0, 0, 255))
    for y in range(20, 35):
        for x in range(20, 35):
            mask.putpixel((x, y), (0, 0, 0, 0))
    return png(mask)


def source_asset(studio, character):
    asset = studio.store.save_image_bytes(
        png(Image.new("RGBA", (80, 60), (30, 90, 180, 255))), "character", character.id,
        title="Master Bob",
    )
    studio.generation_service().approve_asset_as_master("character", character.id, asset.id)
    return asset


class EditSpy(MockImageProvider):
    def __init__(self, fail_at=None):
        self.calls = []
        self.fail_at = fail_at

    def edit(self, request):
        self.calls.append(request)
        if len(self.calls) == self.fail_at:
            raise ProviderError("Δοκιμή διακοπής edit", retryable=True)
        return super().edit(request)


def submit_edit(studio, character, source, **overrides):
    options = dict(
        action="edit", provider_name="mock", entity_type="character", entity_id=character.id,
        source_asset_id=source.id, instruction="Άλλαξε μόνο την έκφραση", count=1,
        model="mock-image-v1", size="512x512", quality="auto", reference_role="front",
        mask_png=mask_bytes(),
    )
    options.update(overrides)
    return studio.production.submit_image_studio(**options)


def test_masked_edit_is_a_new_pending_asset_with_complete_history(studio, character):
    source = source_asset(studio, character)
    original = studio.store.absolute_path(source.relative_path).read_bytes()
    master_id = studio.repos.references.find_master("character", character.id).id
    spy = EditSpy()
    studio.production.resolve_provider = lambda *_args: spy
    completed = []
    job_id = submit_edit(studio, character, source, callbacks=JobCallbacks(on_finished=completed.append))
    assert wait_for(lambda: bool(completed))
    output = studio.repos.assets.get(completed[0]["asset_ids"][0])
    assert output.id != source.id and output.relative_path != source.relative_path
    assert studio.store.absolute_path(source.relative_path).read_bytes() == original
    assert studio.repos.references.find_master("character", character.id).id == master_id
    image = load_rgba(studio.store.absolute_path(output.relative_path))
    assert image.getpixel((5, 5)) == (30, 90, 180, 255)
    assert image.getpixel((25, 25)) != (30, 90, 180, 255)
    ref = studio.repos.references.find_by_asset("character", character.id, output.id)
    assert not ref.approved and ref.review_status == "needs_review"
    details = studio.image_library.details(output.id)
    params = details["history"]["parameters"]
    assert params["operation"] == "edit" and params["source_asset_id"] == source.id
    assert params["mask_policy"] == "apply" and params["mask_fingerprint"]["sha256"]
    assert details["history"]["job_id"] == job_id
    assert spy.calls[0].mask is not None and spy.calls[0].source_image is not None


def test_unsupported_mask_requires_explicit_fallback_and_records_it(studio, character):
    source = source_asset(studio, character)

    class NoMaskImages(EditSpy):
        name = "gemini"
        image_model = "gemini-2.5-flash-image"

        def image_capabilities(self, model=None):
            return image_capabilities("gemini", model or self.image_model)

    provider = NoMaskImages()
    studio.production.resolve_provider = lambda *_args: provider
    with pytest.raises(ValueError, match="ρητά"):
        submit_edit(studio, character, source, model=provider.image_model, size="1024x1024", quality=None)
    assert not provider.calls
    results = []
    submit_edit(studio, character, source, model=provider.image_model, size="1024x1024", quality=None,
                allow_unmasked_fallback=True, callbacks=JobCallbacks(on_finished=results.append))
    assert wait_for(lambda: bool(results))
    assert provider.calls[0].mask is None
    asset = studio.repos.assets.get(results[0]["asset_ids"][0])
    assert asset.meta_json["mask_policy"] == "ignore_confirmed"
    assert asset.meta_json["mask_asset_id"]
    assert any("δεν στάλθηκε" in warning for warning in results[0]["warnings"])


def test_crop_is_local_and_original_is_preserved(studio, character):
    source = source_asset(studio, character)
    before = studio.store.absolute_path(source.relative_path).read_bytes()
    studio.production.resolve_provider = lambda *_args: pytest.fail("Local crop called a cloud resolver")
    results = []
    studio.production.submit_image_studio(
        action="crop", entity_type="character", entity_id=character.id,
        source_asset_id=source.id, crop_box=(10, 5, 40, 25),
        callbacks=JobCallbacks(on_finished=results.append),
    )
    assert wait_for(lambda: bool(results))
    output = studio.repos.assets.get(results[0]["asset_ids"][0])
    assert (output.width, output.height) == (30, 20)
    assert output.provider == "local" and results[0]["cost_usd"] == 0
    assert studio.store.absolute_path(source.relative_path).read_bytes() == before
    assert studio.repos.history.for_asset(output.id).options_json["crop_box"] == [10, 5, 40, 25]


def test_manual_references_keep_owner_versions_and_reject_other_series(studio, series, character):
    source = source_asset(studio, character)
    anna = studio.repos.characters.create("Anna", series.id)
    anna_image = studio.store.save_image_bytes(png(Image.new("RGB", (32, 32), "red")), "character", anna.id)
    studio.generation_service().approve_asset_as_master("character", anna.id, anna_image.id)
    ref = studio.repos.references.find_master("character", anna.id)
    provider = EditSpy()
    studio.production.resolve_provider = lambda *_args: provider
    studio.job_queue.pause()
    job_id = submit_edit(studio, character, source, reference_ids=(ref.id,))
    work = studio.repos.jobs.get(job_id).payload_json["work"]
    snapshot = work["steps"][0]["references"][0]
    assert snapshot["entity_id"] == anna.id and snapshot["entity_version"] == 2
    studio.repos.references.update(ref.id, approved=False)
    studio.job_queue.resume()
    assert wait_for(lambda: studio.repos.jobs.get(job_id).status == "failed")
    assert provider.calls == []
    other_series = studio.repos.series.create("Other")
    studio.repos.characters.update(anna.id, series_id=other_series.id)
    studio.repos.references.update(ref.id, approved=True)
    with pytest.raises(ValueError, match="διαφορετική σειρά"):
        submit_edit(studio, character, source, reference_ids=(ref.id,))


def test_edit_recovery_preserves_mask_and_skips_success(studio, character):
    source = source_asset(studio, character)
    spy = EditSpy(fail_at=2)
    studio.production.resolve_provider = lambda *_args: spy
    job_id = submit_edit(studio, character, source, count=2)
    assert wait_for(lambda: studio.repos.jobs.get(job_id).status == "failed")
    assert len(spy.calls) == 2
    results = []
    retry_id = studio.production.retry(job_id, callbacks=JobCallbacks(on_finished=results.append))
    assert wait_for(lambda: bool(results))
    assert len(spy.calls) == 3 and spy.calls[-1].mask is not None
    assert len(results[0]["reused_asset_ids"]) == 1
    assert studio.repos.jobs.get(retry_id).status == "succeeded"


def test_exif_source_mask_and_crop_share_oriented_coordinates(studio, character):
    data = io.BytesIO()
    image = Image.new("RGB", (40, 60), "green")
    exif = Image.Exif()
    exif[274] = 6
    image.save(data, "JPEG", exif=exif)
    source = studio.store.save_image_bytes(data.getvalue(), "character", character.id, mime_type="image/jpeg")
    with Image.open(studio.store.ensure_thumbnail(source)) as thumb:
        assert thumb.size == (60, 40)
    original_digest = source.sha256
    spy = EditSpy()
    studio.production.resolve_provider = lambda *_args: spy
    results = []
    submit_edit(studio, character, source, mask_png=mask_bytes((60, 40)), callbacks=JobCallbacks(on_finished=results.append))
    assert wait_for(lambda: bool(results))
    assert load_rgba(spy.calls[0].source_image).size == (60, 40)
    assert hashlib.sha256(studio.store.absolute_path(source.relative_path).read_bytes()).hexdigest() == original_digest


def test_invalid_masks_and_excess_reference_count_fail_before_enqueue(studio, character):
    source = source_asset(studio, character)
    spy = EditSpy()
    original_caps = spy.image_capabilities
    spy.image_capabilities = lambda model=None: original_caps(model).model_copy(update={"max_references": 0})
    studio.production.resolve_provider = lambda *_args: spy
    with pytest.raises(ValueError, match="Όριο"):
        submit_edit(studio, character, source)
    spy.image_capabilities = original_caps
    with pytest.raises(ValueError, match="διαστάσεις"):
        submit_edit(studio, character, source, mask_png=mask_bytes((90, 80)))
    with pytest.raises(ValueError, match="επιλεγμένη περιοχή"):
        submit_edit(studio, character, source, mask_png=png(Image.new("RGBA", (80, 60), "black")))
    assert spy.calls == []


def test_generate_sends_only_chosen_references_in_selected_order(studio, character, series):
    bob_image = source_asset(studio, character)
    anna = studio.repos.characters.create("Anna", series.id)
    anna_image = studio.store.save_image_bytes(png(Image.new("RGBA", (32, 32), "red")), "character", anna.id)
    studio.generation_service().approve_asset_as_master("character", anna.id, anna_image.id)
    prop = studio.repos.props.create("Hat", series.id)
    prop_image = studio.store.save_image_bytes(png(Image.new("RGB", (32, 32), "yellow")), "prop", prop.id)
    studio.generation_service().approve_asset_as_master("prop", prop.id, prop_image.id)
    selected = (studio.repos.references.find_master("character", anna.id).id,
                studio.repos.references.find_master("character", character.id).id)

    class GenerateSpy(MockImageProvider):
        def generate(self, request):
            self.request = request
            return super().generate(request)

    provider = GenerateSpy()
    studio.production.resolve_provider = lambda *_args: provider
    completed = []
    studio.production.submit_image_studio(
        action="generate", entity_type="character", entity_id=character.id,
        instruction="Bob και Anna στο ίδιο πλάνο", reference_ids=selected,
        model="mock-image-v1", size="512x512", quality="auto",
        callbacks=JobCallbacks(on_finished=completed.append),
    )
    assert wait_for(lambda: bool(completed))
    assert provider.request.source_image is None and len(provider.request.references) == 2
    assert load_rgba(provider.request.references[0]).getpixel((0, 0)) == (255, 0, 0, 255)
    assert load_rgba(provider.request.references[1]).getpixel((0, 0)) == (30, 90, 180, 255)
    output = studio.repos.assets.get(completed[0]["asset_ids"][0])
    snapshots = output.meta_json["reference_fingerprints"]
    assert [item["asset_id"] for item in snapshots] == [anna_image.id, bob_image.id]
    assert prop_image.id not in output.meta_json["references"]


def test_master_change_rolls_back_both_approval_and_archival_on_failure(studio, character):
    from sqlalchemy import event
    from sqlalchemy.orm import Session
    from app.database.models import Reference

    original = source_asset(studio, character)
    candidate = studio.store.save_image_bytes(png(Image.new("RGB", (80, 60), "red")), "character", character.id)
    pending = studio.repos.references.add("character", character.id, candidate.id, role="variation")

    def fail_target(session, *_args):
        if session.bind is studio.db.engine and any(
            isinstance(row, Reference) and row.id == pending.id and row.role == "master"
            for row in session.dirty
        ):
            raise RuntimeError("Αποτυχία κατά την έγκριση")

    event.listen(Session, "before_flush", fail_target)
    try:
        with pytest.raises(RuntimeError):
            studio.repos.references.approve_as_master(pending.id)
    finally:
        event.remove(Session, "before_flush", fail_target)
    assert studio.repos.references.find_master("character", character.id).asset_id == original.id
    assert not studio.repos.references.get(pending.id).approved


def test_legacy_version_one_work_still_recovers(studio, character):
    legacy = {
        "schema_version": 1, "operation": "image.concept", "entity_type": "character",
        "entity_id": character.id, "entity_version": character.version, "provider": "mock",
        "model": "mock-image-v1", "title": "Legacy concept",
        "steps": [{"step_id": "legacy-step", "prompt": "Old immutable prompt", "title": "Legacy",
                   "role": None, "references": [], "size": "512x512", "quality": "auto"}],
        "candidate": None, "vision_references": [], "vision_prompt": "",
    }
    old = studio.repos.jobs.create("image.concept", "Legacy", "mock", payload={"work": legacy})
    studio.repos.jobs.mark_failed(old.id, "Previous application stopped")
    results = []
    studio.production.retry(old.id, callbacks=JobCallbacks(on_finished=results.append))
    assert wait_for(lambda: bool(results))
    asset = studio.repos.assets.get(results[0]["asset_ids"][0])
    assert asset.prompt == "Old immutable prompt"
