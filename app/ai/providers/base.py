"""Provider interfaces.

Note: the planned architecture mentions async providers. In a desktop app the
Job Queue already runs work off the UI thread, so the adapters use synchronous
HTTP calls inside worker threads. The interfaces stay isolated so switching to
asyncio later only touches the provider layer.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.schemas.providers import (
    ImageRequest,
    ImageResult,
    LLMRequest,
    LLMResult,
    ProviderCapabilities,
    SpeechRequest,
    SpeechResult,
    VoiceInfo,
    VisionRequest,
)


class ProviderError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        provider: str = "",
        retryable: bool = False,
        status_code: int | None = None,
        technical_details: str = "",
        request_id: str = "",
    ):
        super().__init__(message)
        self.provider = provider
        self.retryable = retryable
        self.status_code = status_code
        self.technical_details = technical_details
        self.request_id = request_id

    def user_message(self) -> str:
        return str(self)


class MissingKeyError(ProviderError):
    def __init__(self, provider: str, label: str = ""):
        name = label or provider
        super().__init__(
            f"Λείπει API key για {name}. Πρόσθεσέ το στις Ρυθμίσεις → Providers.",
            provider=provider,
        )


def guess_image_mime(data: bytes) -> str:
    if data.startswith(b"\x89PNG"):
        return "image/png"
    if data.startswith(b"\xff\xd8"):
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"GIF8"):
        return "image/gif"
    return "image/png"


class BaseProvider(ABC):
    name: str = ""
    label: str = ""

    @abstractmethod
    def capabilities(self) -> ProviderCapabilities:
        raise NotImplementedError

    @abstractmethod
    def is_available(self) -> bool:
        raise NotImplementedError

    @abstractmethod
    def test_connection(self) -> str:
        raise NotImplementedError


class LLMProvider(BaseProvider):
    @abstractmethod
    def generate_structured(self, request: LLMRequest) -> LLMResult:
        raise NotImplementedError


class ImageProvider(BaseProvider):
    def image_capabilities(self, model: str | None = None) -> ProviderCapabilities:
        return self.capabilities()

    @abstractmethod
    def generate(self, request: ImageRequest) -> ImageResult:
        raise NotImplementedError

    def edit(self, request: ImageRequest) -> ImageResult:
        raise ProviderError("Ο provider δεν υλοποιεί image editing.", provider=self.name)


class SpeechProvider(BaseProvider):
    @abstractmethod
    def synthesize(self, request: SpeechRequest) -> SpeechResult:
        raise NotImplementedError

    def list_voices(self) -> list[VoiceInfo]:
        return []


class VisionProvider(BaseProvider):
    @abstractmethod
    def analyze(self, request: VisionRequest) -> LLMResult:
        raise NotImplementedError
