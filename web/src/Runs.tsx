import type { RunSummary } from "./api";
import { cost, duration, modelName, outcome, plural } from "./format";

interface Props {
  runs: RunSummary[];
  current: number | undefined;
  onPick: (id: number) => void;
}

/** Every run on the ticket, side by side. Picking one opens its steps. */
export function Runs({ runs, current, onPick }: Props) {
  const latest = new Map(runs.map((r) => [r.agent, r]));
  const answers = new Set([...latest.values()].map((r) => JSON.stringify(answer(r))));
  return (
    <section className="runs">
      <h2>
        {latest.size < 2
          ? "Earlier runs"
          : answers.size === 1
            ? "The agents agree"
            : "The agents disagree"}
      </h2>
      <div>
        {runs.toReversed().map((r) => (
          <button key={r.id} aria-pressed={r.id === current} onClick={() => onPick(r.id)}>
            <span>
              {modelName(r.model)}
              {!!r.recorded && ", recorded"}
            </span>
            <strong>
              <i className={`dot ${r.outcome.action}`} />
              {outcome(r.outcome)}
            </strong>
            <span>
              {duration(r.duration_ms)}, {cost(r.cost_usd)}
              {r.sent_back > 0 && `, sent back ${plural(r.sent_back, "time")}`}
            </span>
          </button>
        ))}
      </div>
    </section>
  );
}

const answer = ({ outcome: o }: RunSummary) => [
  o.action,
  o.order_id,
  o.amount_cents,
  Array.isArray(o.items) ? o.items.map((i) => `${i.sku} ${i.quantity}`).sort() : [],
];
