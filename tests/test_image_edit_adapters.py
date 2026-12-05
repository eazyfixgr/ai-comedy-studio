import base64

import pytest
from PIL import Image

from app.ai.providers.base import ProviderError
from app.ai.providers.gemini_provider import GeminiProvider
from app.ai.providers.openai_provider import OpenAIProvider
from app.schemas.providers import ImageRequest
from tests.test_provider_adapters import FakeClient, FakeResponse


def inputs(tmp_path):
    source = tmp_path / "source.png"
    other = tmp_path / "other.png"
    mask = tmp_path / "mask.png"
    Image.new("RGBA", (64, 48), "blue").save(source)
    Image.new("RGB", (32, 32), "red").save(other)
    image = Image.new("RGBA", (64, 48), (0, 0, 0, 255))
    image.putpixel((20, 20), (0, 0, 0, 0))
    image.save(mask)
    return source, other, mask


def test_openai_edit_sends_source_first_and_mask_without_duplicates(tmp_path, monkeypatch):
    import app.ai.providers.openai_provider as module

    source, other, mask = inputs(tmp_path)
    response = FakeResponse({"data": [{"b64_json": base64.b64encode(source.read_bytes()).decode()}]})
    client = FakeClient([response])
    monkeypatch.setattr(module.httpx, "Client", lambda **_kwargs: client)
    provider = OpenAIProvider("fake-key")
    provider.edit(ImageRequest(prompt="Only expression", source_image=source,
                               references=[source, other], mask=mask))
    _, url, kwargs = client.calls[0]
    assert url == "/images/edits"
    files = kwargs["files"]
    assert [name for name, _ in files] == ["image[]", "image[]", "mask"]
    assert files[0][1][1] == source.read_bytes()
    assert files[2][1][1] == mask.read_bytes()
    assert kwargs["data"]["input_fidelity"] == "high"


def test_model_specific_capabilities_and_unsupported_mask_do_not_call_network(tmp_path, monkeypatch):
    import app.ai.providers.gemini_provider as module

    source, _other, mask = inputs(tmp_path)
    monkeypatch.setattr(module.httpx, "Client", lambda **_kwargs: pytest.fail("Unexpected HTTP call"))
    assert OpenAIProvider(None, image_model="gpt-image-1").image_capabilities().supports_masks
    assert not OpenAIProvider(None, image_model="dall-e-3").image_capabilities().supports_edits
    assert not OpenAIProvider(None, image_model="unknown-model").image_capabilities().supports_image_generation
    with pytest.raises(ProviderError, match="μάσκα"):
        GeminiProvider("fake").edit(ImageRequest(prompt="edit", source_image=source, mask=mask))
    with pytest.raises(ProviderError, match="επεξεργασία"):
        OpenAIProvider("fake", image_model="dall-e-3").edit(ImageRequest(prompt="edit", source_image=source))


def test_adapter_rejects_wrong_mask_dimensions_before_http(tmp_path, monkeypatch):
    import app.ai.providers.openai_provider as module

    source, _other, mask = inputs(tmp_path)
    Image.new("RGBA", (10, 10), (0, 0, 0, 0)).save(mask)
    monkeypatch.setattr(module.httpx, "Client", lambda **_kwargs: pytest.fail("Unexpected HTTP call"))
    with pytest.raises(ValueError, match="διαστάσεις"):
        OpenAIProvider("fake").edit(ImageRequest(prompt="edit", source_image=source, mask=mask))
