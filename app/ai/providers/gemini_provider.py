"""Google Gemini adapter via the Generative Language REST API."""

from __future__ import annotations

import base64
import json
import mimetypes

import httpx

from app.core.redaction import register_secret
from app.ai.providers.image_capabilities import image_capabilities
from app.ai.providers.image_validation import validate_request

from app.ai.providers.base import (
    ImageProvider,
    LLMProvider,
    MissingKeyError,
    ProviderError,
    VisionProvider,
    guess_image_mime,
)
from app.ai.providers.http_util import (
    raise_for_provider,
    strip_code_fence,
    wrap_request_error,
)
from app.ai.providers.pricing import estimate_image_cost, estimate_text_cost
from app.schemas.providers import (
    ImageOutput,
    ImageRequest,
    ImageResult,
    LLMRequest,
    LLMResult,
    ProviderCapabilities,
    VisionRequest,
)

API_BASE = "https://generativelanguage.googleapis.com/v1beta"
MAX_REFS = 6


class GeminiProvider(ImageProvider, LLMProvider, VisionProvider):
    name = "gemini"
    label = "Google Gemini"

    def __init__(
        self,
        api_key: str | None,
        image_model: str = "gemini-2.5-flash-image",
        llm_model: str = "gemini-2.0-flash",
        vision_model: str = "gemini-2.0-flash",
    ):
        self.api_key = (api_key or "").strip() or None
        register_secret(self.api_key)
        self.image_model = image_model
        self.llm_model = llm_model
        self.vision_model = vision_model

    def capabilities(self) -> ProviderCapabilities:
        return self.image_capabilities().model_copy(update={"supports_vision": True, "supports_json_mode": True})

    def image_capabilities(self, model: str | None = None) -> ProviderCapabilities:
        return image_capabilities(self.name, model or self.image_model)

    def is_available(self) -> bool:
        return bool(self.api_key)

    def _headers(self) -> dict[str, str]:
        if not self.api_key:
            raise MissingKeyError(self.name, self.label)
        return {"x-goog-api-key": self.api_key}

    def _client(self, timeout: float = 120.0) -> httpx.Client:
        return httpx.Client(
            base_url=API_BASE,
            headers=self._headers(),
            timeout=httpx.Timeout(timeout, connect=20.0),
        )

    def test_connection(self) -> str:
        try:
            with self._client(timeout=30.0) as client:
                response = client.get("/models", params={"pageSize": 100})
                raise_for_provider(response, self.label, self.name)
                models = response.json().get("models", [])
        except ProviderError:
            raise
        except Exception as exc:
            raise wrap_request_error(exc, self.label, self.name) from exc
        names = [str(item.get("name", "")).replace("models/", "") for item in models]
        image_ok = any(self.image_model in name for name in names)
        note = (
            f"Το μοντέλο εικόνας {self.image_model} είναι διαθέσιμο."
            if image_ok
            else f"Δεν βρέθηκε το μοντέλο εικόνας {self.image_model} στη λίστα."
        )
        return f"Σύνδεση Gemini OK · {len(names)} μοντέλα. {note}"

    def _generate_content(
        self, model: str, body: dict, timeout: float = 180.0
    ) -> dict:
        try:
            with self._client(timeout=timeout) as client:
                response = client.post(f"/models/{model}:generateContent", json=body)
                raise_for_provider(response, self.label, self.name)
                return response.json()
        except ProviderError:
            raise
        except Exception as exc:
            raise wrap_request_error(exc, self.label, self.name) from exc

    @staticmethod
    def _parts(payload: dict) -> list[dict]:
        candidates = payload.get("candidates") or []
        if not candidates:
            return []
        content = candidates[0].get("content") or {}
        return content.get("parts") or []

    @classmethod
    def _text(cls, payload: dict) -> str:
        pieces = []
        for part in cls._parts(payload):
            text = part.get("text")
            if text:
                pieces.append(str(text))
        return "".join(pieces).strip()

    @staticmethod
    def _usage(payload: dict) -> dict:
        usage = payload.get("usageMetadata") or {}
        return {
            "prompt_tokens": usage.get("promptTokenCount"),
            "completion_tokens": usage.get("candidatesTokenCount"),
        }

    def _run_text(
        self,
        *,
        model: str,
        prompt: str,
        system: str,
        output_schema: dict | None,
        temperature: float,
        max_tokens: int,
        images: list[bytes] | None = None,
    ) -> LLMResult:
        parts: list[dict] = [{"text": prompt}]
        for image_bytes in images or []:
            parts.append(
                {
                    "inlineData": {
                        "mimeType": guess_image_mime(image_bytes),
                        "data": base64.b64encode(image_bytes).decode("ascii"),
                    }
                }
            )
        body: dict = {"contents": [{"role": "user", "parts": parts}]}
        system_text = system.strip()
        if output_schema:
            system_text = (
                system_text
                + "\n\nΕπέστρεψε ΜΟΝΟ έγκυρο JSON σύμφωνα με το schema:\n"
                + json.dumps(output_schema, ensure_ascii=False)
            ).strip()
        if system_text:
            body["systemInstruction"] = {"parts": [{"text": system_text}]}
        generation_config: dict = {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
        }
        if output_schema:
            generation_config["responseMimeType"] = "application/json"
        body["generationConfig"] = generation_config

        payload = self._generate_content(model, body)
        text = self._text(payload)
        if not text and payload.get("promptFeedback"):
            raise ProviderError(
                f"{self.label}: το αίτημα μπλοκαρίστηκε: "
                f"{payload.get('promptFeedback')}",
                provider=self.name,
            )
        parsed: dict | None = None
        if output_schema and text:
            try:
                parsed = json.loads(strip_code_fence(text))
            except json.JSONDecodeError as exc:
                raise ProviderError(
                    f"{self.label}: το μοντέλο δεν επέστρεψε έγκυρο JSON.",
                    provider=self.name,
                ) from exc
        usage = self._usage(payload)
        cost = estimate_text_cost(
            model, usage.get("prompt_tokens"), usage.get("completion_tokens")
        )
        return LLMResult(
            text=text,
            data=parsed,
            provider=self.name,
            model=model,
            estimated_cost_usd=cost,
            usage=usage,
        )

    def generate_structured(self, request: LLMRequest) -> LLMResult:
        return self._run_text(
            model=request.model or self.llm_model,
            prompt=request.prompt,
            system=request.system,
            output_schema=request.output_schema,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
        )

    def analyze(self, request: VisionRequest) -> LLMResult:
        return self._run_text(
            model=request.model or self.vision_model,
            prompt=request.prompt,
            system="Είσαι αυστηρός ελεγκτής οπτικής συνέπειας χαρακτήρων σε animation.",
            output_schema=request.output_schema,
            temperature=0.1,
            max_tokens=1500,
            images=request.images[:6],
        )

    @staticmethod
    def _orientation_hint(size: str) -> str:
        try:
            width, height = (int(value) for value in size.lower().split("x"))
        except (ValueError, AttributeError):
            return ""
        if height > width * 1.15:
            return "Vertical portrait composition."
        if width > height * 1.15:
            return "Horizontal widescreen composition."
        return "Square composition."

    def generate(self, request: ImageRequest) -> ImageResult:
        model = request.model or self.image_model
        warnings: list[str] = []
        refs = validate_request(
            request, self.image_capabilities(model), editing=request.source_image is not None
        )
        if self.image_capabilities(model).size_behavior == "aspect_hint":
            warnings.append("Οι διαστάσεις εξόδου Gemini μπορεί να διαφέρουν από το μέγεθος σύνθεσης.")

        parts: list[dict] = [{"text": request.prompt}]
        for path in refs:
            mime = mimetypes.guess_type(path.name)[0] or "image/png"
            parts.append(
                {
                    "inlineData": {
                        "mimeType": mime,
                        "data": base64.b64encode(path.read_bytes()).decode("ascii"),
                    }
                }
            )
        hint = self._orientation_hint(request.size)
        if hint:
            parts.append({"text": hint})
        body = {
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {
                "responseModalities": ["TEXT", "IMAGE"],
                "temperature": 1.0,
            },
        }

        count = max(1, min(request.count, 4))
        outputs: list[ImageOutput] = []
        for _ in range(count):
            payload = self._generate_content(model, body, timeout=240.0)
            for part in self._parts(payload):
                inline = part.get("inlineData") or part.get("inline_data")
                if not inline:
                    continue
                data = inline.get("data")
                if not data:
                    continue
                outputs.append(
                    ImageOutput(
                        data=base64.b64decode(data),
                        mime_type=inline.get("mimeType")
                        or inline.get("mime_type")
                        or "image/png",
                    )
                )
        if not outputs:
            text = self._text(payload) if "payload" in locals() else ""
            raise ProviderError(
                f"{self.label}: δεν επιστράφηκε εικόνα. {text[:300]}",
                provider=self.name,
            )
        return ImageResult(
            images=outputs,
            provider=self.name,
            model=model,
            estimated_cost_usd=estimate_image_cost(self.name, model, len(outputs)),
            warnings=warnings,
        )

    def edit(self, request: ImageRequest) -> ImageResult:
        source = request.source_image or (request.references[0] if request.references else None)
        request = request.model_copy(update={"source_image": source})
        validate_request(request, self.image_capabilities(request.model), editing=True)
        return self.generate(request)
