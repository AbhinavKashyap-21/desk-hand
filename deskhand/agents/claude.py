"""Claude, through the Anthropic Messages API."""

import json
import time

import anthropic

from .. import config
from ..models import Proposal
from ..pricing import cost_usd
from ..recorder import Recorder
from ..tools import PROPOSE, PROPOSE_DESCRIPTION, READ_TOOLS
from .loop import SYSTEM, Call, LoopAgent, Turn


def _tool_definitions() -> list[dict]:
    propose = {
        "name": PROPOSE,
        "description": PROPOSE_DESCRIPTION,
        "input_schema": anthropic.transform_schema(Proposal),
    }
    return [{**t, "strict": True} for t in [*READ_TOOLS, propose]]


class ClaudeAgent(LoopAgent):
    name = "claude"

    def __init__(self, client: anthropic.Anthropic | None = None, model: str = config.MODEL):
        super().__init__(model)
        self.client = client or anthropic.Anthropic()
        self.tools = _tool_definitions()

    def ask(self, messages: list, recorder: Recorder) -> Turn:
        started = time.perf_counter()
        response = self.client.beta.messages.create(
            model=self.model,
            max_tokens=16000,
            system=SYSTEM,
            tools=self.tools,
            messages=messages,
            output_config={"effort": config.EFFORT},
            cache_control={"type": "ephemeral"},
            # If a safety classifier declines the request, let another model answer it.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        self._record(recorder, response, started)

        if response.stop_reason == "refusal":
            return Turn(None, stopped="The model declined to work on this ticket.")
        if response.stop_reason == "schema_enforcement_failed":
            return Turn(None, unusable=True)
        if response.stop_reason not in ("tool_use", "end_turn"):
            return Turn(None, stopped=f"The model stopped early ({response.stop_reason}).")

        # Tool calls only count when the model stopped in order to make them.
        blocks = response.content if response.stop_reason == "tool_use" else []
        calls = [Call(b.id, b.name, b.input) for b in blocks if b.type == "tool_use"]
        return Turn({"role": "assistant", "content": response.content}, calls)

    def user_message(self, text: str) -> dict:
        return {"role": "user", "content": text}

    def results_message(self, results: list[tuple[Call, dict, bool]]) -> dict:
        return {
            "role": "user",
            "content": [
                {
                    "type": "tool_result",
                    "tool_use_id": call.id,
                    "content": json.dumps(result, default=str, ensure_ascii=False),
                    "is_error": not ok,
                }
                for call, result, ok in results
            ],
        }

    def _record(self, recorder: Recorder, response, started: float) -> None:
        usage = response.usage
        cached = usage.cache_read_input_tokens or 0
        written = usage.cache_creation_input_tokens or 0
        recorder.step(
            "model",
            response.model,
            started=started,
            output={
                "stop_reason": response.stop_reason,
                "text": "".join(b.text for b in response.content if b.type == "text"),
                "calls": [b.name for b in response.content if b.type == "tool_use"],
                "cached_tokens": cached,
            },
            ok=response.stop_reason in ("tool_use", "end_turn"),
            input_tokens=usage.input_tokens + cached + written,
            output_tokens=usage.output_tokens,
            # If a fallback model answered, the whole call is priced as that model.
            cost_usd=cost_usd(
                response.model,
                fresh=usage.input_tokens,
                output=usage.output_tokens,
                cache_read=cached,
                cache_write=written,
            ),
        )
