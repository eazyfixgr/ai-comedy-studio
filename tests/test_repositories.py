from __future__ import annotations

from app.media.image_engine import image_dimensions


def test_series_stats_and_delete_keeps_characters(studio, series):
    studio.repos.episodes.create(series.id, "Pilot")
    character = studio.repos.characters.create(name="Bob", series_id=series.id)
    stats = studio.repos.series.stats(series.id)
    assert stats == {"characters": 1, "locations": 0, "props": 0, "episodes": 1}

    studio.repos.series.delete(series.id)

    refreshed = studio.repos.characters.get(character.id)
    assert refreshed is not None
    assert refreshed.series_id is None
    assert studio.repos.series.get(series.id) is None


def test_character_version_history_and_restore(studio, character):
    assert character.version == 1
    updated = studio.repos.characters.update(
        character.id, description="Bald and annoyed.", name="Bob"
    )
    assert updated is not None
    assert updated.version == 2
    versions = studio.repos.versions.list_for("character", character.id)
    assert len(versions) == 2
    oldest = versions[-1]
    restored = studio.repos.characters.restore(
        character.id, oldest.snapshot_json, note="test restore"
    )
    assert restored is not None
    assert restored.version == 3
    assert studio.repos.versions.list_for("character", character.id)[0].version == 3


def test_master_reference_archives_previous_master(studio, character):
    refs = studio.repos.references
    ref_a = refs.add("character", character.id, _asset(studio, character.id), role="master")
    refs.approve_as_master(ref_a.id)
    ref_b = refs.add("character", character.id, _asset(studio, character.id), role="master")
    refs.approve_as_master(ref_b.id)

    master = refs.find_master("character", character.id)
    assert master is not None
    assert master.id == ref_b.id
    views = refs.list("character", character.id, approved=True)
    archived = [view for view in views if view.role == "master_archived"]
    assert archived
    assert refs.find_master("character", character.id).id == ref_b.id


def test_asset_store_never_overwrites_and_thumbnails(studio, character):
    image_bytes = _png_bytes()
    first = studio.store.save_image_bytes(
        image_bytes, "character", character.id, title="one"
    )
    second = studio.store.save_image_bytes(
        image_bytes, "character", character.id, title="two"
    )
    assert first.id != second.id
    assert first.relative_path != second.relative_path
    assert studio.store.absolute_path(first.relative_path).is_file()
    assert studio.store.absolute_path(second.relative_path).is_file()
    assert studio.store.ensure_thumbnail(first)
    assert studio.repos.assets.find_by_sha256(first.sha256).id in (first.id, second.id)
    assert image_dimensions(image_bytes) == (64, 64)


def test_job_recovery_marks_interrupted(studio):
    job = studio.repos.jobs.create("test", "Interrupted job")
    studio.repos.jobs.mark_running(job.id)
    assert studio.repos.jobs.recover_interrupted() == 1
    refreshed = studio.repos.jobs.get(job.id)
    assert refreshed is not None
    assert refreshed.status == "interrupted"


def test_usage_totals(studio):
    studio.repos.usage.record("openai", "gpt-image-1", "image", 0.42)
    studio.repos.usage.record("gemini", "image", "image", 0.10)
    assert abs(studio.repos.usage.spent_today() - 0.52) < 1e-6


def _asset(studio, character_id: str) -> str:
    asset = studio.store.save_image_bytes(
        _png_bytes(), "character", character_id, title="ref"
    )
    return asset.id


def _png_bytes() -> bytes:
    from io import BytesIO

    from PIL import Image

    buffer = BytesIO()
    Image.new("RGB", (64, 64), (240, 160, 30)).save(buffer, format="PNG")
    return buffer.getvalue()
