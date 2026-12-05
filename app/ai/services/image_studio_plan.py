"""Image Studio plans: manual references, explicit source/mask and local crops."""

import uuid

from app.ai.services.production_plan import ProductionPlanner
from app.media.image_edits import load_rgba, validate_mask
from app.schemas.constants import roles_for_entity
from app.schemas.jobs import ImageStep, ProductionRequest


class ImageStudioPlanner(ProductionPlanner):
    def prepare(
        self, *, action, provider, entity_type, entity_id, instruction="",
        reference_ids=(), source_asset_id=None, mask_png=None,
        allow_unmasked_fallback=False, crop_box=None, count=1,
        model=None, size="1024x1024", quality=None, reference_role="variation",
    ):
        if action not in ("generate", "edit", "crop"):
            raise ValueError("Άγνωστη λειτουργία Image Studio.")
        entity, series = self.service._load_entity(entity_type, entity_id)
        if reference_role not in {"variation", *roles_for_entity(entity_type)} or reference_role == "master":
            raise ValueError("Τα νέα αποτελέσματα χρειάζονται ρόλο προς έλεγχο, όχι αυτόματη έγκριση master.")
        source, source_size = None, None
        if source_asset_id:
            if not self.deps.assets.belongs_to(source_asset_id, entity_type, entity_id):
                raise ValueError("Η εικόνα-πηγή δεν ανήκει στην επιλεγμένη οντότητα.")
            source = self._asset(source_asset_id).model_copy(update={
                "entity_type": entity_type, "entity_id": entity_id,
                "entity_version": entity.version, "entity_name": entity.name,
            })
            asset = self.deps.assets.get(source_asset_id)
            source_size = load_rgba(self.deps.store.absolute_path(asset.relative_path)).size
        if action in ("edit", "crop") and source is None:
            raise ValueError("Επίλεξε εικόνα-πηγή πριν από επεξεργασία.")
        if action == "generate" and (source or mask_png or crop_box):
            raise ValueError("Στη νέα παραγωγή επιλέγονται μόνο references.")
        if action == "crop":
            if count != 1 or mask_png or reference_ids or not crop_box:
                raise ValueError("Το crop αποθηκεύει μία νέα εικόνα από πηγή και περιοχή.")
            left, top, right, bottom = crop_box
            if not (0 <= left < right <= source_size[0] and 0 <= top < bottom <= source_size[1]):
                raise ValueError("Η περιοχή crop είναι εκτός εικόνας ή κενή.")
            return ProductionRequest(
                operation="image.crop", provider="local", model="pillow-crop-v1",
                entity_type=entity_type, entity_id=entity_id, entity_version=entity.version,
                title=f"Crop · {entity.name}", steps=(ImageStep(
                    step_id=uuid.uuid4().hex, prompt=f"Local crop {tuple(crop_box)}", action="crop",
                    title=f"{entity.name} · crop", source=source, crop_box=tuple(crop_box), role=reference_role,
                ),),
            )
        if not instruction.strip() or not 1 <= count <= 4:
            raise ValueError("Γράψε οδηγία και διάλεξε 1–4 αποτελέσματα.")
        model = model or getattr(provider, "image_model", "mock-image-v1")
        caps = provider.image_capabilities(model)
        if not caps.supports_image_generation:
            raise ValueError(caps.notes)
        if action == "edit" and not caps.supports_edits:
            raise ValueError("Το μοντέλο δεν υποστηρίζει edit.")
        if size not in caps.image_sizes:
            raise ValueError("Μη υποστηριζόμενο μέγεθος για το επιλεγμένο μοντέλο.")
        if quality is not None and quality not in caps.image_qualities:
            raise ValueError("Μη υποστηριζόμενη ποιότητα για το επιλεγμένο μοντέλο.")
        refs, legend = [], []
        for ref_id in dict.fromkeys(reference_ids):
            reference = self.deps.references.get(ref_id)
            if reference is None or not reference.approved or reference.role == "master_archived":
                raise ValueError("Επίλεξε ενεργές εγκεκριμένες εικόνες αναφοράς.")
            owner, _ = self.service._load_entity(reference.entity_type, reference.entity_id)
            if owner.series_id not in (None, entity.series_id):
                raise ValueError("Το reference ανήκει σε διαφορετική σειρά.")
            frozen = self._asset(reference.asset_id, ref_id)
            if source and frozen.asset_id == source.asset_id:
                continue
            if any(item.asset_id == frozen.asset_id for item in refs):
                continue
            refs.append(frozen)
            legend.append(f"{owner.name} ({reference.entity_type}, {reference.role}, v{owner.version})")
        total = len(refs) + (1 if source else 0)
        if total and (not caps.supports_references or total > caps.max_references):
            raise ValueError(f"Όριο {caps.max_references} εικόνων μαζί με την πηγή· επιλέχθηκαν {total}.")
        mask, mask_policy = None, "none"
        if mask_png:
            if action != "edit":
                raise ValueError("Η μάσκα χρησιμοποιείται μόνο σε edit.")
            validate_mask(mask_png, source_size)
            if not caps.supports_masks and not allow_unmasked_fallback:
                raise ValueError("Το μοντέλο δεν υποστηρίζει mask. Επίλεξε ρητά edit χωρίς μάσκα ή άλλαξε μοντέλο.")
            mask_policy = "apply" if caps.supports_masks else "ignore_confirmed"
            asset = self.deps.store.save_image_bytes(
                mask_png, entity_type, entity_id, asset_type="mask", title=f"Μάσκα · {entity.name}",
                provider="local", model="rgba-mask-v1", meta={"source_asset_id": source_asset_id},
            )
            mask = self._asset(asset.id)
        reference_legend = ("Image 1 is the source to edit. " if source else "") + "\n".join(
            f"Image {index + (2 if source else 1)}: {text}" for index, text in enumerate(legend)
        )
        prompt = self.deps.compiler.studio_prompt(
            entity, series, instruction, editing=action == "edit", reference_legend=reference_legend,
        )
        return ProductionRequest(
            operation=f"image.{action}", provider=provider.name, model=model,
            entity_type=entity_type, entity_id=entity_id, entity_version=entity.version,
            title=f"{'Edit' if action == 'edit' else 'Generate'} · {entity.name}",
            steps=tuple(ImageStep(
                step_id=uuid.uuid4().hex, prompt=prompt, action=action, source=source,
                mask=mask, mask_policy=mask_policy, references=tuple(refs),
                title=f"{entity.name} · {action} {index + 1}", role=reference_role,
                size=size, quality=quality,
            ) for index in range(count)),
        )
