from __future__ import annotations

import base64
import json

import pytest

import app.ai.providers.elevenlabs_provider as eleven_module
import app.ai.providers.gemini_provider as gemini_module
import app.ai.providers.openai_provider as openai_module
from app.ai.providers.base import MissingKeyError
from app.ai.providers.elevenlabs_provider import ElevenLabsProvider
from app.ai.providers.gemini_provider import GeminiProvider
from app.ai.providers.openai_provider import OpenAIProvider
from app.schemas.providers import (
    ImageRequest,
    LLMRequest,
    SpeechRequest,
)


class FakeResponse:
    def __init__(self, payload=None, content: bytes = b"", status: int = 200):
        self._payload = payload
        self.content = content
        self.status_code = status
        self.text = json.dumps(payload)[:400] if payload is not None else ""

    @property
    def is_success(self) -> bool:
        return 200 <= self.status_code < 300

    def json(self):
        return self._payload

    def raise_for_status(self) -> None:
        if not self.is_success:
            raise RuntimeError(self.text)


class FakeClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def post(self, url, **kwargs):
        self.calls.append(("POST", url, kwargs))
        return self.responses.pop(0)

    def get(self, url, **kwargs):
        self.calls.append(("GET", url, kwargs))
        return self.responses.pop(0)


def _patch_client(monkeypatch, module, client: FakeClient) -> None:
    monkeypatch.setattr(module.httpx, "Client", lambda **_kwargs: client)


def test_openai_structured_json_and_cost(monkeypatch):
    payload = {
        "choices": [{"message": {"content": '{"title": "Episode"}'}}],
        "usage": {"prompt_tokens": 1000, "completion_tokens": 500},
    }
    client = FakeClient([FakeResponse(payload)])
    _patch_client(monkeypatch, openai_module, client)
    provider = OpenAIProvider("sk-test", image_model="gpt-image-1")
    result = provider.generate_structured(
        LLMRequest(
            prompt="Write an idea",
            system="You are a comedy writer.",
            output_schema={"type": "object"},
        )
    )
    assert result.data == {"title": "Episode"}
    assert result.estimated_cost_usd is not None
    body = client.calls[0][2]["json"]
    assert body["response_format"] == {"type": "json_object"}
    assert "JSON Schema" in body["messages"][0]["content"]


def test_openai_image_generation_decodes_b64(monkeypatch, tmp_path):
    png = _png_bytes()
    payload = {"data": [{"b64_json": base64.b64encode(png).decode("ascii")}]}
    client = FakeClient([FakeResponse(payload)])
    _patch_client(monkeypatch, openai_module, client)
    provider = OpenAIProvider("sk-test")
    result = provider.generate(
        ImageRequest(prompt="Bob", count=1, size="1024x1024")
    )
    assert result.images[0].data == png
    method, url, kwargs = client.calls[0]
    assert method == "POST"
    assert url == "/images/generations"
    assert kwargs["json"]["model"] == "gpt-image-1"


def test_openai_reference_edit_uses_multipart(monkeypatch, tmp_path):
    png = _png_bytes()
    ref_path = tmp_path / "ref.png"
    ref_path.write_bytes(png)
    payload = {"data": [{"b64_json": base64.b64encode(png).decode("ascii")}]}
    client = FakeClient([FakeResponse(payload)])
    _patch_client(monkeypatch, openai_module, client)
    provider = OpenAIProvider("sk-test")
    provider.generate(
        ImageRequest(prompt="Keep identity", references=[ref_path], count=1)
    )
    _method, url, kwargs = client.calls[0]
    assert url == "/images/edits"
    assert kwargs["files"]
    assert kwargs["files"][0][0] == "image[]"


def test_openai_missing_key():
    provider = OpenAIProvider(None)
    with pytest.raises(MissingKeyError):
        provider.generate(ImageRequest(prompt="x"))


def test_gemini_text_json(monkeypatch):
    payload = {
        "candidates": [
            {"content": {"parts": [{"text": '{"title": "Gemini episode"}'}]}}
        ],
        "usageMetadata": {"promptTokenCount": 100, "candidatesTokenCount": 50},
    }
    client = FakeClient([FakeResponse(payload)])
    _patch_client(monkeypatch, gemini_module, client)
    provider = GeminiProvider("test-key")
    result = provider.generate_structured(
        LLMRequest(prompt="Idea", output_schema={"type": "object"})
    )
    assert result.data == {"title": "Gemini episode"}
    body = client.calls[0][2]["json"]
    assert body["generationConfig"]["responseMimeType"] == "application/json"


def test_gemini_image_inline_data(monkeypatch):
    png = _png_bytes()
    payload = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "inlineData": {
                                "mimeType": "image/png",
                                "data": base64.b64encode(png).decode("ascii"),
                            }
                        }
                    ]
                }
            }
        ]
    }
    client = FakeClient([FakeResponse(payload)])
    _patch_client(monkeypatch, gemini_module, client)
    provider = GeminiProvider("test-key")
    result = provider.generate(ImageRequest(prompt="Bob", count=1))
    assert result.images[0].data == png
    body = client.calls[0][2]["json"]
    assert body["generationConfig"]["responseModalities"] == ["TEXT", "IMAGE"]


def test_elevenlabs_synthesis(monkeypatch):
    client = FakeClient([FakeResponse(content=b"ID3fake-mp3")])
    _patch_client(monkeypatch, eleven_module, client)
    provider = ElevenLabsProvider("xi-test")
    result = provider.synthesize(
        SpeechRequest(text="Γεια σου", voice_id="voice-1")
    )
    assert result.data == b"ID3fake-mp3"
    assert result.mime_type == "audio/mpeg"
    _method, url, kwargs = client.calls[0]
    assert "text-to-speech/voice-1" in url
    assert kwargs["json"]["text"] == "Γεια σου"


def test_elevenlabs_requires_voice_id(monkeypatch):
    client = FakeClient([])
    _patch_client(monkeypatch, eleven_module, client)
    provider = ElevenLabsProvider("xi-test")
    with pytest.raises(Exception):
        provider.synthesize(SpeechRequest(text="test", voice_id=""))


def _png_bytes() -> bytes:
    from io import BytesIO

    from PIL import Image

    buffer = BytesIO()
    Image.new("RGB", (32, 32), "red").save(buffer, format="PNG")
    return buffer.getvalue()
