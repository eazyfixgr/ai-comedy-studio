"""Provider image calls and immutable output/history storage, independent of Qt."""

import hashlib
import json
import time

from app.ai.providers.base import ProviderError
from app.media.image_engine import image_dimensions
from app.schemas.constants import role_label
from app.schemas.providers import ImageRequest


class ImageGenerationService:
    def __init__(self, deps):
        self.deps = deps

    @staticmethod
    def _call(provider, request, context, operation):
        method = provider.edit if operation == "edit" else provider.generate
        for attempt in range(2):
            try:
                return method(request)
            except ProviderError as exc:
                if exc.status_code != 429 or attempt == 1:
                    raise
                context.progress(12, "Rate limit — νέα προσπάθεια…")
                time.sleep(2)
                context.check_cancelled()

    def run(
        self, job_ctx, provider, *, prompt, references, reference_ids, count,
        size, quality, entity_type, entity_id, kind, title, create_references,
        reference_role, reference_notes="", model=None, operation="generate",
        source_path=None, mask_path=None, input_meta=None,
    ):
        inputs = dict(input_meta or {})
        capabilities = provider.image_capabilities(model)
        unique_inputs = list(dict.fromkeys(
            ([source_path] if source_path else []) + [item.path for item in references]
        ))
        if unique_inputs and not capabilities.supports_references:
            raise ProviderError("Το μοντέλο δεν υποστηρίζει references.", provider=provider.name)
        if len(unique_inputs) > capabilities.max_references:
            raise ProviderError("Ξεπεράστηκε το όριο εικόνων αναφοράς.", provider=provider.name)
        request = ImageRequest(
            prompt=prompt, references=[item.path for item in references],
            source_image=source_path, mask=mask_path, count=max(1, min(int(count), 4)),
            size=size, quality=quality, model=model,
        )
        job_ctx.check_cancelled()
        job_ctx.progress(15, f"{'Edit' if operation == 'edit' else 'Generate'} με {provider.label}…")
        result = self._call(provider, request, job_ctx, operation)
        cost = float(result.estimated_cost_usd or 0)
        # Preserve charge information and returned bytes even when cancel was requested.
        self.deps.usage.record(
            provider=result.provider or provider.name, model=result.model, kind=kind,
            cost_usd=cost, quantity=len(result.images), job_id=job_ctx.job_id,
        )
        images = [image for image in result.images if image.data]
        if not images or any(min(image_dimensions(image.data)) <= 0 for image in images):
            raise ProviderError("Ο provider επέστρεψε μη έγκυρο αρχείο εικόνας.", provider=provider.name)
        parameters = {
            "size": size, "quality": quality, "count": count, "operation": operation,
            "reference_ids": reference_ids, **inputs,
        }
        digest = hashlib.sha256(json.dumps(
            {"prompt": prompt, "provider": provider.name, "model": result.model, **parameters},
            sort_keys=True, ensure_ascii=False,
        ).encode()).hexdigest()
        asset_ids, created_refs = [], []
        for index, image in enumerate(images):
            asset = self.deps.store.save_image_bytes(
                image.data, entity_type, entity_id, title=f"{title} #{index + 1}",
                prompt=prompt, provider=result.provider or provider.name, model=result.model,
                mime_type=image.mime_type,
                meta={"kind": kind, "references": reference_ids, **parameters,
                      "revised_prompt": image.revised_prompt, "estimated_cost_usd": result.estimated_cost_usd},
            )
            asset_ids.append(asset.id)
            self.deps.history.record(
                provider=result.provider or provider.name, model=result.model, kind=kind,
                prompt=prompt, asset_id=asset.id, job_id=job_ctx.job_id,
                entity_type=entity_type, entity_id=entity_id,
                options={**parameters, "revised_prompt": image.revised_prompt},
                reference_asset_ids=reference_ids, content_hash=digest,
                cost_usd=cost / len(images),
            )
            if create_references and reference_role:
                ref = self.deps.references.add(
                    entity_type, entity_id, asset.id, role=reference_role, approved=False,
                    notes=reference_notes or f"Νέα πρόταση: {role_label(reference_role)}",
                    review_status="needs_review",
                )
                created_refs.append(ref.id)
            job_ctx.progress(60 + int(35 * (index + 1) / len(images)), "Αποθήκευση νέου αποτελέσματος…")
        return {
            "asset_ids": asset_ids, "reference_ids": created_refs,
            "prompt": prompt, "provider": result.provider or provider.name,
            "provider_label": provider.label, "model": result.model,
            "cost_usd": cost, "warnings": list(result.warnings),
            "reference_asset_ids": reference_ids,
        }
