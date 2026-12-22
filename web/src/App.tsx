import { useCallback, useEffect, useRef, useState } from "react";
import { api, type Config, type TicketRow, type TicketStatus } from "./api";
import { ACTIONS, STATUSES, money, plural } from "./format";
import { Compose } from "./Compose";
import { Scene } from "./gear";
import { Count, follow } from "./motion";
import { Overview } from "./Overview";
import { Results } from "./Results";
import { Ticket } from "./Ticket";

const FILTERS: { name: string; has: TicketStatus[] }[] = [
  { name: "All", has: ["new", "running", "awaiting_review", "resolved", "manual"] },
  { name: "Open", has: ["new", "running"] },
  { name: "To review", has: ["awaiting_review"] },
  { name: "Done", has: ["resolved", "manual"] },
];

const PAGES = [
  { hash: "overview", name: "Overview", Page: Overview },
  { hash: "results", name: "Evaluation", Page: Results },
];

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
  const [filter, setFilter] = useState(FILTERS[0]);
  const [error, setError] = useState("");
  const list = useRef<HTMLUListElement>(null);

  // The config is read again each time, for a key that was added or a live run that was used.
  const refresh = useCallback(
    () =>
      Promise.all([api<TicketRow[]>("/tickets"), api<Config>("/config")])
        .then(([found, current]) => {
          setTickets(found);
          setConfig(current);
          setError("");
        })
        .catch((e: Error) => setError(e.message)),
    [],
  );

  useEffect(() => {
    refresh();
    addEventListener("focus", refresh);
    return () => removeEventListener("focus", refresh);
  }, [refresh]);

  const all = tickets ?? [];
  const shown = all.filter((t) => filter.has.includes(t.status));
  const page = PAGES.find((p) => p.hash === hash);
  const selected = all.find((t) => t.id === hash) ?? null;
  const count = (f: (typeof FILTERS)[number]) => all.filter((t) => f.has.includes(t.status)).length;

  useEffect(() => {
    const current = list.current?.querySelector<HTMLElement>("a[aria-current]");
    current?.scrollIntoView({ block: "nearest" });
    // The highlight is one element that glides from row to row.
    list.current?.style.setProperty("--top", `${current?.offsetTop ?? 0}px`);
    list.current?.style.setProperty("--height", `${current?.offsetHeight ?? 0}px`);
  }, [hash, tickets, filter]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const typing = (e.target as HTMLElement).closest("input, textarea");
      if (typing || e.metaKey || e.ctrlKey || e.altKey || (e.key !== "j" && e.key !== "k")) return;
      const at = shown.findIndex((t) => t.id === hash);
      const next = shown[at < 0 ? 0 : at + (e.key === "j" ? 1 : -1)];
      if (next) location.hash = next.id;
    };
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  });

  const open = count(FILTERS[1]) + count(FILTERS[2]);
  // The next ticket that still needs someone, starting after the open one and wrapping round.
  const at = all.findIndex((t) => t.id === hash);
  const next = [...all.slice(at + 1), ...all.slice(0, Math.max(at, 0))].find(
    (t) => t.status === "new" || t.status === "awaiting_review",
  );

  return (
    <div className={selected || page || hash === "new" ? "shell inside" : "shell"}>
      <header className="side">
        <div className="brand">
          <a href="#" aria-label="Deskhand home">
            <svg viewBox="0 0 32 32" aria-hidden="true">
              <path d="M16 2c5 3 8 8 8 13s-3 10-8 15c-5-5-8-10-8-15S11 5 16 2z" fill="#b3aeff" />
              <path d="M16 30C6 28 1 21 2 12c8 1 14 8 14 18z" fill="#8f89ff" />
              <path d="M16 30c10-2 15-9 14-18-8 1-14 8-14 18z" fill="#ff6a2b" />
            </svg>
            Deskhand
          </a>
        </div>
        <nav aria-label="Main">
          <a href="#" aria-current={page ? undefined : "page"}>
            Inbox
          </a>
          {PAGES.map((p) => (
            <a key={p.hash} href={`#${p.hash}`} aria-current={p === page ? "page" : undefined}>
              {p.name}
            </a>
          ))}
        </nav>
        <div className="queue">
          <div className="filters" role="group" aria-label="Show tickets">
            {FILTERS.map((f) => (
              <button key={f.name} aria-pressed={f === filter} onClick={() => setFilter(f)}>
                {f.name} <span>{count(f)}</span>
              </button>
            ))}
          </div>
          <ul ref={list} aria-label="Tickets">
            {shown.map((t) => (
              <li key={t.id}>
                <a href={`#${t.id}`} aria-current={t.id === hash ? "true" : undefined}>
                  <span className="who">{t.customer ?? t.sender}</span>
                  <span className={`status ${t.status}`}>{STATUSES[t.status]}</span>
                  <span className="subject">{t.subject}</span>
                  {t.action && (
                    <span className="outcome">
                      <i className={`dot ${t.action}`} />
                      {t.amount_cents ? money(t.amount_cents) : ACTIONS[t.action]}
                    </span>
                  )}
                </a>
              </li>
            ))}
          </ul>
          {tickets && shown.length === 0 && <p className="none">No tickets here right now.</p>}
        </div>
        <div className="keys">
          <a className="button" href="#new">
            Write a ticket
          </a>
          <span title="Move between tickets">
            <kbd>J</kbd> <kbd>K</kbd>
          </span>
        </div>
      </header>

      {error && (
        <p className="alert global" role="alert">
          {error}
        </p>
      )}
      {page ? (
        <page.Page />
      ) : hash === "new" && config ? (
        <Compose config={config} onSent={refresh} />
      ) : selected && config ? (
        <Ticket
          key={selected.id}
          id={selected.id}
          config={config}
          next={next && next.id !== selected.id ? next : null}
          onChange={refresh}
        />
      ) : (
        <main className="welcome" {...follow}>
          <Scene />
          <div>
            <h1>
              {next ? (
                <>
                  <Count to={open} show={(n) => plural(Math.round(n), "ticket")} /> to clear today
                </>
              ) : (
                "The desk is clear"
              )}
            </h1>
            <p>
              The agent reads the ticket, checks the order and the shop's policy, and proposes one
              action. Nothing happens until you approve it.
            </p>
            {next && (
              <a className="button primary" href={`#${next.id}`}>
                Open {next.customer ?? next.sender}
              </a>
            )}
          </div>
          <small>
            Larkspur Outfitters is a made-up shop. All people and orders are samples.
            {config?.public && " This copy is yours alone."}
          </small>
        </main>
      )}
    </div>
  );
}
