"""Rough cost estimators.

Prices change frequently and some endpoints cannot be priced without the
provider's response. Everything here is explicitly an estimate; the UI labels
it as such. Real charges are recorded when a provider returns usage data.
"""

from __future__ import annotations

IMAGE_COST_USD: dict[str, dict[str, float]] = {
    "openai:gpt-image-1": {"low": 0.011, "medium": 0.042, "high": 0.167},
    "openai:dall-e-3": {"standard": 0.040, "hd": 0.080},
    "gemini:gemini-2.5-flash-image": {"default": 0.039},
}

# USD per 1M tokens (rough, for UI estimates only)
TEXT_COST_USD_PER_MTOK: dict[str, tuple[float, float]] = {
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "gemini-2.0-flash": (0.10, 0.40),
    "gemini-2.5-flash": (0.30, 2.50),
}

TTS_COST_USD_PER_CHAR = 0.0002


def estimate_image_cost(
    provider: str, model: str, count: int = 1, quality: str | None = None
) -> float | None:
    table = IMAGE_COST_USD.get(f"{provider}:{model}")
    if not table:
        return None
    key = (quality or ("default" if "default" in table else next(iter(table)))).lower()
    unit = table.get(key, table.get("medium", table.get("default")))
    if unit is None:
        return None
    return round(unit * max(1, count), 4)


def estimate_text_cost(
    model: str, input_tokens: int | None = None, output_tokens: int | None = None
) -> float | None:
    rates = TEXT_COST_USD_PER_MTOK.get(model)
    if not rates or input_tokens is None or output_tokens is None:
        return None
    return round(
        (input_tokens / 1_000_000) * rates[0]
        + (output_tokens / 1_000_000) * rates[1],
        6,
    )


def estimate_tts_cost(characters: int) -> float:
    return round(max(0, characters) * TTS_COST_USD_PER_CHAR, 6)
