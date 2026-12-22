import { useCallback, useEffect, useState } from "react";
import { api, type Config, type TicketRow } from "./api";
import { ACTIONS, STATUSES, money } from "./format";
import { Results } from "./Results";
import { Ticket } from "./Ticket";

function useHash() {
  const [hash, setHash] = useState(location.hash.slice(1));
  useEffect(() => {
    const update = () => setHash(location.hash.slice(1));
    addEventListener("hashchange", update);
    return () => removeEventListener("hashchange", update);
  }, []);
  return hash;
}

export function App() {
  const hash = useHash();
  const [config, setConfig] = useState<Config | null>(null);
  const [tickets, setTickets] = useState<TicketRow[] | null>(null);
  const [error, setError] = useState("");

  const refresh = useCallback(
    () =>
      api<TicketRow[]>("/tickets")
        .then(setTickets)
        .catch((e: Error) => setError(e.message)),
    [],
  );

  useEffect(() => {
    api<Config>("/config")
      .then(setConfig)
      .catch((e: Error) => setError(e.message));
    refresh();
  }, [refresh]);

  const showResults = hash === "results";
  const selected = tickets?.find((t) => t.id === hash) ?? null;
  const waiting = tickets?.filter((t) => t.status === "awaiting_review").length ?? 0;

  return (
    <>
      <header className="top">
        <strong>Deskhand</strong>
        <nav aria-label="Main">
          <a href="#" aria-current={showResults ? undefined : "page"}>
            Inbox{waiting > 0 && <span className="count">{waiting}</span>}
          </a>
          <a href="#results" aria-current={showResults ? "page" : undefined}>
            Evaluation
          </a>
        </nav>
        <span className="shop">Larkspur Outfitters · sample data</span>
      </header>
      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}
      {showResults ? (
        <Results />
      ) : (
        <main className={selected ? "inbox has-ticket" : "inbox"}>
          <ul className="queue" aria-label="Tickets">
            {tickets?.map((t) => (
              <li key={t.id}>
                <a href={`#${t.id}`} aria-current={t.id === hash ? "true" : undefined}>
                  <span className="who">{t.customer ?? t.sender}</span>
                  <span className={`status ${t.status}`}>{STATUSES[t.status]}</span>
                  <span className="subject">{t.subject}</span>
                  {t.action && (
                    <span className="outcome">
                      {ACTIONS[t.action]}
                      {t.amount_cents ? ` ${money(t.amount_cents)}` : ""}
                    </span>
                  )}
                </a>
              </li>
            ))}
          </ul>
          {selected && config ? (
            <Ticket key={selected.id} id={selected.id} config={config} onChange={refresh} />
          ) : (
            <section className="welcome">
              <h1>Pick a ticket to start</h1>
              <p>
                The agent looks up the order and the policy, then proposes one action. Nothing
                happens to the order until you approve it.
              </p>
            </section>
          )}
        </main>
      )}
    </>
  );
}
