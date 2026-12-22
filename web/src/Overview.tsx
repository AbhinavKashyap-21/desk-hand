import { type CSSProperties, useEffect, useState } from "react";
import { api, type Action, type Stats } from "./api";
import { ACTIONS, cost, duration, modelName, money, plural } from "./format";
import { Contours, Count } from "./motion";

const DECISIONS = [
  ["approved", "Approved"],
  ["pending", "Waiting for review"],
  ["rejected", "Rejected"],
  ["blocked", "Blocked at approval"],
] as const;

export function Overview() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api<Stats>("/stats")
      .then(setStats)
      .catch((e: Error) => setError(e.message));
  }, []);

  if (error) return <main className="page"><p className="alert">{error}</p></main>;
  if (!stats) return <main className="page" />;
  if (stats.agents.length === 0) {
    return (
      <main className="page">
        <header className="hero">
          <Contours />
          <h1>Nothing has run yet</h1>
          <p>Open a ticket and run an agent. What it did and what you decided will add up here.</p>
        </header>
      </main>
    );
  }

  const total = Object.values(stats.decisions).reduce((a, b) => a + b, 0);
  const shown = DECISIONS.filter(([key]) => stats.decisions[key]);
  const actions = Object.entries(stats.actions).sort((a, b) => b[1] - a[1]) as [Action, number][];
  const most = Math.max(...actions.map(([, n]) => n));
  const caught = stats.agents.reduce((sum, a) => sum + a.sent_back, 0);

  return (
    <main className="overview page">
      <header className="hero">
        <Contours />
        <h1>
          {stats.paid_cents > 0 ? (
            <>
              <Count to={stats.paid_cents} show={(n) => money(Math.round(n))} /> paid out, all of it
              approved by a person
            </>
          ) : (
            "Nothing paid out yet, because nobody has approved a payout"
          )}
        </h1>
        <p>
          The rule check sent {plural(caught, "proposal")} back to the agents before anyone had to
          look at {caught === 1 ? "it" : "them"}.
        </p>
      </header>

      <section>
        <h2>Where {plural(total, "proposal")} stand</h2>
        <div className="split">
          {shown.map(([key, name]) => (
            <div key={key} className={key} style={{ flexGrow: stats.decisions[key] }}>
              <i />
              <b>{stats.decisions[key]}</b> {name}
            </div>
          ))}
        </div>
      </section>

      <section className="pair">
        <div>
          <h2>What the agents proposed</h2>
          <ul className="bars">
            {actions.map(([action, n]) => (
              <li key={action}>
                <span>{ACTIONS[action]}</span>
                <i className={`dot ${action}`} style={{ "--share": n / most } as CSSProperties} />
                <b>{n}</b>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <h2>What the rule check caught</h2>
          {stats.caught.length === 0 && <p>Nothing so far.</p>}
          <ul className="caught">
            {stats.caught.map((c) => (
              <li key={c.problem}>
                <b>{c.times}×</b> {c.problem}
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section>
        <h2>Agent by agent</h2>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Agent</th>
                <th>Runs</th>
                <th>Approved</th>
                <th>Rejected</th>
                <th>Sent back by rules</th>
                <th>Median time</th>
                <th>Cost per run</th>
                <th>Total cost</th>
              </tr>
            </thead>
            <tbody>
              {stats.agents.map((a) => (
                <tr key={a.model ?? a.agent}>
                  <th>{modelName(a.model)}</th>
                  <td>{a.runs}</td>
                  <td>{a.approved}</td>
                  <td>{a.rejected}</td>
                  <td>{a.sent_back}</td>
                  <td>{duration(a.median_ms)}</td>
                  <td>{cost(a.mean_cost_usd)}</td>
                  <td>{cost(a.total_cost_usd)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </main>
  );
}
