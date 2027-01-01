# providers/groq.py

from providers.openai import OpenAIProvider


class GroqProvider(OpenAIProvider):
    """Groq speaks the OpenAI protocol."""

    label = "Groq"
    base_url = "https://api.groq.com/openai/v1"
    accepts_temperature = True

    @property
    def name(self) -> str:
        return "groq"
