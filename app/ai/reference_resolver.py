"""Selects the most relevant approved reference images before a generation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.database.repositories.assets import AssetRepository
from app.database.repositories.references import ReferenceRepository, ReferenceView
from app.media.asset_store import AssetStore


@dataclass
class ResolvedReference:
    reference: ReferenceView
    asset_id: str
    role: str
    path: Path


class ReferenceResolver:
    def __init__(
        self,
        references: ReferenceRepository,
        assets: AssetRepository,
        store: AssetStore,
    ):
        self.references = references
        self.assets = assets
        self.store = store

    def for_entity(
        self,
        entity_type: str,
        entity_id: str,
        role: str | None = None,
        max_references: int = 8,
    ) -> tuple[list[ResolvedReference], list[str]]:
        """Return (references, warnings). Only approved references are used."""
        approved = self.references.list(entity_type, entity_id, approved=True)
        warnings: list[str] = []
        if not approved:
            warnings.append(
                "Δεν υπάρχει εγκεκριμένη εικόνα αναφοράς. Η παραγωγή θα γίνει χωρίς "
                "references και η συνέπεια δεν είναι εγγυημένη."
            )
            return [], warnings

        ordered: list[ReferenceView] = []
        masters = [row for row in approved if row.role == "master"]
        match_role = [row for row in approved if role and row.role == role and row.role != "master"]
        rest = [
            row
            for row in approved
            if row not in masters and row not in match_role and row.role != "master_archived"
        ]
        ordered.extend(masters)
        ordered.extend(match_role)
        ordered.extend(rest)

        seen: set[str] = set()
        resolved: list[ResolvedReference] = []
        for reference in ordered:
            if reference.asset_id in seen:
                continue
            seen.add(reference.asset_id)
            asset = self.assets.get(reference.asset_id)
            if asset is None:
                continue
            path = self.store.absolute_path(asset.relative_path)
            if not path.is_file():
                warnings.append(f"Λείπει το αρχείο αναφοράς {asset.relative_path}.")
                continue
            resolved.append(
                ResolvedReference(
                    reference=reference,
                    asset_id=asset.id,
                    role=reference.role,
                    path=path,
                )
            )
            if len(resolved) >= max_references:
                break
        if not resolved:
            warnings.append("Καμία έγκυρη εγκεκριμένη εικόνα αναφοράς δεν βρέθηκε στο δίσκο.")
        return resolved, warnings

    def master_available(self, entity_type: str, entity_id: str) -> bool:
        return self.references.find_master(entity_type, entity_id) is not None
