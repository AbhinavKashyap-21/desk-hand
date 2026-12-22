import { type CSSProperties, useEffect, useState } from "react";
import type { Run, Step } from "./api";
import { cost, day, duration, modelName, plural, sentence } from "./format";

const NAMES: Record<string, string> = {
  find_customer: "Looked up the customer",
  list_orders: "Listed their orders",
  get_order: "Opened order",
  track_shipment: "Checked tracking for",
  search_policies: "Searched policies for",
};

function title(s: Step): string {
  if (s.kind === "model") return "Decided what to do next";
  if (s.kind === "check") return s.ok ? "Proposal passed the rule check" : "Rule check sent it back";
  const about = s.input?.order_id ?? (s.input?.query ? `“${s.input.query}”` : "");
  return `${NAMES[s.name] ?? s.name} ${about}`.trim();
}

/** One line on what a step found, taken from its recorded output. */
function finding(s: Step): string {
  // Each tool has its own shape, and an older run may lack a field.
  const out = (s.output ?? {}) as Record<string, any>;
  if (Array.isArray(out.problems)) return out.problems.join(" ");
  if (out.error) return String(out.error);
  if (s.kind === "model") return s.ok ? "" : `Stopped: ${out.stop_reason}`;
  switch (s.name) {
    case "find_customer":
      return out.found
        ? `${out.name}, ${plural(out.refunds_in_last_90_days ?? 0, "refund")} in 90 days`
        : "Not a known customer";
    case "list_orders":
      return plural(out.orders?.length ?? 0, "order");
    case "get_order":
      return out.days_since_delivery == null
        ? sentence(out.status ?? "")
        : `Delivered ${plural(out.days_since_delivery, "day")} ago`;
    case "track_shipment":
      return out.last_scan ? `${out.last_scan}, ${plural(out.days_since_last_scan, "day")} ago` : (out.note ?? "");
    case "search_policies":
      return (out.sections ?? []).map((x: { id: string }) => x.id).join(", ") || "Nothing found";
    default:
      return "";
  }
}

function Elapsed() {
  const [start] = useState(Date.now);
  const [now, setNow] = useState(start);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 100);
    return () => clearInterval(timer);
  }, []);
  return <>{((now - start) / 1000).toFixed(1)} s</>;
}

export function Steps({ run: recorded, running: live }: { run: Run | null; running: boolean }) {
  // During a replay, how many recorded steps have been played.
  const [played, setPlayed] = useState<number | null>(null);
  const next = played === null ? undefined : recorded?.steps[played];

  useEffect(() => {
    if (played === null) return;
    // Quick steps are slowed down enough to read, and long waits are shortened.
    const wait = next ? Math.min(1500, Math.max(450, next.duration_ms)) : 500;
    const timer = setTimeout(() => setPlayed(next ? played + 1 : null), wait);
    return () => clearTimeout(timer);
  }, [played, next]);

  const running = live || played !== null;
  const run =
    recorded && played !== null ? { ...recorded, steps: recorded.steps.slice(0, played) } : recorded;
  if (!run) {
    return (
      <aside className="steps empty">
        <h2>Nothing to check yet</h2>
        <p>Every lookup, model call and rule check will be listed here, with its time and cost.</p>
      </aside>
    );
  }
  const total = Math.max(1, run.steps.reduce((sum, s) => sum + s.duration_ms, 0));
  let before = 0;
  return (
    <aside className="steps">
      <div className="title">
        <h2>How it got there</h2>
        {!live && (
          <button className="quiet" onClick={() => setPlayed(played === null ? 0 : null)}>
            {played === null ? "Replay" : "Stop"}
          </button>
        )}
      </div>
      <p className="agent">
        {modelName(run.model)}
        {!!run.recorded && `, recorded on ${day(run.started_at.slice(0, 10))}`}
      </p>
      <dl>
        <div>
          <dt>Time</dt>
          <dd>{live ? (
              <Elapsed />
            ) : (
              duration(played === null ? (run.duration_ms ?? total) : played && total)
            )}</dd>
        </div>
        <div>
          <dt>Cost</dt>
          <dd>{cost(running ? run.steps.reduce((sum, s) => sum + s.cost_usd, 0) : run.cost_usd)}</dd>
        </div>
        <div>
          <dt>Tokens</dt>
          <dd>
            {run.steps
              .reduce((sum, s) => sum + s.input_tokens + s.output_tokens, 0)
              .toLocaleString("en-US")}
          </dd>
        </div>
      </dl>
      {run.error && <p className="alert">{run.error}</p>}
      <ol>
        {run.steps.map((s, i) => {
          const left = (before / total) * 100;
          before += s.duration_ms;
          return (
            <li
              key={s.id}
              className={`${s.kind} ${s.ok ? "" : "failed"}`}
              style={{ "--i": live ? 0 : i } as CSSProperties}
            >
              <details>
                <summary>
                  <span className="name">{title(s)}</span>
                  <span className="time">{duration(s.duration_ms)}</span>
                  {finding(s) && <span className="finding">{finding(s)}</span>}
                  {!running && (
                    <span className="lane">
                      <i style={{ left: `${left}%`, width: `${(s.duration_ms / total) * 100}%` }} />
                    </span>
                  )}
                </summary>
                {s.kind === "model" && (
                  <p>
                    {s.input_tokens.toLocaleString("en-US")} tokens in,{" "}
                    {s.output_tokens.toLocaleString("en-US")} out, {cost(s.cost_usd)}
                  </p>
                )}
                <pre>{JSON.stringify({ input: s.input, output: s.output }, null, 2)}</pre>
              </details>
            </li>
          );
        })}
        {running && (
          <li className="now">
            <span className="name">Working</span>
          </li>
        )}
      </ol>
    </aside>
  );
}
