"""Preflight checks shared by provider adapters; unsupported masks never disappear."""

from pathlib import Path

from PIL import Image

from app.ai.providers.base import ProviderError
from app.media.image_edits import validate_mask


def validate_request(request, capabilities, *, editing=False):
    def fail(message):
        raise ProviderError(message, provider=capabilities.name)

    if not capabilities.supports_image_generation:
        fail(capabilities.notes)
    if editing and not capabilities.supports_edits:
        fail("Το επιλεγμένο μοντέλο δεν υποστηρίζει επεξεργασία εικόνας.")
    if not request.prompt.strip():
        fail("Γράψε μια οδηγία παραγωγής ή επεξεργασίας.")
    if capabilities.image_sizes and request.size not in capabilities.image_sizes:
        fail("Μη υποστηριζόμενο μέγεθος για το επιλεγμένο μοντέλο.")
    if request.quality is not None and request.quality not in capabilities.image_qualities:
        fail("Μη υποστηριζόμενη ποιότητα για το επιλεγμένο μοντέλο.")
    source = request.source_image
    if editing and source is None:
        fail("Το edit χρειάζεται ξεχωριστή εικόνα-πηγή.")
    paths = ([source] if source else []) + list(request.references)
    unique = list(dict.fromkeys(Path(path) for path in paths))
    if unique and not capabilities.supports_references:
        fail("Το επιλεγμένο μοντέλο δεν δέχεται εικόνες αναφοράς.")
    if len(unique) > capabilities.max_references:
        fail(f"Το μοντέλο δέχεται έως {capabilities.max_references} εικόνες, μαζί με την πηγή.")
    for path in unique:
        if not path.is_file():
            fail(f"Λείπει η εικόνα εισόδου: {path.name}")
    if request.mask:
        if not editing or not capabilities.supports_masks:
            fail("Το μοντέλο δεν υποστηρίζει αυτή τη μάσκα. Απαιτείται ρητή επιλογή edit χωρίς μάσκα.")
        with Image.open(source) as image:
            expected_size = image.size
        validate_mask(Path(request.mask).read_bytes(), expected_size)
    return unique
