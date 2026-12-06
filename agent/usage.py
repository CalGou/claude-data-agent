"""Token counting and cost estimates. Prices are USD per million tokens (MTok), from
https://platform.claude.com/docs/en/about-claude/pricing (checked Dec 2026). Update them if prices change."""
from dataclasses import dataclass

PRICES_PER_MTOK = {
    # model: (input, output)
    "claude-haiku-4-5": (1.00, 5.00),
    "claude-haiku-5-5": (0.10, 0.50),  # rate for prompts up to 100k tokens; this agent's prompts are far smaller
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
}

@dataclass
class Usage:
    """Running total of tokens across every API call made while answering one question."""
    input_tokens: int = 0
    output_tokens: int = 0
    api_calls: int = 0

    def add(self, response_usage) -> None:
        # Fake responses in tests may have no usage, so treat a missing one as zero.
        self.api_calls += 1
        if response_usage is not None:
            self.input_tokens += response_usage.input_tokens
            self.output_tokens += response_usage.output_tokens

    def cost(self, model: str) -> float | None:
        """Estimated cost in USD, or None if the model isn't in the price table."""
        if model not in PRICES_PER_MTOK:
            return None
        input_price, output_price = PRICES_PER_MTOK[model]
        return (self.input_tokens * input_price + self.output_tokens * output_price) / 1_000_000

    def summary(self, model: str) -> str:
        cost = self.cost(model)
        cost_text = f"${cost:.5f}" if cost is not None else "unknown (model not in price table)"
        return (f"{self.api_calls} API calls, {self.input_tokens} input + {self.output_tokens} output tokens, "
                f"est. cost {cost_text}")