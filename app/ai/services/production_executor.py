"""Execute frozen plans and checkpoint each completed request before continuing."""

import hashlib
from types import SimpleNamespace

from app.ai.prompt_compiler import CONSISTENCY_SCHEMA
from app.core.job_types import StepProgress
from app.schemas.providers import VisionRequest
from app.media.image_edits import canonical_input, crop_image


class ProductionExecutor:
    def __init__(self, service):
        self.service = service
        self.deps = service.deps

    def _input_path(self, item):
        asset = self.deps.assets.get(item.asset_id)
        if asset is None:
            raise ValueError(f"Λείπει το asset {item.asset_id}.")
        if item.reference_id:
            reference = self.deps.references.get(item.reference_id)
            if reference is None or not reference.approved or reference.asset_id != item.asset_id:
                raise ValueError("Ανακλήθηκε ένα reference του αιτήματος. Δημιούργησε νέο production plan.")
        path = self.deps.store.absolute_path(asset.relative_path)
        if not path.is_file():
            raise FileNotFoundError(f"Λείπει η εικόνα {asset.relative_path}.")
        if hashlib.sha256(path.read_bytes()).hexdigest() != item.sha256:
            raise ValueError(f"Η εικόνα {asset.relative_path} άλλαξε μετά τον προγραμματισμό.")
        return path

    def _validate_checkpoint(self, result):
        fingerprints = result.get("asset_fingerprints", {})
        for asset_id in result.get("asset_ids", []):
            asset = self.deps.assets.get(asset_id)
            if asset is None:
                raise ValueError("Λείπει ολοκληρωμένο αποτέλεσμα. Επαναφορά από backup πριν από συνέχεια.")
            path = self.deps.store.absolute_path(asset.relative_path)
            expected = fingerprints.get(asset_id, asset.sha256)
            if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise ValueError(
                    "Ολοκληρωμένη εικόνα λείπει ή τροποποιήθηκε. Δεν θα παραχθεί ξανά αυτόματα: "
                    + asset.relative_path
                )

    def execute(self, context, *, request, provider):
        self.service._load_entity(request.entity_type, request.entity_id)
        if request.operation == "vision.consistency":
            return self._vision(context, request, provider)
        checkpoints = {step.step_id: context.checkpoint(step.step_id) for step in request.steps}
        inputs = {}
        # Preflight the whole unfinished plan before making any new paid request.
        for step in request.steps:
            result = checkpoints[step.step_id]
            if result is not None:
                self._validate_checkpoint(result)
            else:
                inputs[step.step_id] = {
                    "references": [self._input_path(ref) for ref in step.references],
                    "source": self._input_path(step.source) if step.source else None,
                    "mask": self._input_path(step.mask) if step.mask else None,
                }
        results, reused, cost = [], [], 0.0
        for index, step in enumerate(request.steps):
            context.check_cancelled()
            result = checkpoints[step.step_id]
            if result is not None:
                reused.extend(result.get("asset_ids", []))
            else:
                item = inputs[step.step_id]
                metadata = {
                    "source_entity_version": request.entity_version,
                    "reference_fingerprints": [ref.model_dump(mode="json") for ref in step.references],
                    "source_asset_id": step.source.asset_id if step.source else None,
                    "source_fingerprint": step.source.model_dump(mode="json") if step.source else None,
                    "mask_asset_id": step.mask.asset_id if step.mask else None,
                    "mask_fingerprint": step.mask.model_dump(mode="json") if step.mask else None,
                    "mask_policy": step.mask_policy, "crop_box": step.crop_box,
                }
                scope = StepProgress(context, index, len(request.steps))
                if step.action != "crop":
                    cache = self.deps.store.paths.cache_dir / "image-inputs" / context.job_id
                    references = [SimpleNamespace(path=canonical_input(path, cache / f"{step.step_id}-ref-{i}.png"))
                                  for i, path in enumerate(item["references"])]
                    source = canonical_input(item["source"], cache / f"{step.step_id}-source.png") if item["source"] else None
                    if source:
                        metadata["canonical_source_sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
                context.begin_step(step.step_id)
                if step.action == "crop":
                    result = self._crop(scope, request, step, item["source"], metadata)
                else:
                    result = self.service.generate_image_batch(
                        scope, provider, prompt=step.prompt, references=references,
                        reference_ids=[ref.asset_id for ref in step.references],
                        count=1, size=step.size, quality=step.quality, model=request.model,
                        entity_type=request.entity_type, entity_id=request.entity_id,
                        kind=request.operation, title=step.title,
                        create_references=step.role is not None, reference_role=step.role,
                        operation=step.action, source_path=source,
                        mask_path=item["mask"] if step.mask_policy == "apply" else None,
                        input_meta=metadata,
                    )
                    if step.mask_policy == "ignore_confirmed":
                        result["warnings"].append("Ρητή επιλογή image-guided edit: η μάσκα δεν στάλθηκε στον provider.")
                result["asset_fingerprints"] = {
                    asset_id: self.deps.assets.get(asset_id).sha256 for asset_id in result["asset_ids"]
                }
                context.complete_step(step.step_id, result)
                cost += float(result.get("cost_usd") or 0)
            results.append(result)
            context.progress(int((index + 1) / len(request.steps) * 100), f"Ολοκληρώθηκαν {index + 1}/{len(request.steps)}")
        return {
            "asset_ids": [asset_id for result in results for asset_id in result.get("asset_ids", [])],
            "reused_asset_ids": reused,
            "warnings": list(dict.fromkeys(w for result in results for w in result.get("warnings", []))),
            "cost_usd": cost, "provider_label": provider.label if provider else "Τοπικό crop", "model": request.model,
        }

    def _crop(self, context, request, step, source, metadata):
        context.progress(30, "Αποθήκευση crop σε νέο αρχείο…")
        data = crop_image(source, step.crop_box)
        asset = self.deps.store.save_image_bytes(
            data, request.entity_type, request.entity_id,
            title=step.title, prompt=step.prompt, provider="local", model=request.model,
            meta={**metadata, "kind": "image.crop", "operation": "crop"},
        )
        refs = []
        if step.role:
            refs.append(self.deps.references.add(
                request.entity_type, request.entity_id, asset.id, role=step.role,
                approved=False, notes="Τοπικό crop — χρειάζεται ξεχωριστή έγκριση.",
            ).id)
        self.deps.history.record(
            provider="local", model=request.model, kind="image.crop", prompt=step.prompt,
            asset_id=asset.id, job_id=context.job_id, entity_type=request.entity_type,
            entity_id=request.entity_id, options=metadata,
        )
        return {"asset_ids": [asset.id], "reference_ids": refs, "cost_usd": 0.0, "warnings": []}

    def _vision(self, context, request, provider):
        previous = context.checkpoint("vision")
        if previous is not None:
            self._validate_checkpoint(previous)
            return {**previous, "cost_usd": 0.0}
        images = [self._input_path(request.candidate).read_bytes()]
        images.extend(self._input_path(ref).read_bytes() for ref in request.vision_references)
        context.begin_step("vision")
        result = provider.analyze(VisionRequest(
            prompt=request.vision_prompt, images=images, model=request.model,
            output_schema=CONSISTENCY_SCHEMA,
        ))
        cost = float(result.estimated_cost_usd or 0)
        self.deps.usage.record(
            provider=provider.name, model=request.model, kind="vision.consistency",
            cost_usd=cost, job_id=context.job_id,
        )
        self.deps.assets.update_meta(request.candidate.asset_id, {"consistency": result.data or {}})
        saved = {
            "report": result.data or {}, "asset_id": request.candidate.asset_id,
            "asset_ids": [request.candidate.asset_id], "cost_usd": cost,
            "asset_fingerprints": {request.candidate.asset_id: request.candidate.sha256},
            "provider_label": provider.label, "warnings": [],
        }
        context.complete_step("vision", saved)
        return saved
