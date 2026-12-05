"""API key storage backed by the OS credential vault (Windows Credential Manager).

Keys are never written to the project database or JSON settings. If the
keyring backend is unavailable the operations raise SecretStoreError with a
clear message instead of silently storing secrets in plain text.
"""

from __future__ import annotations

from typing import Protocol

from app.core.redaction import register_secret
from app.logging_setup import get_logger

log = get_logger("secrets")

SERVICE_NAME = "ai-comedy-studio"
KNOWN_PROVIDERS = ("openai", "gemini", "elevenlabs")


class SecretStoreError(RuntimeError):
    pass


class SecretBackend(Protocol):
    def get(self, name: str) -> str | None: ...
    def set(self, name: str, value: str) -> None: ...
    def delete(self, name: str) -> None: ...


class KeyringBackend:
    def __init__(self, service: str = SERVICE_NAME):
        self.service = service
        try:
            import keyring  # noqa: F401

            self._keyring = keyring
            backend = keyring.get_keyring()
            self.backend_name = type(backend).__name__
        except Exception as exc:  # pragma: no cover - platform dependent
            raise SecretStoreError(
                "Το keyring δεν είναι διαθέσιμο. Εγκατέστησε το πακέτο 'keyring'."
            ) from exc

    def get(self, name: str) -> str | None:
        try:
            return self._keyring.get_password(self.service, name)
        except Exception as exc:
            raise SecretStoreError(f"Αποτυχία ανάκτησης κλειδιού: {exc}") from exc

    def set(self, name: str, value: str) -> None:
        try:
            self._keyring.set_password(self.service, name, value)
        except Exception as exc:
            raise SecretStoreError(f"Αποτυχία αποθήκευσης κλειδιού: {exc}") from exc

    def delete(self, name: str) -> None:
        try:
            self._keyring.delete_password(self.service, name)
        except Exception as exc:
            if isinstance(exc, self._keyring.errors.PasswordDeleteError) and self.get(name) is None:
                return
            raise SecretStoreError(f"Αποτυχία διαγραφής κλειδιού: {exc}") from exc


class InMemoryBackend:
    """Used by tests."""

    def __init__(self, initial: dict[str, str] | None = None):
        self._data = dict(initial or {})
        self.backend_name = "InMemory"

    def get(self, name: str) -> str | None:
        return self._data.get(name)

    def set(self, name: str, value: str) -> None:
        self._data[name] = value

    def delete(self, name: str) -> None:
        self._data.pop(name, None)


class SecretStore:
    def __init__(self, backend: SecretBackend | None = None):
        self._backend = backend or KeyringBackend()
        self._cache: dict[str, str | None] = {}

    @property
    def backend_name(self) -> str:
        return getattr(self._backend, "backend_name", "unknown")

    def get_api_key(self, provider: str) -> str | None:
        provider = provider.lower()
        if provider in self._cache:
            return self._cache[provider]
        key = self._backend.get(provider)
        key = key.strip() if key else None
        register_secret(key)
        self._cache[provider] = key or None
        return key or None

    def set_api_key(self, provider: str, api_key: str) -> None:
        provider = provider.lower()
        value = api_key.strip()
        register_secret(value)
        if not value:
            self.delete_api_key(provider)
            return
        self._backend.set(provider, value)
        self._cache[provider] = value

    def delete_api_key(self, provider: str) -> None:
        provider = provider.lower()
        self._backend.delete(provider)
        self._cache[provider] = None

    def has_api_key(self, provider: str) -> bool:
        try:
            return bool(self.get_api_key(provider))
        except SecretStoreError:
            return False

    def availability(self) -> dict[str, bool]:
        return {p: self.has_api_key(p) for p in KNOWN_PROVIDERS}
