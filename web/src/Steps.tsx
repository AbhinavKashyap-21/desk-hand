import type { Run, Step } from "./api";
import { cost, duration } from "./format";

const NAMES: Record<string, string> = {
  find_customer: "Looked up the customer",
  list_orders: "Listed their orders",
  get_order: "Opened order",
  track_shipment: "Checked tracking for",
  search_policies: "Searched policies for",
};

function title(s: Step): string {
  if (s.kind === "model") return "The model chose the next step";
  if (s.kind === "check") return s.ok ? "Proposal passed the rule check" : "Rule check sent it back";
  const about = s.input?.order_id ?? (s.input?.query ? `“${s.input.query}”` : "");
  return `${NAMES[s.name] ?? s.name} ${about}`.trim();
}

function note(s: Step): string {
  if (s.ok) return "";
  const { problems, error, stop_reason } = s.output ?? {};
  if (Array.isArray(problems)) return problems.join(" ");
  return String(error ?? `Stopped: ${stop_reason}`);
}

export function Steps({ run }: { run: Run | null }) {
  if (!run) {
    return (
      <aside className="steps">
        <h2>Run steps</h2>
        <p>Run an agent to see each lookup, model call and rule check here.</p>
      </aside>
    );
  }
  const longest = Math.max(1, ...run.steps.map((s) => s.duration_ms));
  return (
    <aside className="steps">
      <h2>Run steps</h2>
      <p className="agent">{run.model ?? "Keyword baseline, no model"}</p>
      {run.duration_ms !== null && (
        <dl>
          <div>
            <dt>Cost</dt>
            <dd>{cost(run.cost_usd)}</dd>
          </div>
          <div>
            <dt>Time</dt>
            <dd>{duration(run.duration_ms)}</dd>
          </div>
          <div>
            <dt>Tokens</dt>
            <dd>{(run.input_tokens + run.output_tokens).toLocaleString("en-US")}</dd>
          </div>
        </dl>
      )}
      <ol>
        {run.steps.map((s) => (
          <li key={s.id} className={`${s.kind} ${s.ok ? "" : "failed"}`}>
            <details>
              <summary>
                <span>{title(s)}</span>
                <span className="meta">
                  {s.kind === "model" && `${cost(s.cost_usd)} · `}
                  {duration(s.duration_ms)}
                </span>
                <span className="bar" style={{ width: `${(s.duration_ms / longest) * 100}%` }} />
                {note(s) && <span className="note">{note(s)}</span>}
              </summary>
              <pre>{JSON.stringify({ input: s.input, output: s.output }, null, 2)}</pre>
            </details>
          </li>
        ))}
      </ol>
    </aside>
  );
}
