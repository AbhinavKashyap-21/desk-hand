import type { Action, Outcome, TicketStatus } from "./api";

export const money = (cents: number) =>
  (cents / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });

export const cost = (usd: number) => (usd === 0 ? "$0" : `$${usd.toFixed(usd < 0.01 ? 4 : 3)}`);

export const duration = (ms: number) => (ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1)} s`);

export const percent = (share: number) => `${Math.round(share * 100)}%`;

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
