"""Token prices in US dollars per million, checked December 2026.

https://platform.claude.com/docs/en/about-claude/pricing
"""

from typing import NamedTuple


class Price(NamedTuple):
    input: float
    output: float
    cache_read: float
    cache_write: float


PRICES = {
    "claude-opus-5-6": Price(4.00, 20.00, 0.20, 5.00),
    "claude-opus-5-5": Price(4.00, 20.00, 0.20, 5.00),
    "claude-sonnet-5-6": Price(2.00, 10.00, 0.10, 2.50),
    "claude-sonnet-5-5": Price(2.00, 10.00, 0.10, 2.50),
    # A declined request can be answered by this model, so it needs a price too.
    "claude-opus-4-8": Price(5.00, 25.00, 0.50, 6.25),
}


def cost_usd(model: str, usage) -> float:
    """Price one response. If a fallback model answered, the whole call uses its price."""
    p = PRICES[model]
    return (
        usage.input_tokens * p.input
        + usage.output_tokens * p.output
        + (usage.cache_read_input_tokens or 0) * p.cache_read
        + (usage.cache_creation_input_tokens or 0) * p.cache_write
    ) / 1_000_000
