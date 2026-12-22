"""Two agents that share the same tools: Claude, and a keyword baseline to compare it with."""

from typing import Protocol

from ..recorder import Recorder
from ..tools import Toolbox


class Agent(Protocol):
    name: str
    model: str | None

    def work(self, ticket, tools: Toolbox, recorder: Recorder) -> str | None:
        """Work on the ticket until a proposal is accepted. Return why it stopped, if it was not."""


def make(name: str) -> Agent:
    if name == "claude":
        from .claude import ClaudeAgent

        return ClaudeAgent()
    if name == "baseline":
        from .baseline import BaselineAgent

        return BaselineAgent()
    raise ValueError(f"Unknown agent: {name}")
