from __future__ import annotations

from app.core.secrets import InMemoryBackend, SecretStore
from app.core.settings_store import SettingsStore


def test_secret_store_roundtrip():
    store = SecretStore(InMemoryBackend())
    assert store.get_api_key("openai") is None
    store.set_api_key("openai", "  sk-test  ")
    assert store.has_api_key("openai")
    assert store.get_api_key("openai") == "sk-test"
    store.delete_api_key("openai")
    assert not store.has_api_key("openai")


def test_settings_store_merges_defaults_and_persists(tmp_path):
    path = tmp_path / "settings.json"
    store = SettingsStore(path)
    assert store.get("budget.daily_usd") == 5.0
    store.set("budget.daily_usd", 12.5)
    store.set("providers.image.default", "openai")
    reloaded = SettingsStore(path)
    assert reloaded.get("budget.daily_usd") == 12.5
    assert reloaded.get("providers.image.default") == "openai"
    # Unknown keys keep their defaults after merging
    assert reloaded.get("budget.monthly_usd") == 50.0


def test_corrupt_settings_file_falls_back_to_defaults(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("{not valid json", encoding="utf-8")
    store = SettingsStore(path)
    assert store.get("budget.daily_usd") == 5.0
    assert store.load_error is not None
    store.save()
    assert store.recovery_copy.read_text(encoding="utf-8") == "{not valid json"
