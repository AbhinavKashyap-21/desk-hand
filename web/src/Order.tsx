import type { OrderFacts, Proposal } from "./api";
import { day, daysBetween, money, plural, sentence } from "./format";
import { Gear } from "./gear";

interface Props {
  order: OrderFacts;
  proposal: Proposal;
  today: string;
}

export function Order({ order: o, proposal, today }: Props) {
  const late = o.delivered_on ? daysBetween(o.promised_by, o.delivered_on) : 0;
  const dates = [
    { label: "Placed", on: o.placed_on, note: "" },
    { label: "Promised", on: o.promised_by, note: "" },
    ...(o.delivered_on
      ? [{ label: "Delivered", on: o.delivered_on, note: late > 0 ? `${plural(late, "day")} late` : "" }]
      : []),
    {
      label: "Today",
      on: today,
      note: o.days_since_delivery === null ? sentence(o.status) : `${plural(o.days_since_delivery, "day")} after`,
    },
  ].sort((a, b) => a.on.localeCompare(b.on));

  return (
    <section className="order">
      <h3>
        Order {o.order_id} <span>
          {o.shipping_fee_cents > 0 && <small>with {money(o.shipping_fee_cents)} shipping </small>}
          {money(o.total_cents)}
        </span>
      </h3>
      <ul>
        {o.items.map((i) => (
          <li key={i.sku} className={proposal.items.some((p) => p.sku === i.sku) ? "chosen" : ""}>
            <Gear name={i.sku} />
            <span>
              {i.quantity > 1 && `${i.quantity} × `}
              {i.name}
              {i.final_sale && <em>Final sale</em>}
              {i.quantity_already_paid_out > 0 && <em>Already paid out</em>}
            </span>
            <span>{money(i.unit_price_cents * i.quantity)}</span>
          </li>
        ))}
      </ul>
      <ol className="dates">
        {dates.map((d) => (
          <li key={d.label} className={d.label.toLowerCase()}>
            <span>{d.label}</span>
            <strong>{day(d.on)}</strong>
            {d.note && <span>{d.note}</span>}
          </li>
        ))}
      </ol>
    </section>
  );
}
