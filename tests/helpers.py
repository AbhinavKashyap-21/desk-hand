"""Stands in for the Claude API at the network level, so the real SDK builds every request."""

import json

import anthropic
import httpx2

from deskhand import seed


def tool_use(name, args, id="toolu_1"):
    return {"type": "tool_use", "id": id, "name": name, "input": args}


def message(*content, stop="tool_use", model="claude-opus-5-6", **usage):
    return {
        "id": "msg_1", "type": "message", "role": "assistant", "model": model,
        "content": list(content), "stop_reason": stop, "stop_sequence": None,
        "usage": {"input_tokens": 1000, "output_tokens": 100, "cache_read_input_tokens": 0,
                  "cache_creation_input_tokens": 0, **usage},
    }  # fmt: skip


def scripted_client(*replies):
    """A client that returns `replies` in order. The last one repeats. Also returns the requests."""
    seen = []

    def handle(request):
        seen.append(json.loads(request.content))
        reply = replies[min(len(seen), len(replies)) - 1]
        if isinstance(reply, int):
            error = {"type": "error", "error": {"type": "api_error", "message": "no"}}
            return httpx2.Response(reply, json=error)
        return httpx2.Response(200, json=reply)

    http = anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handle))
    client = anthropic.Anthropic(api_key="test", http_client=http, max_retries=0)
    return client, seen


def add_ticket(conn, sender="maya.torres", body="Refund my socks please", id="T-1"):
    seed.add_ticket(
        conn, {"id": id, "from": f"{sender}@example.com", "subject": "Hello", "body": body}
    )
    return id


SOCKS = {
    "action": "refund", "reason": "change_of_mind", "order_id": "LO-1001",
    "items": [{"sku": "SOK-03", "quantity": 1}], "amount_cents": 3600, "policy_ids": ["RET-1"],
    "summary": "Unused, 15 days after delivery.", "reply": "Hi Maya, we are refunding $36.00.",
}  # fmt: skip
