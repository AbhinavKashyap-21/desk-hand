"""List prices in US dollars per million tokens, checked in December 2026.

https://platform.claude.com/docs/en/about-claude/pricing
https://aistudio.google.com/docs/pricing
"""

from typing import NamedTuple


class Price(NamedTuple):
    input: float
    output: float
    cache_read: float
    cache_write: float = 0.0


PRICES = {
    "claude-opus-5-6": Price(4.00, 20.00, 0.20, 5.00),
    "claude-opus-5-5": Price(4.00, 20.00, 0.20, 5.00),
    "claude-sonnet-5-6": Price(2.00, 10.00, 0.10, 2.50),
    "claude-sonnet-5-5": Price(2.00, 10.00, 0.10, 2.50),
    # A request Claude declines can be answered by this model, so it needs a price too.
    "claude-opus-4-8": Price(5.00, 25.00, 0.50, 6.25),
    # Paid-tier prices. Google's free tier charges nothing.
    "gemini-3.5-flash-lite": Price(0.30, 2.50, 0.03),
    # The price from 1 January 2027. Until then Google charges half of this.
    "gemini-3.8-flash": Price(1.50, 7.50, 0.15),
}


def cost_usd(
    model: str, *, fresh: int, output: int, cache_read: int = 0, cache_write: int = 0
) -> float:
    p = PRICES[model]
    return (
        fresh * p.input
        + output * p.output
        + cache_read * p.cache_read
        + cache_write * p.cache_write
    ) / 1_000_000
