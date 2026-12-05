"""Submission/recovery boundary: UI data is frozen before worker execution."""

from functools import partial

from app.ai.services.generation_service import GenerationService
from app.ai.services.production_executor import ProductionExecutor
from app.ai.services.production_plan import ProductionPlanner
from app.ai.services.image_studio_plan import ImageStudioPlanner
from app.core.redaction import sanitize_data
from app.schemas.jobs import ProductionRequest


class ProductionJobs:
    def __init__(self, deps, job_queue, resolve_provider):
        self.deps = deps
        self.queue = job_queue
        self.resolve_provider = resolve_provider
        service = GenerationService(deps)
        self.planner = ProductionPlanner(service)
        self.executor = ProductionExecutor(service)
        self.image_planner = ImageStudioPlanner(service)

    def _submit(self, request, provider, callbacks=None, retry_of=None, checkpoints=None):
        payload = request.model_dump(mode="json")
        if sanitize_data(payload) != payload:
            raise ValueError("Το αίτημα περιέχει πιθανό API key σε μη επιτρεπόμενο πεδίο.")
        return self.queue.submit(
            request.operation, request.title,
            partial(self.executor.execute, request=request, provider=provider),
            provider=request.provider, callbacks=callbacks,
            meta={"work": payload, "retry_of": retry_of},
            initial_result={"checkpoints": checkpoints or {}},
        )

    def submit_concepts(self, *, provider_name, callbacks=None, **inputs):
        provider = self.resolve_provider("image", provider_name)
        request = self.planner.concepts(provider=provider, **inputs)
        return self._submit(request, provider, callbacks)

    def submit_variants(self, *, provider_name, callbacks=None, **inputs):
        provider = self.resolve_provider("image", provider_name)
        request = self.planner.variants(provider=provider, **inputs)
        return self._submit(request, provider, callbacks)

    def submit_consistency(self, *, provider_name=None, callbacks=None, **inputs):
        provider = self.resolve_provider("vision", provider_name)
        request = self.planner.consistency(provider=provider, **inputs)
        return self._submit(request, provider, callbacks)

    def submit_image_studio(self, *, action, provider_name="mock", callbacks=None, **inputs):
        provider = None if action == "crop" else self.resolve_provider("image", provider_name)
        request = self.image_planner.prepare(action=action, provider=provider, **inputs)
        return self._submit(request, provider, callbacks)

    def retry(self, job_id: str, *, allow_uncertain: bool = False, callbacks=None) -> str:
        row = self.queue.jobs.get(job_id)
        if row is None or row.status not in ("interrupted", "failed", "cancelled"):
            raise ValueError("Μόνο αποτυχημένες, ακυρωμένες ή διακοπείσες εργασίες μπορούν να συνεχιστούν.")
        child = self.queue.jobs.find_retry(job_id)
        if child is not None:
            raise ValueError(f"Υπάρχει ήδη νεότερη προσπάθεια {child.id}. Επίλεξε αυτή την εργασία.")
        payload = (row.payload_json or {}).get("work")
        if payload is None:
            raise ValueError("Η παλιά εργασία δεν διαθέτει αποθηκευμένο production plan.")
        request = ProductionRequest.model_validate(payload)
        result = row.result_json or {}
        if result.get("in_flight_step") and request.provider not in ("mock", "local") and not allow_uncertain:
            raise ValueError(
                "Η τελευταία κλήση ενδέχεται να χρεώθηκε. Χρειάζεται ρητή επιβεβαίωση νέας προσπάθειας."
            )
        kind = "vision" if request.operation == "vision.consistency" else "image"
        provider = None if request.provider == "local" else self.resolve_provider(kind, request.provider)
        checkpoints = result.get("checkpoints", {})
        return self._submit(request, provider, callbacks, retry_of=job_id, checkpoints=checkpoints)
