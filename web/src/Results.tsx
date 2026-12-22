import { type CSSProperties, useEffect, useState } from "react";
import { api, type Evaluation } from "./api";
import { cost, duration, modelName, outcome, percent, plural, sentence } from "./format";
import { Contours, Count } from "./motion";

const label = (e: Evaluation) => modelName(e.model);
type Result = Evaluation["results"][number];
const verdict = (r: Result) => (r.correct ? "right" : r.wrong_payout ? "payout" : "missed");
const VERDICTS = { right: "Right", missed: "Missed", payout: "Wrong payout" };

export function Results() {
  const [evals, setEvals] = useState<Evaluation[] | null>(null);
  const [picked, setPicked] = useState("");
  const [error, setError] = useState("");
  useEffect(() => {
    api<Evaluation[]>("/evals")
      .then((found) =>
        // Best first, so the headline and the first column agree.
        setEvals(found.sort((a, b) => b.summary.all.correct - a.summary.all.correct)),
      )
      .catch((e: Error) => setError(e.message));
  }, []);

  if (error) return <main className="results page"><p className="alert">{error}</p></main>;
  if (!evals) return <main className="results page" />;
  const best = evals[0];
  if (!best) {
    return (
      <main className="results page">
        <h1>No evaluation has been run yet</h1>
        <p className="lead">The README shows how to run one.</p>
      </main>
    );
  }

  const categories = [...new Set(best.results.map((r) => r.category))];
  const all = evals.flatMap((e) => e.results);
  const id = picked || (all.find((r) => r.wrong_payout) ?? all.find((r) => !r.correct) ?? all[0]).id;
  const subject = all.find((r) => r.id === id)!;

  return (
    <main className="results page">
      <header className="hero">
        <Contours />
        <h1>
          {label(best)} gets {percent(best.summary.all.correct)} of {best.summary.all.tickets}{" "}
          tickets right
        </h1>
        <p>
          Each square is one ticket with a known right answer. It counts only if the action, order,
          items and amount all match.
          {evals.every((e) => !e.model) &&
            " No AI model has finished all the tickets yet. The README shows how to run one."}
        </p>
      </header>
      <ul className="legend">
        {Object.entries(VERDICTS).map(([k, text]) => (
          <li key={k}>
            <i className={`cell ${k}`} /> {text}
          </li>
        ))}
      </ul>

      <div className="board">
        <div className="matrix" style={{ "--agents": evals.length } as CSSProperties}>
          <div className="row head">
            <span />
            {evals.map((e) => (
              <div key={label(e)}>
                <h2>{label(e)}</h2>
                <b>
                  <Count to={e.summary.all.correct} show={percent} />
                </b>
              </div>
            ))}
          </div>
          {categories.map((c, row) => (
            <div className="row" key={c}>
              <h3>{sentence(c)}</h3>
              {evals.map((e) => (
                <div className="cells" key={label(e)}>
                  {e.results
                    .filter((r) => r.category === c)
                    .map((r, i) => (
                      <button
                        key={r.id}
                        style={{ animationDelay: `${row * 45 + i * 28}ms` }}
                        className={`cell ${verdict(r)}`}
                        aria-pressed={r.id === id}
                        aria-label={`${r.subject}, ${label(e)}: ${VERDICTS[verdict(r)]}`}
                        title={r.subject}
                        onClick={() => setPicked(r.id)}
                      />
                    ))}
                </div>
              ))}
            </div>
          ))}
        </div>

        <aside className="answer" aria-live="polite">
          <p>
            {sentence(subject.category)} ticket {subject.id}
            {subject.split === "held_out" && ", held out from tuning"}
          </p>
          <h2 key={id}>{subject.subject}</h2>
          <dl key={`${id} answers`}>
            <dt>Right answer</dt>
            <dd>{subject.want.map(outcome).join(" or ")}</dd>
            {evals.map((e) => {
              const r = e.results.find((x) => x.id === id);
              return (
                r && (
                  <div key={label(e)} className={verdict(r)}>
                    <dt>{label(e)}</dt>
                    <dd>{outcome(r.got)}</dd>
                    <dd className="verdict">{VERDICTS[verdict(r)]}</dd>
                  </div>
                )
              );
            })}
          </dl>
          <small>Pick any square to compare the answers.</small>
        </aside>
      </div>

      <h2>The numbers behind it</h2>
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

      {evals.map((e) => {
        const misses = e.results.filter((r) => !r.correct);
        return (
          <details key={label(e)} className="misses">
            <summary>
              {label(e)}: {plural(misses.length, "missed ticket")}
            </summary>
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
                      <td>{sentence(r.category)}</td>
                      <td>
                        {outcome(r.got)}
                        {r.wrong_payout && " (wrong payout)"}
                      </td>
                      <td>{r.want.map(outcome).join(" or ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        );
      })}
    </main>
  );
}
