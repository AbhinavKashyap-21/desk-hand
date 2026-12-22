import { useCallback, useEffect, useState } from "react";
import {
  api,
  type AgentName,
  type Config,
  type OrderFacts,
  type TicketDetail,
  type TicketRow,
} from "./api";
import { AGENTS, sentence } from "./format";
import { Order } from "./Order";
import { Review } from "./Review";
import { Steps } from "./Steps";

const EVENTS: Record<string, string> = {
  proposed: "proposed",
  approved: "approved the action",
  rejected: "rejected the proposal",
  blocked: "tried to approve, but the shop rules blocked it",
};

interface Props {
  id: string;
  config: Config;
  next: TicketRow | null;
  onChange: () => void;
}

export function Ticket({ id, config, next, onChange }: Props) {
  const [data, setData] = useState<TicketDetail | null>(null);
  const [error, setError] = useState("");
  const running = data?.ticket.status === "running";

  const load = useCallback(
    () =>
      api<TicketDetail>(`/tickets/${id}`)
        .then(setData)
        .catch((e: Error) => setError(e.message)),
    [id],
  );

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (!running) {
      onChange();
      return;
    }
    const timer = setInterval(load, 600);
    return () => clearInterval(timer);
  }, [running, load, onChange]);

  async function run(agent: AgentName) {
    setError("");
    try {
      await api(`/tickets/${id}/run`, { agent });
      onChange();
    } catch (e) {
      setError((e as Error).message);
    }
    await load();
  }

  if (!data) return <main className="ticket">{error && <p className="alert">{error}</p>}</main>;

  const { ticket, customer, proposal, audit } = data;
  const ready = config.agents.find((a) => a.missing === null);
  // Once one model works, leave out the ones that are not set up.
  const agents = ready?.name === "baseline" ? config.agents : config.agents.filter((a) => !a.missing);
  const canRun = ["new", "awaiting_review", "manual"].includes(ticket.status);
  const name = customer?.name ?? ticket.sender;

  // The order as the agent saw it, so the reviewer checks the same facts.
  const orders = (data.run?.steps ?? [])
    .filter((s) => s.name === "get_order" && s.output?.order_id)
    .map((s) => s.output as unknown as OrderFacts);
  const order = proposal?.order_id
    ? orders.findLast((o) => o.order_id === proposal.order_id)
    : orders.at(-1);

  const runButtons = canRun && !running && (
    <div className={proposal ? "run again" : "run"}>
      {!proposal && (
        <p>
          <strong>No one has worked on this yet.</strong> Send an agent to look up the facts and
          propose an action.
        </p>
      )}
      <div className="actions">
        {agents.map((a) => (
          <button
            key={a.name}
            className={a === ready && !proposal ? "primary" : proposal ? "quiet" : ""}
            disabled={a.missing !== null}
            onClick={() => run(a.name)}
          >
            Run {AGENTS[a.name]}
            {proposal && a.name === data.run?.agent && " again"}
          </button>
        ))}
      </div>
      {agents.map((a) => a.missing && <p key={a.name} className="hint">{a.missing}</p>)}
    </div>
  );

  return (
    <>
      <main className="ticket">
        <a className="back" href="#">
          Back to inbox
        </a>
        <div className="message">
          <h1>{ticket.subject}</h1>
          <p className="from">
            <strong>{name}</strong> {customer ? customer.email : "is not a known customer"}
          </p>
          <blockquote>{ticket.body}</blockquote>
        </div>

        {error && (
          <p className="alert" role="alert">
            {error}
          </p>
        )}
        {!proposal && runButtons}
        {running && (
          <div className="working" role="status">
            <strong>{sentence(AGENTS[data.run?.agent ?? "baseline"])} is working on it</strong>
            <span>You can watch each step as it happens. The proposal will appear here.</span>
            <i />
          </div>
        )}

        {proposal && !running && (
          <Review
            key={proposal.id}
            proposal={proposal}
            order={order}
            to={name}
            config={config}
            next={next}
            onDone={() => {
              load();
              onChange();
            }}
          >
            {order && <Order order={order} proposal={proposal} today={config.today} />}
          </Review>
        )}
        {proposal && runButtons}

        {audit.length > 0 && (
          <section className="history">
            <h2>History</h2>
            <ol>
              {audit.map((a, i) => (
                <li key={i}>
                  <strong>{sentence(AGENTS[a.actor as AgentName] ?? a.actor)}</strong>{" "}
                  {EVENTS[a.event] ?? a.event}
                  {a.detail && a.event !== "approved" && `: ${a.detail.replaceAll("_", " ")}`}
                </li>
              ))}
            </ol>
          </section>
        )}
      </main>
      <Steps run={data.run} running={running} />
    </>
  );
}
