"""The web API. It also serves the built web app from web/dist."""

import json
import sqlite3
import threading
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import (
    agents,
    approvals,
    config,
    db,
    policies,
    public,
    recordings,
    runner,
    seed,
    shop,
    stats,
)  # fmt: skip

LIVE_AT_ONCE = 4
model_pool = ThreadPoolExecutor(max_workers=LIVE_AT_ONCE)
# The baseline and recorded runs take milliseconds, so they never wait behind a model.
quick_pool = ThreadPoolExecutor(max_workers=2)
# In public, a run that would have to wait for a free worker is turned away instead.
live_slots = threading.BoundedSemaphore(LIVE_AT_ONCE)


@asynccontextmanager
async def lifespan(_: FastAPI):
    if config.PUBLIC:
        shops = list((config.DB_PATH.parent / "visitors").glob("*.db"))
    else:
        shops = [config.DB_PATH]
        if not config.DB_PATH.exists():
            seed.fresh_demo(config.DB_PATH).close()
    for path in shops:
        conn = db.connect(path)
        db.upgrade(conn)
        runner.recover(conn)
        conn.close()
    yield


app = FastAPI(title="Deskhand", lifespan=lifespan)


@app.middleware("http")
async def give_visitors_an_id(request: Request, call_next):
    """The page hands out the cookie, and the API only accepts requests that carry one."""
    response = await call_next(request)
    if (
        config.PUBLIC
        and request.url.path == "/"
        and not public.is_visitor(request.cookies.get(public.COOKIE))
    ):
        # A host usually ends HTTPS in front of the app and says so in this header.
        scheme = request.headers.get("x-forwarded-proto", request.url.scheme)
        response.set_cookie(
            public.COOKIE, public.new_visitor(), max_age=30 * 86400, httponly=True,
            samesite="lax", secure=scheme == "https",
        )  # fmt: skip
    return response


@app.exception_handler(public.Refused)
def refused(_: Request, problem: public.Refused) -> JSONResponse:
    return JSONResponse({"detail": str(problem)}, 429)


def get_visitor(request: Request) -> str | None:
    """Who is asking, on a public copy. None on a private one, where everyone shares a shop."""
    if not config.PUBLIC:
        return None
    visitor = request.cookies.get(public.COOKIE)
    if not public.is_visitor(visitor):
        raise HTTPException(400, "This demo needs cookies. Allow them and reload the page.")
    return visitor


Visitor = Annotated[str | None, Depends(get_visitor)]


def get_shop(visitor: Visitor) -> Path:
    return public.shop_for(visitor) if visitor else config.DB_PATH


Shop = Annotated[Path, Depends(get_shop)]


def get_conn(path: Shop) -> Iterator[sqlite3.Connection]:
    conn = db.connect(path)
    try:
        yield conn
    finally:
        conn.close()


Conn = Annotated[sqlite3.Connection, Depends(get_conn)]


class RunRequest(BaseModel):
    agent: Literal["claude", "gemini", "baseline"]


class NewTicket(BaseModel):
    sender: str = Field(min_length=3, max_length=200)
    subject: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=5000)


class Approval(BaseModel):
    reviewer: str = Field(min_length=1, max_length=80)
    # The demo has no logins, so the reviewer states their role. A real deployment must take both
    # the name and the role from the signed-in user.
    is_manager: bool = False
    reply: str = Field(min_length=1, max_length=5000)


class Rejection(BaseModel):
    reviewer: str = Field(min_length=1, max_length=80)
    note: str = Field(default="", max_length=1000)


@app.get("/api/config")
def get_config(visitor: Visitor) -> dict:
    recorded = {n: list(recordings.load(n)) for n in agents.NAMES} if visitor else {}
    return {
        "agents": [
            {"name": n, "missing": None if recorded.get(n) else agents.missing(n)}
            for n in agents.NAMES
        ],
        "public": visitor
        and {
            "live": [n for n in agents.NAMES if n != "baseline" and _can_go_live(n)],
            "live_runs_left": public.live_runs_left(visitor),
            "recorded": recorded,
        },
        "today": config.TODAY,
        "manager_over_cents": config.MANAGER_APPROVAL_OVER_CENTS,
    }


@app.get("/api/tickets")
def list_tickets(conn: Conn) -> list[dict]:
    rows = conn.execute(
        "SELECT t.id, t.sender, t.subject, t.status, c.name AS customer, "
        "(SELECT body FROM proposals p WHERE p.ticket_id = t.id ORDER BY id DESC LIMIT 1) AS body "
        "FROM tickets t LEFT JOIN customers c ON lower(c.email) = lower(t.sender) "
        # Tickets written in the app come first, newest at the top.
        "ORDER BY t.id LIKE 'T-%', CASE WHEN t.id LIKE 'T-%' THEN 0 ELSE -t.rowid END, t.id"
    )
    out = []
    for r in rows:
        ticket = dict(r)
        body = ticket.pop("body")
        proposal = json.loads(body) if body else None
        ticket["action"] = proposal and proposal["action"]
        ticket["amount_cents"] = proposal and proposal["amount_cents"]
        out.append(ticket)
    return out


@app.post("/api/tickets", status_code=201)
def add_ticket(new: NewTicket, conn: Conn, visitor: Visitor) -> dict:
    conn.execute("BEGIN IMMEDIATE")
    if visitor:
        # Counted inside the transaction, so tickets sent at the same moment cannot slip past.
        public.check_room(conn, "tickets")
    count = conn.execute("SELECT count(*) FROM tickets WHERE id LIKE 'N-%'").fetchone()[0]
    case = {"id": f"N-{count + 1}", "from": new.sender, "subject": new.subject, "body": new.body}
    seed.add_ticket(conn, case)
    conn.execute("COMMIT")
    return {"id": case["id"]}


@app.get("/api/customers")
def list_customers(conn: Conn) -> list[dict]:
    """The sample customers and what they ordered, for writing a ticket as one of them."""
    return [
        {
            "name": c["name"],
            "email": c["email"],
            "orders": [
                {
                    "id": o.id,
                    "status": o.status,
                    "items": [
                        {"sku": x.sku, "name": x.name, "quantity": x.quantity} for x in o.lines
                    ],
                }
                for o in shop.orders_for(conn, c["id"])
            ],
        }
        for c in conn.execute("SELECT * FROM customers ORDER BY name").fetchall()
    ]


@app.get("/api/stats")
def get_stats(conn: Conn) -> dict:
    return stats.overview(conn)


@app.get("/api/tickets/{ticket_id}")
def get_ticket(ticket_id: str, conn: Conn) -> dict:
    ticket = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    if ticket is None:
        raise HTTPException(404, "Ticket not found.")
    customer = shop.customer_by_email(conn, ticket["sender"])
    run = conn.execute(
        "SELECT * FROM runs WHERE ticket_id = ? ORDER BY id DESC LIMIT 1", (ticket_id,)
    ).fetchone()
    return {
        "ticket": dict(ticket),
        "customer": customer and {"name": customer["name"], "email": customer["email"]},
        "run": run and _run(conn, run),
        "proposal": run and _proposal(conn, run["id"]),
        "runs": _summaries(conn, ticket_id),
        "audit": [
            dict(r)
            for r in conn.execute(
                "SELECT actor, event, detail, created_at FROM audit "
                "WHERE ticket_id = ? ORDER BY id",
                (ticket_id,),
            )
        ],
    }


@app.get("/api/runs/{run_id}")
def get_run(run_id: int, conn: Conn) -> dict:
    run = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None:
        raise HTTPException(404, "Run not found.")
    return _run(conn, run)


def _summaries(conn: sqlite3.Connection, ticket_id: str) -> list[dict]:
    """One line for each finished run on a ticket, so that agents can be compared."""
    out = []
    for r in conn.execute(
        "SELECT r.id, r.agent, r.model, r.duration_ms, r.cost_usd, r.recorded, p.body, "
        "(SELECT count(*) FROM steps s WHERE s.run_id = r.id AND s.kind = 'check' AND s.ok = 0) "
        "AS sent_back FROM runs r JOIN proposals p ON p.run_id = r.id "
        "WHERE r.ticket_id = ? ORDER BY r.id",
        (ticket_id,),
    ):
        run = dict(r)
        body = json.loads(run.pop("body"))
        keep = ("action", "order_id", "items", "amount_cents")
        out.append({**run, "outcome": {k: body[k] for k in keep}})
    return out


def _run(conn: sqlite3.Connection, run: sqlite3.Row) -> dict:
    steps = [
        {
            **dict(s),
            "ok": bool(s["ok"]),
            "input": json.loads(s["input"]) if s["input"] else None,
            "output": json.loads(s["output"]) if s["output"] else None,
        }
        for s in conn.execute("SELECT * FROM steps WHERE run_id = ? ORDER BY id", (run["id"],))
    ]
    return {**dict(run), "steps": steps}


def _proposal(conn: sqlite3.Connection, run_id: int) -> dict | None:
    row = conn.execute("SELECT * FROM proposals WHERE run_id = ?", (run_id,)).fetchone()
    if row is None:
        return None
    body = json.loads(row["body"])
    titles = {s.id: s.title for s in policies.sections()}
    names = dict(conn.execute("SELECT sku, name FROM products"))
    return {
        "id": row["id"],
        "status": row["status"],
        "source": row["source"],
        "needs_manager": bool(row["needs_manager"]),
        **body,
        "items": [{**i, "name": names.get(i["sku"], i["sku"])} for i in body["items"]],
        "policies": [{"id": i, "title": titles[i]} for i in body["policy_ids"] if i in titles],
    }


def _can_go_live(agent: str) -> bool:
    return config.LIVE_RUNS_PER_DAY > 0 and agents.missing(agent) is None


@app.post("/api/tickets/{ticket_id}/run", status_code=202)
def start_run(
    ticket_id: str, request: RunRequest, conn: Conn, path: Shop, visitor: Visitor
) -> dict:
    if visitor:
        public.check_room(conn, "runs")
        if request.agent != "baseline":
            return _public_model_run(conn, path, visitor, ticket_id, request.agent)
    if missing := agents.missing(request.agent):
        raise HTTPException(409, missing)
    agent = agents.make(request.agent)
    _claim(conn, ticket_id)
    pool = quick_pool if request.agent == "baseline" else model_pool
    pool.submit(_work, path, ticket_id, agent)
    return {"status": "running"}


def _claim(conn: sqlite3.Connection, ticket_id: str) -> None:
    try:
        runner.claim(conn, ticket_id)
    except runner.TicketBusy:
        raise HTTPException(409, "This ticket is already running or closed.") from None


def _public_model_run(
    conn: sqlite3.Connection, path: Path, visitor: str, ticket_id: str, name: str
) -> dict:
    """A live run while the limits allow it, then a recorded one if the ticket has one."""
    live = _can_go_live(name)
    why = "Live runs are turned off on this copy." if not live else None
    if live and live_slots.acquire(blocking=False):
        taken = None
        try:
            taken = public.take_live_run(visitor)
            if taken:
                agent = agents.make(name)
                _claim(conn, ticket_id)
                model_pool.submit(_work, path, ticket_id, agent).add_done_callback(
                    lambda _: live_slots.release()
                )
                return {"status": "running"}
        except BaseException:
            if taken:
                public.give_back(taken)
            live_slots.release()
            raise
        live_slots.release()
        why = "The live runs for today are used up."
    elif live:
        why = "Other visitors are using all the live runs right now. Try again in a minute."

    recording = recordings.load(name).get(ticket_id)
    if recording is None:
        raise HTTPException(429, f"{why} The keyword baseline still works on this ticket.")
    _claim(conn, ticket_id)
    recordings.play(conn, ticket_id, recording)
    return {"status": "recorded"}


def _work(path: Path, ticket_id: str, agent: agents.Agent) -> None:
    conn = db.connect(path)
    try:
        runner.run(conn, ticket_id, agent)
    finally:
        conn.close()


@app.post("/api/proposals/{proposal_id}/approve")
def approve(proposal_id: int, request: Approval, conn: Conn) -> dict:
    try:
        problems = approvals.approve(
            conn,
            proposal_id,
            request.reviewer,
            is_manager=request.is_manager,
            reply=request.reply,
        )
    except approvals.NotPending:
        raise HTTPException(409, "Someone already decided on this proposal.") from None
    except approvals.ManagerNeeded:
        raise HTTPException(403, "A manager has to approve this amount.") from None
    return {"status": "blocked" if problems else "approved", "problems": problems}


@app.post("/api/proposals/{proposal_id}/reject")
def reject(proposal_id: int, request: Rejection, conn: Conn) -> dict:
    try:
        approvals.reject(conn, proposal_id, request.reviewer, request.note)
    except approvals.NotPending:
        raise HTTPException(409, "Someone already decided on this proposal.") from None
    return {"status": "rejected"}


@app.get("/api/evals")
def list_evals() -> list[dict]:
    """The newest full evaluation of each agent and model."""
    newest: dict[str, dict] = {}
    for path in config.RESULTS_DIR.glob("*.json"):
        result = json.loads(path.read_text(encoding="utf-8"))
        key = result["model"] or result["agent"]
        if result["complete"] and result["ran_at"] > newest.get(key, {}).get("ran_at", ""):
            newest[key] = result
    return sorted(newest.values(), key=lambda r: r["agent"])


if config.WEB_DIR.exists():
    app.mount("/", StaticFiles(directory=config.WEB_DIR, html=True), name="web")
