"""Generation orchestration.

Runs inside Job Queue worker threads. Combines prompt compilation, reference
selection, provider calls, asset storage, history and usage tracking. The Qt UI
only submits jobs and reacts to their signals.
"""

from __future__ import annotations

import mimetypes
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.ai.prompt_compiler import CONSISTENCY_SCHEMA, PromptCompiler
from app.ai.providers.base import ImageProvider, ProviderError, VisionProvider
from app.ai.reference_resolver import ReferenceResolver
from app.database.models import Character, Location, Prop, Series
from app.database.repositories.assets import AssetRepository
from app.database.repositories.characters import CharacterRepository
from app.database.repositories.history import HistoryRepository
from app.database.repositories.jobs import UsageRepository
from app.database.repositories.locations import LocationRepository
from app.database.repositories.props import PropRepository
from app.database.repositories.references import ReferenceRepository, ReferenceView
from app.database.repositories.series import SeriesRepository
from app.logging_setup import get_logger
from app.media.asset_store import AssetStore
from app.media.image_engine import image_dimensions
from app.schemas.constants import CHARACTER_ROLES, LOCATION_ROLES, PROP_ROLES, role_label
from app.schemas.providers import VisionRequest
from app.ai.services.image_generation import ImageGenerationService

log = get_logger("generation")

ROLE_MAPS = {
    "character": CHARACTER_ROLES,
    "location": LOCATION_ROLES,
    "prop": PROP_ROLES,
}


@dataclass
class GenerationDeps:
    characters: CharacterRepository
    locations: LocationRepository
    props: PropRepository
    series: SeriesRepository
    references: ReferenceRepository
    assets: AssetRepository
    history: HistoryRepository
    usage: UsageRepository
    store: AssetStore
    compiler: PromptCompiler
    resolver: ReferenceResolver


class GenerationService:
    def __init__(self, deps: GenerationDeps):
        self.deps = deps

    # ------------------------------------------------------------------ entities
    def _load_entity(self, entity_type: str, entity_id: str) -> tuple[Any, Series | None]:
        if entity_type == "character":
            entity = self.deps.characters.get(entity_id)
        elif entity_type == "location":
            entity = self.deps.locations.get(entity_id)
        elif entity_type == "prop":
            entity = self.deps.props.get(entity_id)
        else:
            raise ProviderError(f"Μη υποστηριζόμενος τύπος οντότητας: {entity_type}")
        if entity is None:
            raise ProviderError("Η οντότητα δεν βρέθηκε. Ίσως διαγράφηκε.")
        series = self.deps.series.get(entity.series_id) if entity.series_id else None
        return entity, series

    def _set_status(self, entity_type: str, entity_id: str, status: str, note: str) -> None:
        if entity_type == "character":
            self.deps.characters.set_status(entity_id, status, note=note)
        elif entity_type == "location":
            self.deps.locations.set_status(entity_id, status, note=note)
        elif entity_type == "prop":
            self.deps.props.set_status(entity_id, status, note=note)

    # ------------------------------------------------------------------ prompts
    def _master_prompt(
        self,
        entity_type: str,
        entity: Character | Location | Prop,
        series: Series | None,
        idea: str,
        has_references: bool,
    ) -> str:
        if entity_type == "character" and isinstance(entity, Character):
            return self.deps.compiler.character_master_prompt(
                entity, series, idea, has_references
            )
        if entity_type == "location" and isinstance(entity, Location):
            return self.deps.compiler.location_master_prompt(
                entity, series, idea, has_references
            )
        if entity_type == "prop" and isinstance(entity, Prop):
            return self.deps.compiler.prop_master_prompt(
                entity, series, idea, has_references
            )
        raise ProviderError("Μη έγκυρη οντότητα για prompt.")

    def _variant_prompt(
        self,
        entity_type: str,
        entity: Character | Location | Prop,
        series: Series | None,
        role: str,
        has_master: bool,
    ) -> str:
        if entity_type == "character" and isinstance(entity, Character):
            return self.deps.compiler.character_variant_prompt(
                entity, series, role, has_master
            )
        if entity_type == "location" and isinstance(entity, Location):
            return self.deps.compiler.location_variant_prompt(
                entity, series, role, has_master
            )
        if entity_type == "prop" and isinstance(entity, Prop):
            return self.deps.compiler.prop_variant_prompt(
                entity, series, role, has_master
            )
        raise ProviderError("Μη έγκυρη οντότητα για prompt.")

    def generate_image_batch(self, *args, **kwargs) -> dict:
        return ImageGenerationService(self.deps).run(*args, **kwargs)

    # ------------------------------------------------------------------ public
    def generate_concept_candidates(
        self,
        job_ctx,
        provider: ImageProvider,
        *,
        entity_type: str,
        entity_id: str,
        idea: str,
        count: int,
        size: str,
        quality: str | None,
    ) -> dict:
        entity, series = self._load_entity(entity_type, entity_id)
        max_refs = provider.capabilities().max_references or 0
        refs, warnings = self.deps.resolver.for_entity(
            entity_type, entity_id, max_references=max_refs or 4
        )
        if not refs:
            warnings = []
        prompt = self._master_prompt(
            entity_type, entity, series, idea, has_references=bool(refs)
        )
        result = self.generate_image_batch(
            job_ctx,
            provider,
            prompt=prompt,
            references=refs,
            reference_ids=[item.asset_id for item in refs],
            count=count,
            size=size,
            quality=quality,
            entity_type=entity_type,
            entity_id=entity_id,
            kind=f"{entity_type}.master_candidates",
            title=f"{entity.name} · concept",
            create_references=False,
            reference_role=None,
        )
        result["warnings"] = list(result.get("warnings", [])) + warnings
        return result

    def generate_variants(
        self,
        job_ctx,
        provider: ImageProvider,
        *,
        entity_type: str,
        entity_id: str,
        roles: list[str],
        count_per_role: int,
        size: str,
        quality: str | None,
    ) -> dict:
        entity, series = self._load_entity(entity_type, entity_id)
        if not self.deps.resolver.master_available(entity_type, entity_id):
            raise ProviderError(
                "Πρέπει πρώτα να εγκρίνεις μία εικόνα ως Master. Οι παραλλαγές "
                "χρησιμοποιούν πάντα το master ως σημείο αναφοράς."
            )
        role_map = ROLE_MAPS.get(entity_type, {})
        valid_roles = [role for role in roles if role in role_map and role != "master"]
        if not valid_roles:
            raise ProviderError("Δεν επιλέχθηκαν έγκυρα είδη παραλλαγών.")

        max_refs = provider.capabilities().max_references or 4
        asset_ids: list[str] = []
        errors: list[str] = []
        all_warnings: list[str] = []
        roles_result: dict[str, list[str]] = {}
        total_cost = 0.0
        total = len(valid_roles)
        for index, role in enumerate(valid_roles):
            job_ctx.check_cancelled()
            job_ctx.progress(
                int(index / total * 100),
                f"Παραλλαγή {index + 1}/{total}: {role_label(role)}…",
            )
            refs, warnings = self.deps.resolver.for_entity(
                entity_type, entity_id, role=role, max_references=max_refs
            )
            all_warnings.extend(warnings)
            prompt = self._variant_prompt(
                entity_type, entity, series, role, has_master=True
            )
            try:
                result = self.generate_image_batch(
                    job_ctx,
                    provider,
                    prompt=prompt,
                    references=refs,
                    reference_ids=[item.asset_id for item in refs],
                    count=count_per_role,
                    size=size,
                    quality=quality,
                    entity_type=entity_type,
                    entity_id=entity_id,
                    kind=f"{entity_type}.variant",
                    title=f"{entity.name} · {role_label(role)}",
                    create_references=True,
                    reference_role=role,
                    reference_notes=f"Αυτόματη παραγωγή: {role_label(role)}",
                )
            except ProviderError as exc:
                errors.append(f"{role_label(role)}: {exc.user_message()}")
                log.warning("Variant %s failed: %s", role, exc)
                continue
            asset_ids.extend(result["asset_ids"])
            roles_result.setdefault(role, []).extend(result["asset_ids"])
            all_warnings.extend(result.get("warnings", []))
            total_cost += float(result.get("cost_usd") or 0.0)

        job_ctx.progress(100, "Οι παραλλαγές ολοκληρώθηκαν.")
        if not asset_ids and errors:
            raise ProviderError("Αποτυχία παραγωγής παραλλαγών: " + " | ".join(errors))
        return {
            "asset_ids": asset_ids,
            "roles": roles_result,
            "errors": errors,
            "warnings": sorted(set(all_warnings)),
            "cost_usd": total_cost,
            "provider_label": provider.label,
        }

    # ------------------------------------------------------------------ imports
    def import_reference(
        self,
        *,
        entity_type: str,
        entity_id: str,
        source_path: Path | str,
        role: str,
        approve: bool = False,
        notes: str = "Εισαγωγή από αρχείο",
    ) -> dict:
        """Import a local image as a reference without calling any AI provider."""
        entity, _series = self._load_entity(entity_type, entity_id)
        path = Path(source_path)
        if not path.is_file():
            raise ProviderError("Το αρχείο εικόνας δεν βρέθηκε.")
        data = path.read_bytes()
        width, height = image_dimensions(data)
        if width <= 0 or height <= 0:
            raise ProviderError("Το αρχείο δεν είναι έγκυρη εικόνα PNG/JPG/WebP.")
        mime = mimetypes.guess_type(path.name)[0] or "image/png"
        asset = self.deps.store.save_image_bytes(
            data,
            entity_type,
            entity_id,
            title=f"Import · {entity.name}",
            prompt=f"Imported local file: {path.name}",
            provider="import",
            model="local-file",
            mime_type=mime,
            meta={"source_path": str(path), "imported": True},
        )
        reference = self.deps.references.add(
            entity_type,
            entity_id,
            asset.id,
            role=role,
            approved=False,
            notes=notes,
            review_status="needs_review",
        )
        if approve:
            if role == "master":
                self.deps.references.approve_as_master(reference.id)
            else:
                self.deps.references.update(reference.id, approved=True)
            self._set_status(
                entity_type,
                entity_id,
                "approved",
                f"Εισαγωγή εγκεκριμένης εικόνας ({role_label(role)}).",
            )
        self.deps.history.record(
            provider="import",
            model="local-file",
            kind="image.import",
            prompt=f"Imported {path.name}",
            asset_id=asset.id,
            entity_type=entity_type,
            entity_id=entity_id,
            options={"role": role, "approved": approve},
            cost_usd=0.0,
        )
        return {
            "asset_id": asset.id,
            "reference_id": reference.id,
            "approved": approve,
            "role": role,
            "width": width,
            "height": height,
        }

    # ------------------------------------------------------------------ approvals
    def approve_asset_as_master(
        self, entity_type: str, entity_id: str, asset_id: str
    ) -> ReferenceView | None:
        reference = self.deps.references.find_by_asset(entity_type, entity_id, asset_id)
        if reference is None:
            reference = self.deps.references.add(
                entity_type,
                entity_id,
                asset_id,
                role="master",
                approved=False,
                notes="Master εικόνα",
            )
        updated = self.deps.references.approve_as_master(reference.id)
        self._set_status(
            entity_type,
            entity_id,
            "approved",
            "Έγκριση master εικόνας — η ταυτότητα κλειδώθηκε.",
        )
        if updated is None:
            return None
        for view in self.deps.references.list(
            entity_type, entity_id, approved=True, role="master"
        ):
            return view
        return None

    def approve_reference(self, reference_id: str) -> None:
        reference = self.deps.references.get(reference_id)
        if reference is None:
            raise ProviderError("Η αναφορά δεν βρέθηκε.")
        if reference.role in ("master", "master_archived"):
            self.deps.references.approve_as_master(reference_id)
        else:
            self.deps.references.update(reference_id, approved=True)
        self._set_status(
            reference.entity_type,
            reference.entity_id,
            "approved",
            "Έγκριση εικόνας αναφοράς.",
        )

    def reject_reference(self, reference_id: str) -> None:
        reference = self.deps.references.get(reference_id)
        if reference is None:
            return
        self.deps.references.reject(reference_id)

    def restore_reference_pending(self, reference_id: str) -> None:
        self.deps.references.restore_as_pending(reference_id)

    def delete_reference(self, reference_id: str) -> None:
        self.deps.references.delete(reference_id)

    # ------------------------------------------------------------------ checks
    def run_consistency_check(
        self,
        job_ctx,
        provider: VisionProvider,
        *,
        entity_type: str,
        entity_id: str,
        asset_id: str,
    ) -> dict:
        entity, _series = self._load_entity(entity_type, entity_id)
        candidate = self.deps.assets.get(asset_id)
        if candidate is None:
            raise ProviderError("Η εικόνα δεν βρέθηκε.")
        candidate_bytes = self.deps.store.read_image(candidate)
        if not candidate_bytes:
            raise ProviderError("Δεν ήταν δυνατή η ανάγνωση του αρχείου εικόνας.")
        refs, warnings = self.deps.resolver.for_entity(
            entity_type, entity_id, max_references=5
        )
        images = [candidate_bytes]
        for item in refs:
            if item.asset_id == asset_id:
                continue
            asset = self.deps.assets.get(item.asset_id)
            if asset is None:
                continue
            data = self.deps.store.read_image(asset)
            if data:
                images.append(data)
        job_ctx.progress(20, f"Οπτικός έλεγχος με {provider.label}…")
        result = provider.analyze(
            VisionRequest(
                prompt=self.deps.compiler.consistency_prompt(
                    entity_type, getattr(entity, "name", entity_id)
                ),
                images=images[:6],
                output_schema=CONSISTENCY_SCHEMA,
            )
        )
        job_ctx.check_cancelled()
        report = result.data or {}
        self.deps.assets.update_meta(asset_id, {"consistency": report})
        cost = float(result.estimated_cost_usd or 0.0)
        self.deps.usage.record(
            provider=result.provider or provider.name,
            model=result.model,
            kind="vision.consistency",
            cost_usd=cost,
            quantity=1,
            job_id=job_ctx.job_id,
        )
        job_ctx.progress(100, "Το consistency report είναι έτοιμο.")
        return {
            "report": report,
            "warnings": warnings,
            "asset_id": asset_id,
            "cost_usd": cost,
            "provider_label": provider.label,
        }
