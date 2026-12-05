"""Conservative image model capabilities implemented by our adapters."""

from app.schemas.providers import ProviderCapabilities


def image_capabilities(provider: str, model: str) -> ProviderCapabilities:
    base = dict(name=provider, label={"openai": "OpenAI", "gemini": "Google Gemini", "mock": "Mock (offline)"}[provider])
    if provider == "mock":
        return ProviderCapabilities(
            **base, supports_image_generation=True, supports_edits=True,
            supports_references=True, supports_masks=True, max_references=8,
            image_sizes=["512x512", "768x768", "1024x1024"],
            image_qualities=["auto", "low", "medium", "high"],
            notes="Offline προσομοίωση. Το masked edit αλλάζει μόνο τα επιλεγμένα pixels, χωρίς πραγματικό AI.",
        )
    if provider == "openai" and model in ("gpt-image-1", "gpt-image-1.5"):
        return ProviderCapabilities(
            **base, supports_image_generation=True, supports_edits=True,
            supports_references=True, supports_masks=True, max_references=8,
            supports_vision=True, supports_json_mode=True,
            image_sizes=["1024x1024", "1024x1536", "1536x1024"],
            image_qualities=["auto", "low", "medium", "high"],
            notes="Το όριο references περιλαμβάνει την εικόνα-πηγή. Η μάσκα κατευθύνει το edit, χωρίς εγγύηση τέλειας διατήρησης.",
        )
    if provider == "openai" and model in ("dall-e-2", "dall-e-3"):
        return ProviderCapabilities(
            **base, supports_image_generation=True,
            image_sizes=["1024x1024", "1024x1792", "1792x1024"] if model == "dall-e-3"
            else ["256x256", "512x512", "1024x1024"],
            image_qualities=["standard", "hd"] if model == "dall-e-3" else [],
            notes="Το συγκεκριμένο adapter χρησιμοποιεί DALL·E μόνο για παραγωγή χωρίς references/mask.",
        )
    if provider == "gemini" and model in ("gemini-2.5-flash-image", "gemini-2.5-flash-image-preview"):
        return ProviderCapabilities(
            **base, supports_image_generation=True, supports_edits=True,
            supports_references=True, max_references=6,
            supports_vision=True, supports_json_mode=True,
            image_sizes=["1024x1024", "1024x1536", "1536x1024"], size_behavior="aspect_hint",
            notes="Image-guided edit, χωρίς mask. Το μέγεθος λειτουργεί ως οδηγία σύνθεσης· οι διαστάσεις εξόδου μπορεί να διαφέρουν.",
        )
    return ProviderCapabilities(
        **base, notes=f"Δεν έχουν δηλωθεί δυνατότητες εικόνας για το μοντέλο {model}. Διάλεξε υποστηριζόμενο image model στις Ρυθμίσεις.",
    )
