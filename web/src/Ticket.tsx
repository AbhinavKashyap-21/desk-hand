import { useCallback, useEffect, useState } from "react";
import { api, type AgentName, type Config, type TicketDetail } from "./api";
import { Review } from "./Review";
import { Steps } from "./Steps";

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
            <button
              className={proposal ? "" : "primary"}
              disabled={!config.claude_configured}
              onClick={() => run("claude")}
            >
              {proposal ? "Run Claude again" : "Run Claude"}
            </button>
            <button onClick={() => run("baseline")}>Run keyword baseline</button>
            {!config.claude_configured && (
              <p className="hint">To run Claude, add an Anthropic login or API key. The README shows how.</p>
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
