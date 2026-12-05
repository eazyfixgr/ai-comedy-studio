"""OpenAI adapter: chat, images (generation + reference edits), vision."""

from __future__ import annotations

import base64
import json
from pathlib import Path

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
    mime_for_path,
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

API_BASE = "https://api.openai.com/v1"
RETRYABLE_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}
MAX_REFS = 8


class OpenAIProvider(ImageProvider, LLMProvider, VisionProvider):
    name = "openai"
    label = "OpenAI"

    def __init__(
        self,
        api_key: str | None,
        image_model: str = "gpt-image-1",
        llm_model: str = "gpt-4o-mini",
        vision_model: str = "gpt-4o-mini",
        organization: str = "",
    ):
        self.api_key = (api_key or "").strip() or None
        register_secret(self.api_key)
        self.image_model = image_model
        self.llm_model = llm_model
        self.vision_model = vision_model
        self.organization = organization

    def capabilities(self) -> ProviderCapabilities:
        return self.image_capabilities().model_copy(update={"supports_vision": True, "supports_json_mode": True})

    def image_capabilities(self, model: str | None = None) -> ProviderCapabilities:
        return image_capabilities(self.name, model or self.image_model)

    def is_available(self) -> bool:
        return bool(self.api_key)

    def _headers(self) -> dict[str, str]:
        if not self.api_key:
            raise MissingKeyError(self.name, self.label)
        headers = {"Authorization": f"Bearer {self.api_key}"}
        if self.organization:
            headers["OpenAI-Organization"] = self.organization
        return headers

    def _client(self, timeout: float = 120.0) -> httpx.Client:
        return httpx.Client(
            base_url=API_BASE,
            headers=self._headers(),
            timeout=httpx.Timeout(timeout, connect=20.0),
        )

    def _raise(self, response: httpx.Response) -> None:
        raise_for_provider(response, self.label, self.name)

    def test_connection(self) -> str:
        try:
            with self._client(timeout=30.0) as client:
                response = client.get("/models")
                self._raise(response)
                models = response.json().get("data", [])
        except ProviderError:
            raise
        except Exception as exc:
            raise wrap_request_error(exc, self.label, self.name) from exc
        found_image = any(
            item.get("id") == self.image_model for item in models if isinstance(item, dict)
        )
        image_note = (
            f"Το μοντέλο εικόνας {self.image_model} είναι διαθέσιμο."
            if found_image
            else f"Προσοχή: δεν βρέθηκε το μοντέλο εικόνας {self.image_model} στη λίστα."
        )
        return f"Σύνδεση OpenAI OK · {len(models)} μοντέλα. {image_note}"

    def _chat_json(
        self,
        *,
        system: str,
        user_content: list[dict] | str,
        model: str,
        temperature: float,
        max_tokens: int,
        output_schema: dict | None,
        timeout: float = 120.0,
    ) -> LLMResult:
        system_parts = [system.strip()] if system.strip() else []
        if output_schema:
            system_parts.append(
                "Επέστρεψε ΜΟΝΟ έγκυρο JSON που συμμορφώνεται με αυτό το JSON Schema:\n"
                + json.dumps(output_schema, ensure_ascii=False)
            )
        messages: list[dict] = []
        if system_parts:
            messages.append({"role": "system", "content": "\n\n".join(system_parts)})
        messages.append({"role": "user", "content": user_content})
        payload: dict = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if output_schema:
            payload["response_format"] = {"type": "json_object"}
        try:
            with self._client(timeout=timeout) as client:
                response = client.post("/chat/completions", json=payload)
                self._raise(response)
                data = response.json()
        except ProviderError:
            raise
        except Exception as exc:
            raise wrap_request_error(exc, self.label, self.name) from exc

        choices = data.get("choices") or []
        text = ""
        if choices:
            text = (choices[0].get("message") or {}).get("content") or ""
        parsed: dict | None = None
        if output_schema and text:
            try:
                parsed = json.loads(strip_code_fence(text))
            except json.JSONDecodeError as exc:
                raise ProviderError(
                    f"{self.label}: το μοντέλο δεν επέστρεψε έγκυρο JSON.",
                    provider=self.name,
                ) from exc
        usage = data.get("usage") or {}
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
        return self._chat_json(
            system=request.system,
            user_content=request.prompt,
            model=request.model or self.llm_model,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            output_schema=request.output_schema,
        )

    def analyze(self, request: VisionRequest) -> LLMResult:
        content: list[dict] = [{"type": "text", "text": request.prompt}]
        for image_bytes in request.images[:6]:
            mime = guess_image_mime(image_bytes)
            encoded = base64.b64encode(image_bytes).decode("ascii")
            content.append(
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{mime};base64,{encoded}"},
                }
            )
        return self._chat_json(
            system="Είσαι αυστηρός ελεγκτής οπτικής συνέπειας χαρακτήρων σε animation.",
            user_content=content,
            model=request.model or self.vision_model,
            temperature=0.1,
            max_tokens=1500,
            output_schema=request.output_schema,
        )

    def _load_reference_files(self, request: ImageRequest) -> tuple[list, list[str]]:
        refs = list(dict.fromkeys(
            ([Path(request.source_image)] if request.source_image else [])
            + [Path(path) for path in request.references]
        ))
        warnings: list[str] = []
        files = [
            ("image[]", (path.name, path.read_bytes(), mime_for_path(path)))
            for path in refs
        ]
        if request.mask:
            files.append(
                ("mask", (Path(request.mask).name, Path(request.mask).read_bytes(), "image/png"))
            )
        return files, warnings

    @staticmethod
    def _dalle_size(size: str) -> str:
        mapping = {
            "1536x1024": "1792x1024",
            "1024x1536": "1024x1792",
            "768x768": "1024x1024",
            "512x512": "1024x1024",
        }
        return mapping.get(size.lower(), size)

    @staticmethod
    def _dalle_quality(quality: str | None) -> str:
        return "hd" if (quality or "").lower() in ("hd", "high") else "standard"

    def _image_payload(
        self, request: ImageRequest, model: str, has_refs: bool
    ) -> dict:
        payload: dict = {
            "model": model,
            "prompt": request.prompt,
            "size": request.size,
            "n": max(1, min(request.count, 4)),
        }
        if request.quality:
            payload["quality"] = request.quality
        if has_refs and model.startswith("gpt-image"):
            # Preserve reference faces/colors as much as the model allows.
            payload["input_fidelity"] = "high"
        if not has_refs and model.startswith("dall-e"):
            payload["response_format"] = "b64_json"
        return payload

    def _finish_images(
        self,
        payload: dict,
        model: str,
        request: ImageRequest,
        warnings: list[str],
        client: httpx.Client,
    ) -> ImageResult:
        outputs: list[ImageOutput] = []
        for item in payload.get("data", []):
            if not isinstance(item, dict):
                continue
            if item.get("b64_json"):
                outputs.append(
                    ImageOutput(
                        data=base64.b64decode(item["b64_json"]),
                        mime_type="image/png",
                        revised_prompt=item.get("revised_prompt", "") or "",
                    )
                )
            elif item.get("url"):
                try:
                    download = client.get(item["url"], timeout=60.0)
                    download.raise_for_status()
                    outputs.append(
                        ImageOutput(
                            data=download.content,
                            mime_type=guess_image_mime(download.content),
                        )
                    )
                except Exception as exc:
                    warnings.append(f"Αποτυχία λήψης εικόνας URL: {exc}")
        if not outputs:
            raise ProviderError(
                f"{self.label}: η απάντηση δεν περιείχε εικόνες.",
                provider=self.name,
            )
        return ImageResult(
            images=outputs,
            provider=self.name,
            model=model,
            estimated_cost_usd=estimate_image_cost(
                self.name, model, len(outputs), request.quality
            ),
            warnings=warnings,
        )

    def _generate_single(
        self, request: ImageRequest, model: str, warnings: list[str]
    ) -> ImageResult:
        try:
            with self._client(timeout=240.0) as client:
                if request.references or request.source_image:
                    files, ref_warnings = self._load_reference_files(request)
                    warnings.extend(ref_warnings)
                    data = {
                        key: str(value)
                        for key, value in self._image_payload(
                            request, model, has_refs=True
                        ).items()
                    }
                    response = client.post(
                        "/images/edits", data=data, files=files
                    )
                else:
                    response = client.post(
                        "/images/generations",
                        json=self._image_payload(request, model, has_refs=False),
                    )
                self._raise(response)
                payload = response.json()
                return self._finish_images(payload, model, request, warnings, client)
        except ProviderError:
            raise
        except Exception as exc:
            raise wrap_request_error(exc, self.label, self.name) from exc

    def generate(self, request: ImageRequest) -> ImageResult:
        model = request.model or self.image_model
        warnings: list[str] = []
        if request.source_image or request.mask:
            raise ProviderError("Για πηγή/μάσκα χρησιμοποίησε τη λειτουργία Edit.", provider=self.name)
        if model.startswith("dall-e-3"):
            request = request.model_copy(
                update={
                    "size": self._dalle_size(request.size),
                    "quality": self._dalle_quality(request.quality),
                }
            )
        elif model.startswith("dall-e-2"):
            request = request.model_copy(update={"quality": None})
        validate_request(request, self.image_capabilities(model))
        if model.startswith("dall-e-3") and request.count > 1:
            outputs: list[ImageOutput] = []
            total_cost = 0.0
            requests = max(1, min(request.count, 4))
            warnings.append(
                f"Το DALL·E 3 παράγει μία εικόνα ανά κλήση· έγιναν {requests} κλήσεις."
            )
            for _ in range(requests):
                single = request.model_copy(update={"count": 1})
                result = self._generate_single(single, model, warnings)
                outputs.extend(result.images)
                total_cost += float(result.estimated_cost_usd or 0.0)
            return ImageResult(
                images=outputs,
                provider=self.name,
                model=model,
                estimated_cost_usd=round(total_cost, 4),
                warnings=warnings,
            )
        return self._generate_single(request, model, warnings)

    def edit(self, request: ImageRequest) -> ImageResult:
        model = request.model or self.image_model
        source = request.source_image or (request.references[0] if request.references else None)
        request = request.model_copy(update={"source_image": source})
        validate_request(request, self.image_capabilities(model), editing=True)
        return self._generate_single(request, model, [])
