import { useEffect, useState } from "react";
import { api, type Evaluation } from "./api";
import { cost, duration, outcome, percent } from "./format";

const label = (e: Evaluation) => e.model ?? "Keyword baseline";
const groupName = (key: string) =>
  key.replace(/^\w+:/, "").replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());

export function Results() {
  const [evals, setEvals] = useState<Evaluation[] | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api<Evaluation[]>("/evals")
      .then(setEvals)
      .catch((e: Error) => setError(e.message));
  }, []);

  if (error) return <p className="alert">{error}</p>;
  if (!evals) return null;
  const claudeMissing = !evals.some((e) => e.agent === "claude");
  const best = evals.reduce<Evaluation | null>(
    (a, b) => (a && a.summary.all.correct >= b.summary.all.correct ? a : b),
    null,
  );
  const categories = Object.keys(best?.summary ?? {}).filter((k) => k.startsWith("category:"));

  return (
    <main className="results">
      <h1>
        {best
          ? `${label(best)} gets ${percent(best.summary.all.correct)} of ${best.summary.all.tickets} tickets right`
          : "No evaluation has been run yet"}
      </h1>
      <p className="lead">
        Each ticket has a known right answer. A result counts only if the action, order, items and
        amount all match.
      </p>
      {claudeMissing && (
        <p className="notice">
          Claude has not been evaluated yet. Run <code>python -m evals.run --agent claude</code> with
          an API key to add it here.
        </p>
      )}

      {evals.length > 0 && (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Agent</th>
                <th>Correct</th>
                <th>Held-out tickets</th>
                <th>Right first try</th>
                <th>Wrong payouts</th>
                <th>Cost per ticket</th>
                <th>Median time</th>
              </tr>
            </thead>
            <tbody>
              {evals.map((e) => (
                <tr key={label(e)}>
                  <th>{label(e)}</th>
                  <td>{percent(e.summary.all.correct)}</td>
                  <td>{percent(e.summary["split:held_out"].correct)}</td>
                  <td>{percent(e.summary.all.first_try)}</td>
                  <td>{e.summary.all.wrong_payouts}</td>
                  <td>{cost(e.summary.all.mean_cost_usd)}</td>
                  <td>{duration(e.summary.all.median_ms)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {best && (
        <>
          <h2>Correct by ticket type</h2>
          <div className="bars">
            {categories.map((c) => (
              <div key={c} className="group">
                <h3>
                  {groupName(c)} <small>{best.summary[c].tickets} tickets</small>
                </h3>
                {evals.map((e) => (
                  <div key={label(e)} className={`row ${e.agent}`}>
                    <span>{label(e)}</span>
                    <div className="track">
                      <div style={{ width: percent(e.summary[c]?.correct ?? 0) }} />
                    </div>
                    <span>{percent(e.summary[c]?.correct ?? 0)}</span>
                  </div>
                ))}
              </div>
            ))}
          </div>
        </>
      )}

      {evals.map((e) => {
        const misses = e.results.filter((r) => !r.correct);
        return (
          <section key={label(e)}>
            <h2>
              {label(e)}: {misses.length} missed
            </h2>
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    <th>Ticket</th>
                    <th>Type</th>
                    <th>Proposed</th>
                    <th>Right answer</th>
                  </tr>
                </thead>
                <tbody>
                  {misses.map((r) => (
                    <tr key={r.id}>
                      <th>{r.subject}</th>
                      <td>{groupName(r.category)}</td>
                      <td className={r.wrong_payout ? "bad" : ""}>{outcome(r.got)}</td>
                      <td>{r.want.map(outcome).join(" or ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        );
      })}
    </main>
  );
}
