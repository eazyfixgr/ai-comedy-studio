"""Immutable, versioned work descriptions. Credentials are never part of them."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class FrozenModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class AssetInput(FrozenModel):
    asset_id: str
    sha256: str
    reference_id: str | None = None
    entity_type: str | None = None
    entity_id: str | None = None
    entity_version: int | None = None
    entity_name: str | None = None
    role: str | None = None


class ImageStep(FrozenModel):
    step_id: str
    prompt: str
    title: str
    role: str | None = None
    references: tuple[AssetInput, ...] = ()
    size: str = "1024x1024"
    quality: str | None = None
    action: Literal["generate", "edit", "crop"] = "generate"
    source: AssetInput | None = None
    mask: AssetInput | None = None
    mask_policy: Literal["none", "apply", "ignore_confirmed"] = "none"
    crop_box: tuple[int, int, int, int] | None = None

    @model_validator(mode="after")
    def valid_edit(self):
        if self.action in ("edit", "crop") and self.source is None:
            raise ValueError("Η επεξεργασία απαιτεί εικόνα-πηγή.")
        if self.action == "generate" and (self.source or self.mask or self.crop_box):
            raise ValueError("Η νέα παραγωγή δεν δέχεται source/mask/crop πεδία.")
        if self.action == "crop" and (self.crop_box is None or self.references or self.mask):
            raise ValueError("Το crop χρειάζεται μόνο πηγή και περιοχή.")
        if self.action != "crop" and self.crop_box is not None:
            raise ValueError("Η περιοχή crop δεν εφαρμόζεται σε API κλήση.")
        if bool(self.mask) != (self.mask_policy != "none") or (self.mask and self.action != "edit"):
            raise ValueError("Μη έγκυρη πολιτική μάσκας.")
        return self


class ProductionRequest(FrozenModel):
    schema_version: Literal[1, 2] = 2
    operation: Literal["image.concept", "image.variants", "vision.consistency", "image.generate", "image.edit", "image.crop"]
    entity_type: Literal["character", "location", "prop"]
    entity_id: str
    entity_version: int = Field(ge=1)
    provider: Literal["mock", "openai", "gemini", "local"]
    model: str
    title: str
    steps: tuple[ImageStep, ...] = Field(default=(), max_length=64)
    candidate: AssetInput | None = None
    vision_references: tuple[AssetInput, ...] = ()
    vision_prompt: str = ""

    @model_validator(mode="after")
    def complete_plan(self):
        if self.operation == "vision.consistency":
            if self.candidate is None or not self.vision_references or not self.vision_prompt or self.steps:
                raise ValueError("Ο οπτικός έλεγχος χρειάζεται εικόνα, references και οδηγία.")
        elif not self.steps or self.candidate is not None:
            raise ValueError("Η παραγωγή χρειάζεται τουλάχιστον ένα πλήρες βήμα εικόνας.")
        expected = {"image.generate": "generate", "image.edit": "edit", "image.crop": "crop"}.get(self.operation)
        if expected and any(step.action != expected for step in self.steps):
            raise ValueError("Τα βήματα δεν συμφωνούν με τη λειτουργία του αιτήματος.")
        if (self.operation == "image.crop") != (self.provider == "local"):
            raise ValueError("Το τοπικό crop δεν καλεί AI provider.")
        ids = [step.step_id for step in self.steps]
        if len(ids) != len(set(ids)):
            raise ValueError("Τα βήματα παραγωγής πρέπει να έχουν μοναδικά IDs.")
        return self
