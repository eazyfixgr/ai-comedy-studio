from __future__ import annotations

from io import BytesIO

from PIL import Image

from app.ai.providers.mock import MockImageProvider, MockVisionProvider


class FakeJobContext:
    job_id = "test-job"

    def progress(self, percent: int, message: str = "") -> None:
        pass

    def is_cancelled(self) -> bool:
        return False

    def check_cancelled(self) -> None:
        pass


def test_full_character_consistency_flow(studio, series, character):
    service = studio.generation_service()
    context = FakeJobContext()

    concept = service.generate_concept_candidates(
        context,
        MockImageProvider(),
        entity_type="character",
        entity_id=character.id,
        idea="neutral pose",
        count=2,
        size="512x512",
        quality=None,
    )
    assert len(concept["asset_ids"]) == 2
    for asset_id in concept["asset_ids"]:
        asset = studio.repos.assets.get(asset_id)
        assert asset is not None
        assert studio.store.absolute_path(asset.relative_path).is_file()

    service.approve_asset_as_master(
        "character", character.id, concept["asset_ids"][0]
    )
    master = studio.repos.references.find_master("character", character.id)
    assert master is not None
    refreshed = studio.repos.characters.get(character.id)
    assert refreshed is not None
    assert refreshed.status == "approved"

    variants = service.generate_variants(
        context,
        MockImageProvider(),
        entity_type="character",
        entity_id=character.id,
        roles=["front", "expression:joy"],
        count_per_role=1,
        size="512x512",
        quality=None,
    )
    assert len(variants["asset_ids"]) == 2
    pending = [
        view
        for view in studio.repos.references.list("character", character.id)
        if not view.approved and view.review_status != "rejected"
    ]
    assert len(pending) == 2

    service.approve_reference(pending[0].id)
    approved = studio.repos.references.list(
        "character", character.id, approved=True
    )
    assert len(approved) == 2

    report = service.run_consistency_check(
        context,
        MockVisionProvider(),
        entity_type="character",
        entity_id=character.id,
        asset_id=concept["asset_ids"][0],
    )
    assert "checks" in report["report"]
    asset = studio.repos.assets.get(concept["asset_ids"][0])
    assert asset is not None
    assert "consistency" in (asset.meta_json or {})

    history = studio.repos.history.list_recent()
    assert history
    assert studio.repos.usage.spent_today() == 0.0


def test_variants_require_master(studio, character):
    service = studio.generation_service()
    try:
        service.generate_variants(
            FakeJobContext(),
            MockImageProvider(),
            entity_type="character",
            entity_id=character.id,
            roles=["front"],
            count_per_role=1,
            size="512x512",
            quality=None,
        )
    except Exception as exc:
        assert "Master" in str(exc)
    else:
        raise AssertionError("Variants should require an approved master")


def test_import_reference_without_provider(studio, character, tmp_path):
    service = studio.generation_service()
    source = tmp_path / "custom.png"
    buffer = BytesIO()
    Image.new("RGB", (48, 48), "blue").save(buffer, format="PNG")
    source.write_bytes(buffer.getvalue())

    pending = service.import_reference(
        entity_type="character",
        entity_id=character.id,
        source_path=source,
        role="front",
        approve=False,
    )
    assert studio.repos.references.find_master("character", character.id) is None
    assert studio.repos.assets.get(pending["asset_id"]) is not None

    imported_master = service.import_reference(
        entity_type="character",
        entity_id=character.id,
        source_path=source,
        role="master",
        approve=True,
    )
    master = studio.repos.references.find_master("character", character.id)
    assert master is not None
    assert master.asset_id == imported_master["asset_id"]
    refreshed = studio.repos.characters.get(character.id)
    assert refreshed is not None
    assert refreshed.status == "approved"


def test_reject_reference_removes_it_from_resolver(studio, character):
    service = studio.generation_service()
    context = FakeJobContext()
    concept = service.generate_concept_candidates(
        context,
        MockImageProvider(),
        entity_type="character",
        entity_id=character.id,
        idea="",
        count=1,
        size="512x512",
        quality=None,
    )
    service.approve_asset_as_master("character", character.id, concept["asset_ids"][0])
    variants = service.generate_variants(
        context,
        MockImageProvider(),
        entity_type="character",
        entity_id=character.id,
        roles=["front"],
        count_per_role=1,
        size="512x512",
        quality=None,
    )
    pending = [
        view
        for view in studio.repos.references.list("character", character.id)
        if not view.approved
    ]
    assert pending
    service.reject_reference(pending[0].id)
    resolver_refs, _warnings = studio.resolver.for_entity(
        "character", character.id
    )
    assert len(resolver_refs) == 1
    assert resolver_refs[0].reference.role == "master"
    assert variants["asset_ids"]
