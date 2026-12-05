"""Shared HTTP helpers for provider adapters."""

from __future__ import annotations

import json
import mimetypes
from pathlib import Path

import httpx

from app.ai.providers.base import ProviderError
from app.core.redaction import redact

RETRYABLE_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}


def mime_for_path(path: Path) -> str:
    guessed, _ = mimetypes.guess_type(path.name)
    return guessed or "application/octet-stream"


def extract_error_message(response: httpx.Response) -> str:
    try:
        payload = response.json()
    except (ValueError, json.JSONDecodeError):
        return response.text[:400]
    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, dict) and error.get("message"):
            return str(error["message"])
        if isinstance(error, str):
            return error
        detail = payload.get("detail")
        if isinstance(detail, str):
            return detail
        if isinstance(detail, list) and detail:
            first = detail[0]
            if isinstance(first, dict) and first.get("msg"):
                return str(first["msg"])
        if payload.get("message"):
            return str(payload["message"])
    return response.text[:400]


def raise_for_provider(response: httpx.Response, provider_label: str, provider: str) -> None:
    if response.is_success:
        return
    message = extract_error_message(response)
    raise ProviderError(
        f"{provider_label}: {message}",
        provider=provider,
        retryable=response.status_code in RETRYABLE_STATUS,
        status_code=response.status_code,
        technical_details=redact(f"HTTP {response.status_code}\nResponse body:\n{response.text}"),
        request_id=getattr(response, "headers", {}).get("x-request-id", ""),
    )


def wrap_request_error(exc: Exception, provider_label: str, provider: str) -> ProviderError:
    if isinstance(exc, ProviderError):
        return exc
    retryable = isinstance(exc, (httpx.TimeoutException, httpx.TransportError))
    return ProviderError(
        f"{provider_label}: {type(exc).__name__}: {exc}",
        provider=provider,
        retryable=retryable,
    )


def strip_code_fence(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return cleaned
