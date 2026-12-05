"""Provider request/response models shared by all adapters."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field


class ProviderCapabilities(BaseModel):
    name: str
    label: str
    supports_image_generation: bool = False
    supports_edits: bool = False
    supports_references: bool = False
    supports_masks: bool = False
    max_references: int = 0
    supports_vision: bool = False
    supports_json_mode: bool = False
    supports_speech: bool = False
    image_sizes: list[str] = Field(default_factory=list)
    image_qualities: list[str] = Field(default_factory=list)
    size_behavior: Literal["exact", "aspect_hint"] = "exact"
    notes: str = ""


class ImageRequest(BaseModel):
    prompt: str
    references: list[Path] = Field(default_factory=list)
    source_image: Path | None = None
    mask: Path | None = None
    count: int = 1
    size: str = "1024x1024"
    quality: str | None = None
    model: str | None = None

    model_config = {"arbitrary_types_allowed": True}


class ImageOutput(BaseModel):
    data: bytes
    mime_type: str = "image/png"
    revised_prompt: str = ""


class ImageResult(BaseModel):
    images: list[ImageOutput] = Field(default_factory=list)
    provider: str = ""
    model: str = ""
    estimated_cost_usd: float | None = None
    warnings: list[str] = Field(default_factory=list)


class LLMRequest(BaseModel):
    prompt: str
    system: str = ""
    output_schema: dict | None = None
    model: str | None = None
    temperature: float = 0.4
    max_tokens: int = 3000


class LLMResult(BaseModel):
    text: str = ""
    data: dict | None = None
    provider: str = ""
    model: str = ""
    estimated_cost_usd: float | None = None
    usage: dict = Field(default_factory=dict)


class VisionRequest(BaseModel):
    prompt: str
    images: list[bytes] = Field(default_factory=list)
    output_schema: dict | None = None
    model: str | None = None


class SpeechRequest(BaseModel):
    text: str
    voice_id: str
    model: str | None = None
    language: str = "el"
    speed: float = 1.0
    stability: float = 0.5
    similarity: float = 0.75
    emotion: str = ""


class SpeechResult(BaseModel):
    data: bytes
    mime_type: str = "audio/mpeg"
    provider: str = ""
    model: str = ""
    estimated_cost_usd: float | None = None
    duration_seconds: float | None = None


class VoiceInfo(BaseModel):
    id: str
    name: str
    labels: dict = Field(default_factory=dict)
