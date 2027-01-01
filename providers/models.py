"""Canonical model catalog used by providers, routing, and fallback."""

# Providers retire models regularly; README.md links to their schedules. The first
# model of each provider is its default, also used when another provider fails.
PROVIDER_MODELS = {
    "groq": ("openai/gpt-oss-120b", "openai/gpt-oss-20b"),
    "gemini": (
        "gemini-3.6-flash",
        "gemini-flash-latest", "gemini-flash-lite-latest", "gemini-pro-latest",
        "gemini-3-flash-preview", "gemini-3.1-pro-preview",
        "gemini-3.1-pro-preview-customtools",
        "gemini-3.1-flash-lite", "gemini-3.5-flash", "gemini-3.5-flash-lite",
        "gemma-4-26b-a4b-it", "gemma-4-31b-it",
    ),
    "openai": ("gpt-6.2-sol", "gpt-6.3-astra", "gpt-6.1-terra", "gpt-6-luna"),
    "anthropic": ("claude-opus-5-6", "claude-sonnet-5-6", "claude-haiku-5-5"),
}
DEFAULT_MODELS = {provider: models[0] for provider, models in PROVIDER_MODELS.items()}
