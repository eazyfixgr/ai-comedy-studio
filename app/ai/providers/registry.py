"""Provider factory and registry selected from settings + secret vault."""

from __future__ import annotations

from app.ai.providers.base import (
    ImageProvider,
    LLMProvider,
    ProviderError,
    SpeechProvider,
    VisionProvider,
)
from app.ai.providers.elevenlabs_provider import ElevenLabsProvider
from app.ai.providers.gemini_provider import GeminiProvider
from app.ai.providers.mock import (
    MockImageProvider,
    MockLLMProvider,
    MockSpeechProvider,
    MockVisionProvider,
)
from app.ai.providers.openai_provider import OpenAIProvider
from app.core.secrets import SecretStore
from app.core.redaction import register_secret
from app.core.settings_store import SettingsStore

KIND_LLM = "llm"
KIND_IMAGE = "image"
KIND_SPEECH = "speech"
KIND_VISION = "vision"

PROVIDER_LABELS = {
    "mock": "Mock (offline)",
    "openai": "OpenAI",
    "gemini": "Google Gemini",
    "elevenlabs": "ElevenLabs",
}

IMAGE_PROVIDER_NAMES = ("mock", "openai", "gemini")
LLM_PROVIDER_NAMES = ("mock", "openai", "gemini")
SPEECH_PROVIDER_NAMES = ("mock", "elevenlabs")
VISION_PROVIDER_NAMES = ("mock", "openai", "gemini")


def provider_label(name: str) -> str:
    return PROVIDER_LABELS.get(name, name)


class ProviderFactory:
    def __init__(self, settings: SettingsStore, secrets: SecretStore):
        self.settings = settings
        self.secrets = secrets

    def _key(self, name: str, override: str | None = None) -> str | None:
        if override is not None:
            register_secret(override)
            return override.strip() or None
        return self.secrets.get_api_key(name)

    def create_image(self, name: str, api_key: str | None = None) -> ImageProvider:
        if name == "mock":
            return MockImageProvider()
        if name == "openai":
            return OpenAIProvider(
                self._key(name, api_key),
                image_model=self.settings.get(
                    "providers.image.openai_model", "gpt-image-1"
                ),
                llm_model=self.settings.get(
                    "providers.llm.openai_model", "gpt-4o-mini"
                ),
                vision_model=self.settings.get(
                    "providers.llm.vision_openai_model", "gpt-4o-mini"
                ),
            )
        if name == "gemini":
            return GeminiProvider(
                self._key(name, api_key),
                image_model=self.settings.get(
                    "providers.image.gemini_model", "gemini-2.5-flash-image"
                ),
                llm_model=self.settings.get(
                    "providers.llm.gemini_model", "gemini-2.0-flash"
                ),
                vision_model=self.settings.get(
                    "providers.llm.vision_gemini_model", "gemini-2.0-flash"
                ),
            )
        raise ProviderError(f"Άγνωστος image provider: {name}")

    def create_llm(self, name: str, api_key: str | None = None) -> LLMProvider:
        if name == "mock":
            return MockLLMProvider()
        if name == "openai":
            return OpenAIProvider(
                self._key(name, api_key),
                image_model=self.settings.get(
                    "providers.image.openai_model", "gpt-image-1"
                ),
                llm_model=self.settings.get(
                    "providers.llm.openai_model", "gpt-4o-mini"
                ),
                vision_model=self.settings.get(
                    "providers.llm.vision_openai_model", "gpt-4o-mini"
                ),
            )
        if name == "gemini":
            return GeminiProvider(
                self._key(name, api_key),
                image_model=self.settings.get(
                    "providers.image.gemini_model", "gemini-2.5-flash-image"
                ),
                llm_model=self.settings.get(
                    "providers.llm.gemini_model", "gemini-2.0-flash"
                ),
                vision_model=self.settings.get(
                    "providers.llm.vision_gemini_model", "gemini-2.0-flash"
                ),
            )
        raise ProviderError(f"Άγνωστος LLM provider: {name}")

    def create_vision(self, name: str, api_key: str | None = None) -> VisionProvider:
        if name == "mock":
            return MockVisionProvider()
        if name in ("openai", "gemini"):
            provider = self.create_llm(name, api_key)
            if isinstance(provider, (OpenAIProvider, GeminiProvider)):
                return provider
        raise ProviderError(f"Άγνωστος vision provider: {name}")

    def create_speech(self, name: str, api_key: str | None = None) -> SpeechProvider:
        if name == "mock":
            return MockSpeechProvider()
        if name == "elevenlabs":
            return ElevenLabsProvider(
                self._key(name, api_key),
                default_model=self.settings.get(
                    "providers.speech.elevenlabs_model", "eleven_multilingual_v2"
                ),
                default_voice_id=self.settings.get(
                    "providers.speech.elevenlabs_voice_id", ""
                ),
            )
        raise ProviderError(f"Άγνωστος speech provider: {name}")

    def create(
        self, kind: str, name: str, api_key: str | None = None
    ) -> object:
        if kind == KIND_IMAGE:
            return self.create_image(name, api_key)
        if kind == KIND_LLM:
            return self.create_llm(name, api_key)
        if kind == KIND_VISION:
            return self.create_vision(name, api_key)
        if kind == KIND_SPEECH:
            return self.create_speech(name, api_key)
        raise ProviderError(f"Άγνωστο είδος provider: {kind}")


class ProviderRegistry:
    def __init__(self, factory: ProviderFactory):
        self.factory = factory

    def names(self, kind: str) -> tuple[str, ...]:
        return {
            KIND_IMAGE: IMAGE_PROVIDER_NAMES,
            KIND_LLM: LLM_PROVIDER_NAMES,
            KIND_SPEECH: SPEECH_PROVIDER_NAMES,
            KIND_VISION: VISION_PROVIDER_NAMES,
        }.get(kind, ())

    def availability(self, kind: str) -> dict[str, bool]:
        availability: dict[str, bool] = {}
        for name in self.names(kind):
            if name == "mock":
                availability[name] = True
                continue
            try:
                provider = self.factory.create(kind, name)
                availability[name] = bool(provider.is_available())  # type: ignore[attr-defined]
            except Exception:
                availability[name] = False
        return availability

    def default_name(self, kind: str) -> str:
        configured = str(self.factory.settings.get(f"providers.{kind}.default", "mock"))
        if configured in self.names(kind):
            return configured
        return "mock"

    def _resolve(self, kind: str, name: str | None):
        chosen = name or self.default_name(kind)
        if chosen not in self.names(kind):
            raise ProviderError(f"Μη υποστηριζόμενος provider '{chosen}' για {kind}.")
        provider = self.factory.create(kind, chosen)
        if not provider.is_available():  # type: ignore[attr-defined]
            label = provider_label(chosen)  # type: ignore[attr-defined]
            if kind == KIND_SPEECH:
                raise ProviderError(
                    f"Λείπει API key για {label}. Πρόσθεσέ το στις Ρυθμίσεις → Providers."
                )
            raise ProviderError(
                f"Λείπει API key για {label}. Πρόσθεσέ το στις Ρυθμίσεις → Providers."
            )
        return provider

    def resolve_image(self, name: str | None = None) -> ImageProvider:
        return self._resolve(KIND_IMAGE, name)  # type: ignore[return-value]

    def resolve_llm(self, name: str | None = None) -> LLMProvider:
        return self._resolve(KIND_LLM, name)  # type: ignore[return-value]

    def resolve_vision(self, name: str | None = None) -> VisionProvider:
        return self._resolve(KIND_VISION, name)  # type: ignore[return-value]

    def resolve_speech(self, name: str | None = None) -> SpeechProvider:
        return self._resolve(KIND_SPEECH, name)  # type: ignore[return-value]
