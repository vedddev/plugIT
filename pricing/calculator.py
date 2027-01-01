# pricing/calculator.py

from dataclasses import dataclass


@dataclass
class ModelPricing:
    input_per_million: float
    output_per_million: float
    # Some models charge more for the whole request once the prompt is this long.
    long_prompt: int | None = None
    long_input_per_million: float = 0.0
    long_output_per_million: float = 0.0


class PricingCalculator:
    """Estimates cost from published prices, checked on 2027-01-01.

    Gemini has no prices here yet, so its requests are recorded as free.
    """

    PRICING = {

        "groq": {
            "openai/gpt-oss-120b": ModelPricing(0.33, 0.71),
            "openai/gpt-oss-20b": ModelPricing(0.17, 0.36),
        },

        "openai": {
            "gpt-6.2-sol": ModelPricing(2.00, 10.00, 272_000, 4.00, 15.00),
            "gpt-6.3-astra": ModelPricing(8.00, 40.00, 272_000, 16.00, 60.00),
            "gpt-6.1-terra": ModelPricing(1.00, 5.00, 272_000, 2.00, 7.50),
            "gpt-6-luna": ModelPricing(0.10, 0.50, 272_000, 0.20, 0.75),
        },

        "anthropic": {
            "claude-opus-5-6": ModelPricing(4.00, 20.00),
            "claude-sonnet-5-6": ModelPricing(2.00, 10.00),
            "claude-haiku-5-5": ModelPricing(0.10, 0.50, 100_000, 0.50, 2.50),
        },

    }

    def calculate(
        self,
        provider: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
    ) -> float:

        provider = provider.lower()

        if provider not in self.PRICING:
            return 0.0

        if model not in self.PRICING[provider]:
            return 0.0

        pricing = self.PRICING[provider][model]

        long = pricing.long_prompt is not None and input_tokens > pricing.long_prompt

        input_cost = (
            input_tokens / 1_000_000
        ) * (pricing.long_input_per_million if long else pricing.input_per_million)

        output_cost = (
            output_tokens / 1_000_000
        ) * (pricing.long_output_per_million if long else pricing.output_per_million)

        return round(input_cost + output_cost, 8)