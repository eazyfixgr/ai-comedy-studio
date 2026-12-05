"""One redaction policy for diagnostics, logging and persisted job data."""

from __future__ import annotations

import re
import threading
from collections.abc import Mapping

REDACTED = "[REDACTED]"
_secrets: set[str] = set()
_lock = threading.RLock()
_secret_names = {
    "apikey", "authorization", "password", "secret", "accesstoken",
    "refreshtoken", "token", "xiapikey", "xgoogapikey", "credential",
}
_assignments = re.compile(
    r"(?i)((?:api[_ -]?key|xi-api-key|x-goog-api-key|access[_ -]?token|"
    r"refresh[_ -]?token|authorization|password|secret|[?&]key)"
    r"[\"']?\s*[:=]\s*[\"']?)(?!\[REDACTED\])([^\s\"',;&}\]]+)"
)
_bearer = re.compile(r"(?i)(\bBearer\s+)[A-Za-z0-9._~+/-]+=*")
_key_formats = re.compile(r"\b(?:sk-[A-Za-z0-9_-]{8,}|AIza[A-Za-z0-9_-]{12,})")


def register_secret(value: str | None) -> None:
    # Keep deleted/rotated keys redacted in old tracebacks for this process too.
    if value and value.strip():
        with _lock:
            _secrets.add(value.strip())


def redact(text: object) -> str:
    value = str(text)
    with _lock:
        known = sorted(_secrets, key=len, reverse=True)
    for secret in known:
        value = value.replace(secret, REDACTED)
    value = _bearer.sub(lambda match: match[1] + REDACTED, value)
    value = _assignments.sub(lambda match: match[1] + REDACTED, value)
    return _key_formats.sub(REDACTED, value)


def sanitize_data(value):
    """Return JSON-safe data; never persist credential fields or raw exceptions."""
    if isinstance(value, Mapping):
        result = {}
        for key, item in value.items():
            name = re.sub(r"[^a-z]", "", str(key).lower())
            result[redact(key)] = REDACTED if name in _secret_names else sanitize_data(item)
        return result
    if isinstance(value, (tuple, list)):
        return [sanitize_data(item) for item in value]
    if isinstance(value, str):
        return redact(value)
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return redact(value)
