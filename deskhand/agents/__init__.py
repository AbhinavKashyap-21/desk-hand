"""The agents share the same tools: Claude, Gemini, and a keyword baseline to compare them with."""

from typing import Protocol

from .. import config
from ..recorder import Recorder
from ..tools import Toolbox

NAMES = ("gemini", "claude", "baseline")


class Agent(Protocol):
    name: str
    model: str | None

    def work(self, ticket, tools: Toolbox, recorder: Recorder) -> str | None:
        """Work on the ticket until a proposal is accepted. Return why it stopped, if it was not."""


def missing(name: str) -> str | None:
    """What has to be set up before this agent can run, or None if it is ready."""
    if name == "claude" and not config.claude_configured():
        return "Claude needs an Anthropic login or API key. The README shows how."
    if name == "gemini" and not config.gemini_key():
        return "Gemini needs a GEMINI_API_KEY. The README shows how."
    return None


def make(name: str) -> Agent:
    if name == "claude":
        from .claude import ClaudeAgent

        return ClaudeAgent()
    if name == "gemini":
        from .gemini import GeminiAgent

        return GeminiAgent()
    if name == "baseline":
        from .baseline import BaselineAgent

        return BaselineAgent()
    raise ValueError(f"Unknown agent: {name}")
