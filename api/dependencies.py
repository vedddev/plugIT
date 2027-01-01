import os

from dotenv import load_dotenv

from api.gateway import SmartLLM

from providers.registry import ProviderRegistry
from providers.anthropic import AnthropicProvider
from providers.groq import GroqProvider
from providers.gemini import GeminiProvider
from providers.openai import OpenAIProvider
from analytics.usage import UsageTracker

load_dotenv()

# In the order they are tried when another provider fails.
PROVIDERS = (
    ("GROQ_API_KEY", GroqProvider),
    ("OPENAI_API_KEY", OpenAIProvider),
    ("GEMINI_API_KEY", GeminiProvider),
    ("ANTHROPIC_API_KEY", AnthropicProvider),
)


def build_registry() -> ProviderRegistry:
    """Register every provider that has an API key."""
    registry = ProviderRegistry()
    for variable, provider_class in PROVIDERS:
        api_key = os.getenv(variable)
        if api_key:
            registry.register(provider_class(api_key=api_key))
    return registry


registry = build_registry()
gateway = SmartLLM(registry)
usage_tracker = UsageTracker()
