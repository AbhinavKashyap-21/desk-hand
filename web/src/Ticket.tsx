import { useCallback, useEffect, useState } from "react";
import { api, type AgentName, type Config, type TicketDetail } from "./api";
import { Review } from "./Review";
import { Steps } from "./Steps";

const AGENTS: Record<AgentName, string> = {
  claude: "Claude",
  gemini: "Gemini",
  baseline: "keyword baseline",
};

const EVENTS: Record<string, string> = {
  proposed: "proposed",
  approved: "approved",
  rejected: "rejected the proposal",
  blocked: "tried to approve, but the shop rules blocked it",
};

interface Props {
  id: string;
  config: Config;
  onChange: () => void;
}

export function Ticket({ id, config, onChange }: Props) {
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

  if (!data) return <section className="ticket">{error && <p className="alert">{error}</p>}</section>;

  const { ticket, customer, proposal, audit } = data;
  const ready = config.agents.find((a) => a.missing === null);
  // Once one model works, leave out the ones that are not set up.
  const agents = ready?.name === "baseline" ? config.agents : config.agents.filter((a) => !a.missing);
  const canRun = ["new", "awaiting_review", "manual"].includes(ticket.status);

  return (
    <>
      <section className="ticket">
        <a className="back" href="#">
          Back to inbox
        </a>
        <h1>{ticket.subject}</h1>
        <p className="from">
          {customer ? `${customer.name}, ${customer.email}` : `${ticket.sender}, not a known customer`}
        </p>
        <blockquote>{ticket.body}</blockquote>

        {canRun && (
          <div className="actions">
            {agents.map((a) => (
              <button
                key={a.name}
                className={a === ready && !proposal ? "primary" : ""}
                disabled={a.missing !== null}
                onClick={() => run(a.name)}
              >
                Run {AGENTS[a.name]}
              </button>
            ))}
            {agents.map(
              (a) =>
                a.missing && (
                  <p key={a.name} className="hint">
                    {a.missing}
                  </p>
                ),
            )}
          </div>
        )}
        {error && (
          <p className="alert" role="alert">
            {error}
          </p>
        )}
        {running && <p role="status">The agent is working on this ticket.</p>}

        {proposal && !running && (
          <Review
            key={proposal.id}
            proposal={proposal}
            config={config}
            onDone={() => {
              load();
              onChange();
            }}
          />
        )}

        {audit.length > 0 && (
          <>
            <h2>History</h2>
            <ol className="history">
              {audit.map((a, i) => (
                <li key={i}>
                  <strong>{a.actor}</strong> {EVENTS[a.event] ?? a.event}
                  {a.detail && a.event !== "approved" && `: ${a.detail.replaceAll("_", " ")}`}
                </li>
              ))}
            </ol>
          </>
        )}
      </section>
      <Steps run={data.run} />
    </>
  );
}
