"""Gemini, through the Google Gen AI SDK."""

import json
import threading
import time

from google import genai
from google.genai import types

from .. import config
from ..models import Proposal
from ..pricing import cost_usd
from ..recorder import Recorder
from ..tools import PROPOSE, PROPOSE_DESCRIPTION, READ_TOOLS
from .loop import SYSTEM, Call, LoopAgent, Turn

_GARBLED = {"MALFORMED_FUNCTION_CALL", "UNEXPECTED_TOOL_CALL", "MALFORMED_RESPONSE"}


class Pacer:
    """Spaces requests out so that all threads together stay under a per-minute limit."""

    def __init__(self, per_minute: int):
        self.gap = 60 / per_minute if per_minute else 0
        self._next = 0.0
        self._lock = threading.Lock()

    def wait(self) -> None:
        with self._lock:
            now = time.monotonic()
            turn = max(now, self._next)
            self._next = turn + self.gap
        time.sleep(turn - now)


_pacer = Pacer(config.GEMINI_RPM)


def plain_schema(schema: dict) -> dict:
    """Put referenced definitions in place, and drop keywords that only matter to Pydantic."""
    definitions = schema.get("$defs", {})

    def walk(node):
        if isinstance(node, list):
            return [walk(x) for x in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            return walk(definitions[node["$ref"].rsplit("/", 1)[-1]])
        # "properties" maps field names to schemas, so a field called "title" must survive.
        return {
            k: {name: walk(s) for name, s in v.items()} if k == "properties" else walk(v)
            for k, v in node.items()
            if k not in ("$defs", "title", "additionalProperties")
        }

    return walk(schema)


def _tool_definitions() -> list[types.Tool]:
    propose = {
        "name": PROPOSE,
        "description": PROPOSE_DESCRIPTION,
        "input_schema": Proposal.model_json_schema(),
    }
    return [
        types.Tool(
            function_declarations=[
                types.FunctionDeclaration(
                    name=t["name"],
                    description=t["description"],
                    parameters_json_schema=plain_schema(t["input_schema"]),
                )
                for t in [*READ_TOOLS, propose]
            ]
        )
    ]


def _client() -> genai.Client:
    # The free tier often answers "too many requests", so wait and try again.
    retry = types.HttpRetryOptions(attempts=5, initial_delay=5, max_delay=60)
    options = types.HttpOptions(timeout=120_000, retry_options=retry)
    return genai.Client(api_key=config.gemini_key(), http_options=options)


class GeminiAgent(LoopAgent):
    name = "gemini"

    def __init__(self, client: genai.Client | None = None, model: str = config.GEMINI_MODEL):
        super().__init__(model)
        self.client = client or _client()
        self.config = types.GenerateContentConfig(
            system_instruction=SYSTEM,
            tools=_tool_definitions(),
            # Every step of this job is a tool call, and the last one is the proposal.
            tool_config=types.ToolConfig(
                function_calling_config=types.FunctionCallingConfig(mode="ANY")
            ),
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            thinking_config=types.ThinkingConfig(thinking_level=config.EFFORT),
            max_output_tokens=16000,
        )

    def ask(self, messages: list, recorder: Recorder) -> Turn:
        _pacer.wait()
        started = time.perf_counter()
        response = self.client.models.generate_content(
            model=self.model, contents=messages, config=self.config
        )
        candidate = response.candidates[0] if response.candidates else None
        reason = (
            candidate.finish_reason.name if candidate and candidate.finish_reason else "BLOCKED"
        )
        parts = (candidate.content.parts if candidate and candidate.content else None) or []
        found = [p.function_call for p in parts if p.function_call]
        self._record(recorder, response, started, reason, parts, found)

        if reason in _GARBLED:
            return Turn(None, unusable=True)
        if reason == "MAX_TOKENS":
            return Turn(None, stopped="The model stopped early (MAX_TOKENS).")
        if reason != "STOP":
            return Turn(None, stopped=f"The model declined to work on this ticket ({reason}).")
        if not parts:
            return Turn(None, unusable=True)
        # The content goes back untouched because it carries Gemini's thought signatures.
        return Turn(candidate.content, [Call(c.id, c.name, dict(c.args or {})) for c in found])

    def user_message(self, text: str) -> types.Content:
        return types.Content(role="user", parts=[types.Part(text=text)])

    def results_message(self, results: list[tuple[Call, dict, bool]]) -> types.Content:
        return types.Content(
            role="user",
            parts=[
                types.Part(
                    function_response=types.FunctionResponse(
                        id=call.id,
                        name=call.name,
                        # A round trip through JSON turns dates into strings.
                        response=json.loads(json.dumps(result, default=str)),
                    )
                )
                for call, result, _ in results
            ],
        )

    def _record(self, recorder, response, started, reason, parts, calls) -> None:
        usage = response.usage_metadata or types.GenerateContentResponseUsageMetadata()
        prompt = usage.prompt_token_count or 0  # includes the cached part
        cached = usage.cached_content_token_count or 0
        output = (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)
        recorder.step(
            "model",
            self.model,
            started=started,
            output={
                "stop_reason": reason,
                "text": "".join(p.text for p in parts if p.text and not p.thought),
                "calls": [c.name for c in calls],
                "cached_tokens": cached,
            },
            ok=reason == "STOP",
            input_tokens=prompt,
            output_tokens=output,
            cost_usd=cost_usd(self.model, fresh=prompt - cached, output=output, cache_read=cached),
        )
