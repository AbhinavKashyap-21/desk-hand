import { useState } from "react";
import { api, type Config, type Proposal } from "./api";
import { ACTIONS, money } from "./format";

const DECIDED = {
  approved: "Approved and carried out",
  rejected: "Rejected",
  blocked: "Blocked by the shop rules",
  superseded: "Replaced by a newer run",
};

interface Props {
  proposal: Proposal;
  config: Config;
  onDone: () => void;
}

export function Review({ proposal: p, config, onDone }: Props) {
  const [reply, setReply] = useState(p.reply);
  const [isManager, setIsManager] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const pending = p.status === "pending";
  const reviewer = isManager ? "Manager" : "Reviewer";

  async function decide(path: "approve" | "reject") {
    setBusy(true);
    setError("");
    try {
      await api(
        `/proposals/${p.id}/${path}`,
        path === "approve" ? { reviewer, is_manager: isManager, reply } : { reviewer },
      );
      onDone();
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  return (
    <div className="review">
      <h2>
        {ACTIONS[p.action]}
        {p.amount_cents ? ` ${money(p.amount_cents)}` : ""}
      </h2>
      {p.order_id && (
        <p className="target">
          Order {p.order_id}
          {p.items.length > 0 && `: ${p.items.map((i) => `${i.quantity} × ${i.name}`).join(", ")}`}
        </p>
      )}
      <p>{p.summary}</p>
      {p.policies.length > 0 && (
        <ul className="policies" aria-label="Policies used">
          {p.policies.map((x) => (
            <li key={x.id}>
              {x.id} {x.title}
            </li>
          ))}
        </ul>
      )}
      <label>
        Reply to the customer
        <textarea
          value={reply}
          onChange={(e) => setReply(e.target.value)}
          readOnly={!pending}
          rows={7}
        />
      </label>
      {pending ? (
        <>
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
          <div className="actions">
            <button
              className="primary"
              disabled={busy || !reply.trim() || (p.needs_manager && !isManager)}
              onClick={() => decide("approve")}
            >
              Approve
            </button>
            <button disabled={busy} onClick={() => decide("reject")}>
              Reject
            </button>
          </div>
        </>
      ) : (
        <p className={`decided ${p.status}`}>{DECIDED[p.status as keyof typeof DECIDED]}</p>
      )}
      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
