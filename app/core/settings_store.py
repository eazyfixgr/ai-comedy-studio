"""Non-secret application settings persisted as JSON.

API keys never live here; they are stored in the Windows Credential Manager via
the secrets module.
"""

from __future__ import annotations

import copy
import json
import os
import tempfile
import threading
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import DEFAULT_SETTINGS


def _deep_merge(base: dict, override: dict) -> dict:
    merged = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


class SettingsStore:
    """Thread-safe JSON settings store with atomic writes."""

    def __init__(self, path: Path, defaults: dict | None = None):
        self.path = Path(path)
        self._defaults = copy.deepcopy(defaults or DEFAULT_SETTINGS)
        self._lock = threading.RLock()
        self._data = copy.deepcopy(self._defaults)
        self.load_error: Exception | None = None
        self.recovery_copy: Path | None = None
        self.load()

    def load(self) -> None:
        with self._lock:
            if not self.path.is_file():
                return
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                if not isinstance(raw, dict):
                    raise ValueError("Το αρχείο ρυθμίσεων πρέπει να περιέχει JSON object.")
                self._data = _deep_merge(self._defaults, raw)
            except (OSError, ValueError) as exc:
                self.load_error = exc
                self._data = copy.deepcopy(self._defaults)

    def save(self) -> None:
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            if self.load_error is not None and self.recovery_copy is None and self.path.exists():
                stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
                recovery_copy = self.path.with_name(f"settings-invalid-{stamp}.json")
                shutil.copy2(self.path, recovery_copy)
                self.recovery_copy = recovery_copy
            payload = json.dumps(self._data, indent=2, ensure_ascii=False)
            fd, tmp_name = tempfile.mkstemp(
                prefix="settings-", suffix=".tmp", dir=str(self.path.parent)
            )
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    handle.write(payload)
                os.replace(tmp_name, self.path)
            finally:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)

    def get(self, dotted_key: str, default: Any = None) -> Any:
        with self._lock:
            node: Any = self._data
            for part in dotted_key.split("."):
                if not isinstance(node, dict) or part not in node:
                    return default
                node = node[part]
            return copy.deepcopy(node)

    def set(self, dotted_key: str, value: Any, save: bool = True) -> None:
        with self._lock:
            parts = dotted_key.split(".")
            node = self._data
            for part in parts[:-1]:
                child = node.get(part)
                if not isinstance(child, dict):
                    child = {}
                    node[part] = child
                node = child
            node[parts[-1]] = copy.deepcopy(value)
            if save:
                self.save()

    def snapshot(self) -> dict:
        with self._lock:
            return copy.deepcopy(self._data)

    def workspace_dir(self) -> Path | None:
        raw = self.get("workspace_dir")
        return Path(raw) if raw else None
