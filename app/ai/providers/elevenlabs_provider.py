"""ElevenLabs text-to-speech adapter."""

from __future__ import annotations

import httpx

from app.core.redaction import register_secret

from app.ai.providers.base import (
    MissingKeyError,
    ProviderError,
    SpeechProvider,
)
from app.ai.providers.http_util import raise_for_provider, wrap_request_error
from app.ai.providers.pricing import estimate_tts_cost
from app.schemas.providers import (
    ProviderCapabilities,
    SpeechRequest,
    SpeechResult,
    VoiceInfo,
)

API_BASE = "https://api.elevenlabs.io/v1"


class ElevenLabsProvider(SpeechProvider):
    name = "elevenlabs"
    label = "ElevenLabs"

    def __init__(
        self,
        api_key: str | None,
        default_model: str = "eleven_multilingual_v2",
        default_voice_id: str = "",
    ):
        self.api_key = (api_key or "").strip() or None
        register_secret(self.api_key)
        self.default_model = default_model
        self.default_voice_id = default_voice_id

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            name=self.name,
            label=self.label,
            supports_speech=True,
            notes="TTS με μόνιμο voice ID ανά χαρακτήρα. Το κόστος είναι κατά προσέγγιση.",
        )

    def is_available(self) -> bool:
        return bool(self.api_key)

    def _headers(self) -> dict[str, str]:
        if not self.api_key:
            raise MissingKeyError(self.name, self.label)
        return {"xi-api-key": self.api_key}

    def _client(self, timeout: float = 120.0) -> httpx.Client:
        return httpx.Client(
            base_url=API_BASE,
            headers=self._headers(),
            timeout=httpx.Timeout(timeout, connect=20.0),
        )

    def test_connection(self) -> str:
        try:
            with self._client(timeout=30.0) as client:
                response = client.get("/voices")
                raise_for_provider(response, self.label, self.name)
                voices = response.json().get("voices", [])
        except ProviderError:
            raise
        except Exception as exc:
            raise wrap_request_error(exc, self.label, self.name) from exc
        return f"Σύνδεση ElevenLabs OK · {len(voices)} διαθέσιμες φωνές."

    def list_voices(self) -> list[VoiceInfo]:
        try:
            with self._client(timeout=45.0) as client:
                response = client.get("/voices")
                raise_for_provider(response, self.label, self.name)
                raw = response.json().get("voices", [])
        except ProviderError:
            raise
        except Exception as exc:
            raise wrap_request_error(exc, self.label, self.name) from exc
        voices: list[VoiceInfo] = []
        for item in raw:
            if not isinstance(item, dict) or not item.get("voice_id"):
                continue
            voices.append(
                VoiceInfo(
                    id=str(item["voice_id"]),
                    name=str(item.get("name", "")),
                    labels=item.get("labels") or {},
                )
            )
        return voices

    def synthesize(self, request: SpeechRequest) -> SpeechResult:
        voice_id = (request.voice_id or self.default_voice_id).strip()
        if not voice_id:
            raise ProviderError(
                "Δεν έχει οριστεί Voice ID. Όρισέ το στον χαρακτήρα ή στις Ρυθμίσεις.",
                provider=self.name,
            )
        model = request.model or self.default_model
        body = {
            "text": request.text,
            "model_id": model,
            "voice_settings": {
                "stability": max(0.0, min(1.0, request.stability)),
                "similarity_boost": max(0.0, min(1.0, request.similarity)),
                "speed": max(0.7, min(1.2, request.speed)),
                "use_speaker_boost": True,
            },
        }
        try:
            with self._client(timeout=180.0) as client:
                response = client.post(
                    f"/text-to-speech/{voice_id}",
                    params={"output_format": "mp3_44100_128"},
                    json=body,
                    headers={"Accept": "audio/mpeg"},
                )
                raise_for_provider(response, self.label, self.name)
                data = response.content
        except ProviderError:
            raise
        except Exception as exc:
            raise wrap_request_error(exc, self.label, self.name) from exc
        if not data:
            raise ProviderError(
                "Το ElevenLabs επέστρεψε κενό ηχητικό αρχείο.", provider=self.name
            )
        return SpeechResult(
            data=data,
            mime_type="audio/mpeg",
            provider=self.name,
            model=model,
            estimated_cost_usd=estimate_tts_cost(len(request.text)),
            duration_seconds=max(0.5, len(request.text) / 14.0),
        )
