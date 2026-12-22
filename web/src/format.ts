import type { Action, AgentName, Config, Outcome, TicketStatus } from "./api";

export const money = (cents: number) =>
  (cents / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });

export const cost = (usd: number) => (usd === 0 ? "$0" : `$${usd.toFixed(usd < 0.01 ? 4 : 3)}`);

export const duration = (ms: number) => (ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1)} s`);

export const percent = (share: number) => `${Math.round(share * 100)}%`;

/** "2026-12-15" to "15 Dec". The time keeps the day the same in every time zone. */
export const day = (date: string) =>
  new Date(`${date}T12:00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "short" });

export const daysBetween = (from: string, to: string) =>
  Math.round((Date.parse(to) - Date.parse(from)) / 86_400_000);

export const plural = (n: number, noun: string) => `${n} ${noun}${n === 1 ? "" : "s"}`;

export const sentence = (key: string) =>
  key.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());

export const AGENTS: Record<AgentName, string> = {
  claude: "Claude",
  gemini: "Gemini",
  baseline: "keyword baseline",
};

/** "gemini-3.5-flash-lite" to "Gemini 3.5 Flash-Lite", and "claude-opus-5-6" to "Claude Opus 5.6". */
export const modelName = (id: string | null) =>
  id === null
    ? "Keyword baseline"
    : id
        .replace(/-(\d+)-(\d+)$/, " $1.$2")
        .replace(/^(\w+)-([\d.]+)-/, "$1 $2 ")
        .replace(/^(claude)-/, "$1 ")
        .replace(/\b[a-z]/g, (c) => c.toUpperCase());

/** Why an agent cannot run on this ticket now, or null if it can. A written ticket has no id yet. */
export function blocked(config: Config, agent: AgentName, ticket?: string): string | null {
  const missing = config.agents.find((a) => a.name === agent)?.missing ?? null;
  if (missing || !config.public || agent === "baseline") return missing;
  const { live, live_runs_left, recorded } = config.public;
  if (live.includes(agent) && live_runs_left > 0) return null;
  if (ticket && recorded[agent].includes(ticket)) return null;
  return live.includes(agent)
    ? `Your live ${AGENTS[agent]} runs for today are used up.`
    : `${AGENTS[agent]} has no recorded run for this ticket.`;
}

export const ACTIONS: Record<Action, string> = {
  refund: "Refund",
  store_credit: "Store credit",
  replacement: "Replacement",
  cancel_order: "Cancel order",
  reply_only: "Reply only",
  escalate: "Escalate",
};

export const STATUSES: Record<TicketStatus, string> = {
  new: "New",
  running: "Working",
  awaiting_review: "Needs review",
  resolved: "Resolved",
  manual: "With a specialist",
};

export function outcome(o: Outcome): string {
  const amount = o.amount_cents ? ` ${money(o.amount_cents)}` : "";
  if (o.action !== "replacement") return `${ACTIONS[o.action]}${amount}`;
  const items = Array.isArray(o.items)
    ? o.items.map((i) => [i.sku, i.quantity])
    : Object.entries(o.items ?? {});
  return `Replacement ${items.map(([sku, n]) => `${n} × ${sku}`).join(", ")}`;
}
