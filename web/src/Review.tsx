import { type ReactNode, useEffect, useState } from "react";
import { api, type Config, type OrderFacts, type Proposal, type TicketRow } from "./api";
import { ACTIONS, money, sentence } from "./format";
import { Gear } from "./gear";
import { Contours, Count, Petals, follow } from "./motion";

const DECIDED = {
  approved: "Approved and carried out",
  rejected: "Rejected. A specialist will take it from here",
  blocked: "Blocked by the shop rules",
  superseded: "Replaced by a newer run",
};

interface Props {
  proposal: Proposal;
  order: OrderFacts | undefined;
  fresh: boolean;
  to: string;
  config: Config;
  next: TicketRow | null;
  onDone: () => void;
  children: ReactNode;
}

export function Review({ proposal: p, order, fresh, to, config, next, onDone, children }: Props) {
  const [reply, setReply] = useState(p.reply);
  const [isManager, setIsManager] = useState(false);
  const [rejecting, setRejecting] = useState(false);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [justDecided, setJustDecided] = useState(false);
  const pending = p.status === "pending";
  const canApprove = pending && !busy && !!reply.trim() && (!p.needs_manager || isManager);

  async function decide(path: "approve" | "reject") {
    const reviewer = isManager ? "Manager" : "Reviewer";
    setBusy(true);
    setError("");
    try {
      await api(
        `/proposals/${p.id}/${path}`,
        path === "approve" ? { reviewer, is_manager: isManager, reply } : { reviewer, note },
      );
      setJustDecided(true);
      onDone();
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Enter" && (e.ctrlKey || e.metaKey) && canApprove && !rejecting && !e.repeat) {
        e.preventDefault();
        decide("approve");
      }
    };
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  });

  // Late deliveries and cancellations name no items, so picture the whole order.
  const pays = p.action !== "reply_only" && p.action !== "escalate";
  const skus = (p.items.length ? p.items : (order?.items ?? [])).map((i) => i.sku);
  const pictures = pays ? (skus.length ? skus.slice(0, 2) : ["PCK"]) : [p.action];
  const what = p.items.map((i) => `${i.quantity} × ${i.name}`).join(", ");

  return (
    <>
      <article
        className={`tag ${p.action} ${p.status} ${fresh ? "fresh" : ""} ${justDecided ? "now" : ""}`}
        {...follow}
      >
        <Contours />
        <div className="facts">
          <h2>
            {p.amount_cents ? (
              <>
                <b>{fresh ? <Count to={p.amount_cents} show={(n) => money(Math.round(n))} /> : money(p.amount_cents)}</b> {ACTIONS[p.action].toLowerCase()}
              </>
            ) : (
              <b>{ACTIONS[p.action]}</b>
            )}
          </h2>
          <p>{what || (p.order_id ? `Order ${p.order_id}` : `${p.action === "escalate" ? "From" : "To"} ${to}`)}</p>
        </div>
        <div className="picture">
          {pictures.map((x) => (
            <Gear key={x} name={x} />
          ))}
        </div>
        {(p.status === "approved" || p.status === "rejected") && (
          <span className="stamp" aria-hidden="true">
            {p.status === "approved" ? "Approved" : "Rejected"}
          </span>
        )}
        {justDecided && p.status === "approved" && <Petals />}
      </article>

      <section className="why">
        <h3>{sentence(p.reason)}</h3>
        <p>{p.summary}</p>
        {p.policies.length > 0 && (
          <ul aria-label="Policies used">
            {p.policies.map((x) => (
              <li key={x.id}>
                <b>{x.id}</b> {x.title}
              </li>
            ))}
          </ul>
        )}
      </section>

      {children}

      <div className="reply">
        <label htmlFor="reply">
          {p.status === "approved" ? "Reply sent to" : "Reply to"} {to}
        </label>
        <textarea
          id="reply"
          value={reply}
          onChange={(e) => setReply(e.target.value)}
          readOnly={!pending}
        />
      </div>

      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}

      {pending ? (
        <div className="decide">
          {p.needs_manager && (
            <label className="check">
              <input
                type="checkbox"
                checked={isManager}
                onChange={(e) => setIsManager(e.target.checked)}
              />
              I am a manager. Amounts over {money(config.manager_over_cents)} need one.
            </label>
          )}
          {rejecting ? (
            <form
              className="actions"
              onSubmit={(e) => {
                e.preventDefault();
                decide("reject");
              }}
            >
              <input
                aria-label="Reason for rejecting (optional)"
                placeholder="Why? (optional)"
                value={note}
                maxLength={1000}
                autoFocus
                onChange={(e) => setNote(e.target.value)}
                onKeyDown={(e) => e.key === "Escape" && setRejecting(false)}
              />
              <button className="danger" disabled={busy}>
                Reject proposal
              </button>
              <button type="button" className="quiet" onClick={() => setRejecting(false)}>
                Cancel
              </button>
            </form>
          ) : (
            <div className="actions">
              <button className="primary" disabled={!canApprove} onClick={() => decide("approve")}>
                Approve{p.amount_cents ? ` ${money(p.amount_cents)}` : " and send"}
                <kbd>Ctrl ↵</kbd>
              </button>
              <button disabled={busy} onClick={() => setRejecting(true)}>
                Reject
              </button>
            </div>
          )}
        </div>
      ) : (
        <div className={`decided ${p.status}`} role="status">
          <strong>{DECIDED[p.status as keyof typeof DECIDED]}</strong>
          {next && (
            <a className="button" href={`#${next.id}`}>
              Next: {next.customer ?? next.sender}
            </a>
          )}
        </div>
      )}
    </>
  );
}
