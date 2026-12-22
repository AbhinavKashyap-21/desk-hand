export type Action =
  | "refund"
  | "store_credit"
  | "replacement"
  | "cancel_order"
  | "reply_only"
  | "escalate";

export type TicketStatus = "new" | "running" | "awaiting_review" | "resolved" | "manual";
export type AgentName = "claude" | "gemini" | "baseline";

export interface TicketRow {
  id: string;
  sender: string;
  subject: string;
  status: TicketStatus;
  customer: string | null;
  action: Action | null;
  amount_cents: number | null;
}

export interface Step {
  id: number;
  kind: "model" | "tool" | "check";
  name: string;
  input: Record<string, unknown> | null;
  output: Record<string, unknown> | null;
  ok: boolean;
  duration_ms: number;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
}

export interface Run {
  id: number;
  agent: AgentName;
  model: string | null;
  status: "running" | "completed" | "failed";
  error: string | null;
  duration_ms: number | null;
  cost_usd: number;
  input_tokens: number;
  output_tokens: number;
  /** A real run from earlier, shown on the public copy instead of calling the model. */
  recorded: number;
  started_at: string;
  steps: Step[];
}

export interface Proposal {
  id: number;
  status: "pending" | "approved" | "rejected" | "blocked" | "superseded";
  source: "agent" | "system";
  needs_manager: boolean;
  action: Action;
  reason: string;
  order_id: string | null;
  items: { sku: string; name: string; quantity: number }[];
  amount_cents: number | null;
  policies: { id: string; title: string }[];
  summary: string;
  reply: string;
}

export interface TicketDetail {
  ticket: { id: string; sender: string; subject: string; body: string; status: TicketStatus };
  customer: { name: string; email: string } | null;
  run: Run | null;
  proposal: Proposal | null;
  runs: RunSummary[];
  audit: { actor: string; event: string; detail: string | null; created_at: string }[];
}

export interface Config {
  agents: { name: AgentName; missing: string | null }[];
  /** Only on a public copy, where each visitor has a private shop and limited live runs. */
  public: {
    live: AgentName[];
    live_runs_left: number;
    recorded: Record<AgentName, string[]>;
  } | null;
  today: string;
  manager_over_cents: number;
}

export interface Summary {
  tickets: number;
  correct: number;
  first_try: number;
  wrong_payouts: number;
  evidence: number | null;
  gave_up: number;
  mean_cost_usd: number;
  total_cost_usd: number;
  median_ms: number;
}

export interface Outcome {
  action: Action;
  order_id?: string | null;
  amount_cents?: number | null;
  // Labels map each sku to a quantity. Proposals list them.
  items?: Record<string, number> | { sku: string; quantity: number }[];
}

export interface Evaluation {
  agent: AgentName;
  model: string | null;
  ran_at: string;
  summary: Record<string, Summary>;
  results: {
    id: string;
    category: string;
    split: "dev" | "held_out";
    subject: string;
    correct: boolean;
    wrong_payout: boolean;
    got: Outcome;
    want: Outcome[];
  }[];
}

export async function api<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    const problem = await response.json().catch(() => null);
    const detail = problem?.detail;
    throw new Error(typeof detail === "string" ? detail : "Something went wrong. Try again.");
  }
  return response.json();
}

/** What the agent's get_order lookup returned. */
export interface OrderFacts {
  order_id: string;
  status: string;
  placed_on: string;
  promised_by: string;
  delivered_on: string | null;
  days_since_delivery: number | null;
  items: {
    sku: string;
    name: string;
    quantity: number;
    unit_price_cents: number;
    final_sale: boolean;
    quantity_already_paid_out: number;
  }[];
  shipping_fee_cents: number;
  total_cents: number;
  already_paid_out_cents: number;
}

/** One finished run, for comparing agents on the same ticket. */
export interface RunSummary {
  id: number;
  agent: AgentName;
  model: string | null;
  duration_ms: number;
  cost_usd: number;
  sent_back: number;
  recorded: number;
  outcome: Outcome;
}

export interface Customer {
  name: string;
  email: string;
  orders: { id: string; status: string; items: { sku: string; name: string; quantity: number }[] }[];
}

export interface Stats {
  decisions: Partial<Record<Proposal["status"], number>>;
  actions: Partial<Record<Action, number>>;
  paid_cents: number;
  caught: { problem: string; times: number }[];
  agents: {
    agent: AgentName;
    model: string | null;
    runs: number;
    median_ms: number;
    mean_cost_usd: number;
    total_cost_usd: number;
    approved: number;
    rejected: number;
    sent_back: number;
  }[];
}
