from __future__ import annotations

import json

from PIL import Image

from app.ai.providers.mock import (
    MockImageProvider,
    MockLLMProvider,
    MockSpeechProvider,
    MockVisionProvider,
)
from app.schemas.providers import (
    ImageRequest,
    LLMRequest,
    SpeechRequest,
    VisionRequest,
)


def test_mock_image_outputs_valid_pngs(tmp_path):
    provider = MockImageProvider()
    ref = tmp_path / "ref.png"
    Image.new("RGB", (32, 32), "blue").save(ref)
    result = provider.generate(
        ImageRequest(prompt="Bob looks angry", count=2, references=[ref])
    )
    assert result.provider == "mock"
    assert len(result.images) == 2
    for image in result.images:
        assert image.data.startswith(b"\x89PNG")
    assert provider.capabilities().max_references >= 1


def test_mock_llm_returns_structured_demo():
    result = MockLLMProvider().generate_structured(LLMRequest(prompt="idea"))
    assert result.data is not None
    assert result.data["scenes"]
    json.dumps(result.data)


def test_mock_vision_returns_checks():
    result = MockVisionProvider().analyze(VisionRequest(prompt="compare"))
    assert result.data is not None
    assert "checks" in result.data
    assert "overall_score" in result.data


def test_mock_speech_returns_wav():
    result = MockSpeechProvider().synthesize(
        SpeechRequest(text="Γεια σου Bob", voice_id="mock")
    )
    assert result.data.startswith(b"RIFF")
    assert result.mime_type == "audio/wav"
    assert result.duration_seconds and result.duration_seconds > 0


def test_registry_availability_without_and_with_keys(studio):
    availability = studio.registry.availability("image")
    assert availability["mock"] is True
    assert availability["openai"] is False
    studio.secrets.set_api_key("openai", "sk-test")
    studio.reload_providers()
    availability = studio.registry.availability("image")
    assert availability["openai"] is True
    provider = studio.registry.resolve_image("openai")
    assert provider.name == "openai"
    assert provider.capabilities().supports_references is True
