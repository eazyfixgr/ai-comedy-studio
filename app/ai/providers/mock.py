"""Offline mock providers.

They produce real image/audio files so the whole studio UI works without API
keys: concept candidates, approvals and references can be exercised end to end.
"""

from __future__ import annotations

import hashlib
import io
import json
import math
import struct
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageChops

from app.ai.providers.base import ImageProvider, LLMProvider, SpeechProvider, VisionProvider
from app.ai.providers.pricing import estimate_tts_cost
from app.ai.providers.image_capabilities import image_capabilities
from app.ai.providers.image_validation import validate_request
from app.media.image_edits import load_rgba, png_bytes
from app.schemas.providers import (
    ImageOutput,
    ImageRequest,
    ImageResult,
    LLMRequest,
    LLMResult,
    ProviderCapabilities,
    SpeechRequest,
    SpeechResult,
    VisionRequest,
)

FONT_CANDIDATES = (
    "C:/Windows/Fonts/segoeui.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
)


def _font(size: int) -> ImageFont.ImageFont:
    for candidate in FONT_CANDIDATES:
        try:
            if Path(candidate).is_file():
                return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if draw.textlength(candidate, font=font) <= max_width or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _parse_size(size: str) -> tuple[int, int]:
    try:
        width, height = size.lower().split("x")
        return max(256, min(int(width), 1024)), max(256, min(int(height), 1024))
    except (ValueError, AttributeError):
        return 768, 768


def _mock_image(prompt: str, index: int, size: str, ref_count: int) -> bytes:
    width, height = _parse_size(size)
    seed = int(hashlib.sha256(f"{prompt}:{index}".encode("utf-8")).hexdigest()[:8], 16)
    hue_a = seed % 360
    hue_b = (hue_a + 130) % 360

    def hsl(h: float, s: float, light: float) -> tuple[int, int, int]:
        import colorsys

        r, g, b = colorsys.hls_to_rgb((h % 360) / 360.0, light, s)
        return int(r * 255), int(g * 255), int(b * 255)

    top = hsl(hue_a, 0.42, 0.20)
    bottom = hsl(hue_b, 0.50, 0.10)
    image = Image.new("RGB", (width, height), top)
    draw = ImageDraw.Draw(image)
    for y in range(height):
        ratio = y / max(1, height - 1)
        color = tuple(int(top[i] + (bottom[i] - top[i]) * ratio) for i in range(3))
        draw.line([(0, y), (width, y)], fill=color)

    accent = hsl((hue_a + 45) % 360, 0.85, 0.62)
    panel = (16, 18, 26)
    margin = int(min(width, height) * 0.08)
    draw.rounded_rectangle(
        [margin, margin, width - margin, height - margin],
        radius=int(min(width, height) * 0.04),
        fill=panel,
        outline=accent,
        width=3,
    )

    label_font = _font(max(16, int(height * 0.045)))
    title_font = _font(max(22, int(height * 0.055)))
    body_font = _font(max(14, int(height * 0.032)))

    draw.text((margin * 1.6, margin * 1.4), "MOCK PREVIEW", font=label_font, fill=accent)
    draw.text(
        (margin * 1.6, margin * 1.4 + label_font.size * 1.5),
        f"AI Comedy Studio · ιδέα #{index + 1}",
        font=body_font,
        fill=(180, 188, 205),
    )

    circle_center = (width // 2, int(height * 0.42))
    radius = int(min(width, height) * 0.13)
    draw.ellipse(
        [
            circle_center[0] - radius,
            circle_center[1] - radius,
            circle_center[0] + radius,
            circle_center[1] + radius,
        ],
        fill=hsl(hue_b, 0.55, 0.33),
        outline=accent,
        width=3,
    )
    draw.text(
        (circle_center[0], circle_center[1]),
        "AI",
        font=title_font,
        fill=(245, 246, 250),
        anchor="mm",
    )

    text_width = width - margin * 4
    lines = _wrap(draw, prompt.strip() or "Χωρίς οδηγία", body_font, text_width)[:7]
    y = int(height * 0.60)
    for line in lines:
        draw.text((margin * 2, y), line, font=body_font, fill=(226, 230, 240))
        y += int(body_font.size * 1.5)

    footer = f"offline mock · refs: {ref_count} · {width}x{height}"
    draw.rectangle(
        [margin, height - margin * 1.8, width - margin, height - margin],
        fill=(10, 11, 16),
    )
    draw.text(
        (margin * 1.6, height - margin * 1.65),
        footer,
        font=label_font,
        fill=(140, 148, 165),
    )

    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def _mock_wav(text: str) -> bytes:
    duration = max(0.8, min(8.0, len(text) * 0.055))
    sample_rate = 22050
    frames = int(duration * sample_rate)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        payload = bytearray()
        for i in range(frames):
            t = i / sample_rate
            env = min(1.0, t * 4) * min(1.0, max(0.0, (duration - t) * 4))
            wobble = 0.5 + 0.5 * math.sin(2 * math.pi * 4.2 * t)
            sample = 0.16 * env * (
                math.sin(2 * math.pi * 185 * t) + 0.4 * math.sin(2 * math.pi * 247 * t)
            )
            payload.extend(struct.pack("<h", int(sample * 32767 * wobble)))
        wav.writeframes(bytes(payload))
    return buffer.getvalue()


class MockImageProvider(ImageProvider):
    name = "mock"
    label = "Mock (offline)"

    def capabilities(self) -> ProviderCapabilities:
        return self.image_capabilities()

    def image_capabilities(self, model: str | None = None) -> ProviderCapabilities:
        return image_capabilities("mock", model or "mock-image-v1").model_copy(
            update={"name": self.name, "label": self.label}
        )

    def is_available(self) -> bool:
        return True

    def test_connection(self) -> str:
        return "Mock provider έτοιμος — δεν απαιτείται δίκτυο."

    def generate(self, request: ImageRequest) -> ImageResult:
        validate_request(request, self.image_capabilities(request.model))
        count = max(1, min(request.count, 8))
        images = [
            ImageOutput(
                data=_mock_image(
                    request.prompt, index, request.size, len(request.references)
                ),
                mime_type="image/png",
            )
            for index in range(count)
        ]
        return ImageResult(
            images=images,
            provider=self.name,
            model=request.model or "mock-image-v1",
            estimated_cost_usd=0.0,
            warnings=["Mock εικόνες — όχι πραγματικό AI αποτέλεσμα."],
        )

    def edit(self, request: ImageRequest) -> ImageResult:
        source = request.source_image or (request.references[0] if request.references else None)
        request = request.model_copy(update={"source_image": source})
        validate_request(request, self.image_capabilities(request.model), editing=True)
        original = load_rgba(source)
        seed = hashlib.sha256(request.prompt.encode()).digest()
        changed = Image.blend(original, Image.new("RGBA", original.size, (*seed[:3], 255)), 0.45)
        if request.mask:
            with Image.open(request.mask) as mask:
                selected = ImageChops.invert(mask.getchannel("A"))
            changed = Image.composite(changed, original, selected)
        return ImageResult(
            images=[ImageOutput(data=png_bytes(changed))], provider=self.name,
            model=request.model or "mock-image-v1", estimated_cost_usd=0.0,
            warnings=["Offline mock edit: χρωματική προσομοίωση, όχι πραγματική AI αλλαγή."],
        )


class MockLLMProvider(LLMProvider):
    name = "mock"
    label = "Mock (offline)"

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            name=self.name,
            label=self.label,
            supports_json_mode=True,
            notes="Επιστρέφει σταθερό demo JSON.",
        )

    def is_available(self) -> bool:
        return True

    def test_connection(self) -> str:
        return "Mock LLM έτοιμο — δεν απαιτείται δίκτυο."

    def generate_structured(self, request: LLMRequest) -> LLMResult:
        data = {
            "title": "Demo: Ο σκύλος με το καπέλο",
            "language": "el",
            "scenes": [
                {
                    "scene_number": 1,
                    "location": "Μπλε αυτοκίνητο",
                    "summary": "Ο Bob και η Anna συζητούν στην κίνηση.",
                    "shots": [
                        {
                            "shot_number": 1,
                            "camera_preset": "driver_closeup",
                            "duration_ms": 3500,
                            "image_instruction": "Ο Bob κοιτάζει ενοχλημένος την Anna.",
                            "dialogue": [
                                {
                                    "character": "Bob",
                                    "text": "Γιατί σταματήσαμε πάλι;",
                                    "emotion": "annoyed",
                                }
                            ],
                        }
                    ],
                }
            ],
            "note": "Mock απάντηση. Χρησιμοποίησε πραγματικό LLM provider για σενάρια.",
        }
        return LLMResult(
            text=json.dumps(data, ensure_ascii=False, indent=2),
            data=data,
            provider=self.name,
            model=request.model or "mock-llm",
            estimated_cost_usd=0.0,
        )


class MockVisionProvider(VisionProvider):
    name = "mock"
    label = "Mock (offline)"

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            name=self.name,
            label=self.label,
            supports_vision=True,
            notes="Ψευδείς βαθμολογίες για δοκιμή του UI.",
        )

    def is_available(self) -> bool:
        return True

    def test_connection(self) -> str:
        return "Mock vision έτοιμο — δεν απαιτείται δίκτυο."

    def analyze(self, request: VisionRequest) -> LLMResult:
        data = {
            "verdict": "needs_review",
            "overall_score": 0.88,
            "checks": {
                "character_identity": 0.94,
                "colors": 0.90,
                "props_and_layout": 0.78,
                "composition": 0.88,
            },
            "issues": [
                "Mock αποτέλεσμα: απαιτείται πραγματικό vision μοντέλο για έγκυρο έλεγχο."
            ],
            "summary": "Τοπική προσομοίωση consistency report.",
            "extra_characters": [],
            "missing_characters": [],
        }
        return LLMResult(
            text=json.dumps(data, ensure_ascii=False),
            data=data,
            provider=self.name,
            model=request.model or "mock-vision",
            estimated_cost_usd=0.0,
        )


class MockSpeechProvider(SpeechProvider):
    name = "mock"
    label = "Mock (offline)"

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            name=self.name,
            label=self.label,
            supports_speech=True,
            notes="Παράγει απλό ηχητικό σήμα WAV, όχι ομιλία.",
        )

    def is_available(self) -> bool:
        return True

    def test_connection(self) -> str:
        return "Mock TTS έτοιμο — δεν απαιτείται δίκτυο."

    def synthesize(self, request: SpeechRequest) -> SpeechResult:
        data = _mock_wav(request.text)
        duration = max(0.8, min(8.0, len(request.text) * 0.055))
        return SpeechResult(
            data=data,
            mime_type="audio/wav",
            provider=self.name,
            model=request.model or "mock-tts",
            estimated_cost_usd=estimate_tts_cost(len(request.text)),
            duration_seconds=duration,
        )
