"""Runs an agent on a ticket and stores the proposal for review."""

import logging
import sqlite3

import anthropic
import httpx
from google.genai import errors as gemini

from . import audit, rules
from .agents import Agent
from .models import Action, Proposal, Reason
from .recorder import Recorder
from .tools import Toolbox

log = logging.getLogger(__name__)

UNEXPECTED = "The run hit an unexpected error. See the server log."


class TicketBusy(Exception):
    """The ticket is being worked on, or is already closed."""


def claim(conn: sqlite3.Connection, ticket_id: str) -> None:
    """Mark a ticket as running. Only one run can hold a ticket at a time."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        changed = conn.execute(
            "UPDATE tickets SET status = 'running' WHERE id = ? "
            "AND status IN ('new', 'awaiting_review', 'manual')",
            (ticket_id,),
        ).rowcount
        if changed:
            conn.execute(
                "UPDATE proposals SET status = 'superseded' "
                "WHERE ticket_id = ? AND status = 'pending'",
                (ticket_id,),
            )
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    if not changed:
        raise TicketBusy(ticket_id)


def run(conn: sqlite3.Connection, ticket_id: str, agent: Agent) -> int:
    """Run the agent on a claimed ticket. Always leaves the ticket ready for a person."""
    ticket = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    recorder = Recorder(conn, ticket_id, agent.name, agent.model)
    tools = Toolbox(conn, ticket, recorder)
    error = None
    try:
        stopped = agent.work(ticket, tools, recorder)
    except Exception as e:
        stopped = error = describe(e)
        # A provider's own message says enough. Anything else needs the full trace.
        trace = error == UNEXPECTED
        log.error("Run %s failed: %s", recorder.run_id, e, exc_info=trace)

    proposal, source = tools.accepted, "agent"
    if proposal is None:
        source = "system"
        proposal = Proposal(
            action=Action.ESCALATE, reason=Reason.NEEDS_SPECIALIST, order_id=None, items=[],
            amount_cents=None, policy_ids=[],
            summary=f"The agent did not reach a decision. {stopped or ''}".strip(),
            reply="Thanks for writing in. A member of our team will look at this and reply.",
        )  # fmt: skip

    recorder.finish("failed" if error else "completed", error)
    proposal_id = conn.execute(
        "INSERT INTO proposals (run_id, ticket_id, body, source, needs_manager) "
        "VALUES (?, ?, ?, ?, ?)",
        (
            recorder.run_id,
            ticket_id,
            proposal.model_dump_json(),
            source,
            rules.needs_manager(proposal),
        ),
    ).lastrowid
    conn.execute("UPDATE tickets SET status = 'awaiting_review' WHERE id = ?", (ticket_id,))
    audit.write(conn, ticket_id, proposal_id, agent.name, "proposed", proposal.action)
    return recorder.run_id


def describe(e: Exception) -> str:
    """A short explanation a reviewer can act on."""
    match e:
        case anthropic.AuthenticationError() | anthropic.PermissionDeniedError():
            return "The Claude API key was rejected."
        case anthropic.RateLimitError():
            return "The Claude API rate limit was reached. Try again in a minute."
        case anthropic.APIStatusError():
            return f"The Claude API returned an error ({e.status_code})."
        case anthropic.APIConnectionError():
            return "The Claude API could not be reached."
        case anthropic.AnthropicError():
            return "The Claude client is not set up. Check the API key."
        case gemini.ClientError(code=429):
            return "The Gemini API limit was reached. The daily one resets at midnight Pacific."
        case gemini.ClientError(code=400 | 401 | 403):
            return f"The Gemini API rejected the request ({e.code}). Check the API key."
        case gemini.APIError():
            return f"The Gemini API returned an error ({e.code})."
        case httpx.TransportError():
            return "The Gemini API could not be reached."
        case _:
            return UNEXPECTED


def recover(conn: sqlite3.Connection) -> None:
    """Release tickets that were mid-run when the server stopped."""
    conn.execute(
        "UPDATE runs SET status = 'failed', error = 'The server stopped during this run.' "
        "WHERE status = 'running'"
    )
    conn.execute("UPDATE tickets SET status = 'new' WHERE status = 'running'")
