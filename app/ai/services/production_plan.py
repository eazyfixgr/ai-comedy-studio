"""Compile immutable production inputs before handing work to a background thread."""

import uuid

from app.schemas.constants import roles_for_entity, role_label
from app.schemas.jobs import AssetInput, ImageStep, ProductionRequest


class ProductionPlanner:
    def __init__(self, service):
        self.service = service
        self.deps = service.deps

    def _asset(self, asset_id: str, reference_id=None) -> AssetInput:
        asset = self.deps.assets.get(asset_id)
        if asset is None:
            raise ValueError(f"Δεν βρέθηκε η εικόνα {asset_id}.")
        fields = {}
        if reference_id:
            reference = self.deps.references.get(reference_id)
            if reference is None:
                raise ValueError("Η αναφορά δεν υπάρχει πλέον.")
            entity, _series = self.service._load_entity(reference.entity_type, reference.entity_id)
            fields = {"entity_type": reference.entity_type, "entity_id": reference.entity_id,
                      "entity_version": entity.version, "entity_name": entity.name, "role": reference.role}
        return AssetInput(asset_id=asset.id, sha256=asset.sha256, reference_id=reference_id, **fields)

    def _references(self, entity_type, entity_id, provider, role=None):
        capabilities = provider.capabilities()
        if not capabilities.supports_references or capabilities.max_references <= 0:
            return ()
        resolved, _warnings = self.deps.resolver.for_entity(
            entity_type, entity_id, role=role, max_references=capabilities.max_references,
        )
        if self.deps.resolver.master_available(entity_type, entity_id) and not resolved:
            raise ValueError("Το εγκεκριμένο master λείπει από τον δίσκο. Επαναφέρετέ το πριν την παραγωγή.")
        return tuple(self._asset(item.asset_id, item.reference.id) for item in resolved)

    def concepts(self, *, provider, entity_type, entity_id, idea, count, size, quality):
        if not 1 <= count <= 4:
            raise ValueError("Το πλήθος concept πρέπει να είναι από 1 έως 4.")
        entity, series = self.service._load_entity(entity_type, entity_id)
        refs = self._references(entity_type, entity_id, provider)
        prompt = self.service._master_prompt(entity_type, entity, series, idea, bool(refs))
        return ProductionRequest(
            operation="image.concept", provider=provider.name,
            model=getattr(provider, "image_model", "mock-image-v1"),
            entity_type=entity_type, entity_id=entity_id, entity_version=entity.version,
            title=f"Concept · {entity.name}",
            steps=tuple(ImageStep(
                step_id=uuid.uuid4().hex, prompt=prompt, references=refs,
                title=f"{entity.name} · concept {index + 1}", size=size, quality=quality,
            ) for index in range(count)),
        )

    def variants(self, *, provider, entity_type, entity_id, roles, count_per_role, size, quality):
        if not 1 <= count_per_role <= 3:
            raise ValueError("Το πλήθος παραλλαγών ανά είδος πρέπει να είναι από 1 έως 3.")
        entity, series = self.service._load_entity(entity_type, entity_id)
        if not self.deps.resolver.master_available(entity_type, entity_id):
            raise ValueError("Πρέπει πρώτα να εγκρίνεις μία master εικόνα.")
        roles = tuple(dict.fromkeys(roles))
        allowed = roles_for_entity(entity_type)
        if not roles or any(role == "master" or role not in allowed for role in roles):
            raise ValueError("Επίλεξε έγκυρα είδη παραλλαγών.")
        steps = []
        for role in roles:
            refs = self._references(entity_type, entity_id, provider, role)
            if not refs:
                raise ValueError("Ο provider δεν υποστηρίζει references για ασφαλείς παραλλαγές.")
            prompt = self.service._variant_prompt(entity_type, entity, series, role, True)
            for index in range(count_per_role):
                steps.append(ImageStep(
                    step_id=uuid.uuid4().hex, prompt=prompt, role=role, references=refs,
                    title=f"{entity.name} · {role_label(role)} {index + 1}", size=size, quality=quality,
                ))
        return ProductionRequest(
            operation="image.variants", provider=provider.name,
            model=getattr(provider, "image_model", "mock-image-v1"),
            entity_type=entity_type, entity_id=entity_id, entity_version=entity.version,
            title=f"Παραλλαγές · {entity.name}", steps=tuple(steps),
        )

    def consistency(self, *, provider, entity_type, entity_id, asset_id):
        entity, _series = self.service._load_entity(entity_type, entity_id)
        resolved, _warnings = self.deps.resolver.for_entity(entity_type, entity_id, max_references=5)
        refs = tuple(self._asset(item.asset_id, item.reference.id)
                     for item in resolved if item.asset_id != asset_id)
        if not refs:
            raise ValueError("Ο έλεγχος χρειάζεται άλλη εγκεκριμένη εικόνα για σύγκριση.")
        return ProductionRequest(
            operation="vision.consistency", provider=provider.name,
            model=getattr(provider, "vision_model", "mock-vision"),
            entity_type=entity_type, entity_id=entity_id, entity_version=entity.version,
            title=f"Consistency · {entity.name}", candidate=self._asset(asset_id),
            vision_references=refs,
            vision_prompt=self.deps.compiler.consistency_prompt(entity_type, entity.name),
        )
