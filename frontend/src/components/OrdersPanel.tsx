"use client";

import Link from "next/link";
import { useState } from "react";

import { formatRM, moveOrder, OrderStatus, OwnerOrder } from "@/lib/api";
import { timeInMalaysia } from "@/lib/format";

// One clear button for each step: what the owner does next.
const NEXT: Partial<Record<OrderStatus, { status: OrderStatus; button: string }>> = {
  waiting: { status: "accepted", button: "Accept order" },
  accepted: { status: "preparing", button: "Start preparing" },
  preparing: { status: "ready", button: "It's ready" },
  ready: { status: "done", button: "Picked up and paid" },
};

const LABELS: Record<OrderStatus, string> = {
  waiting: "New",
  accepted: "Accepted",
  preparing: "Preparing",
  ready: "Ready to pick up",
  done: "Done",
  rejected: "Rejected",
  expired: "No answer in time",
  cancelled: "Cancelled",
};

type Props = {
  slug: string;
  adminKey: string;
  orders: OwnerOrder[] | null;
  error: string | null;
  soundOn: boolean;
  onToggleSound: () => void;
  onChanged: () => Promise<void>;
};

export default function OrdersPanel({ slug, adminKey, orders, error, soundOn, onToggleSound, onChanged }: Props) {
  if (orders === null) return <p className="text-muted">{error ?? "Loading your orders…"}</p>;

  // Oldest first: the customer who waited longest is on top.
  const oldestFirst = [...orders].reverse();
  const waiting = oldestFirst.filter((order) => order.status === "waiting");
  const working = oldestFirst.filter((order) => ["accepted", "preparing", "ready"].includes(order.status));
  const finished = orders.filter((order) => !NEXT[order.status]);
  const card = (order: OwnerOrder) => (
    <OrderCard key={order.id} order={order} slug={slug} adminKey={adminKey} onChanged={onChanged} />
  );

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-muted">New orders appear here by themselves.</p>
        <button
          type="button"
          aria-pressed={soundOn}
          onClick={onToggleSound}
          className="min-h-11 rounded-full border border-line bg-white px-5 text-[15px] font-semibold"
        >
          {soundOn ? "🔔 Sound is on" : "🔕 Turn on sound"}
        </button>
      </div>

      {error && <p role="alert" className="rounded-2xl bg-orange-50 px-4 py-3 text-sm text-orange-900">{error}</p>}

      <section aria-labelledby="new-orders" className="flex flex-col gap-4">
        <h2 id="new-orders" className="text-xl font-semibold">New orders ({waiting.length})</h2>
        {waiting.length === 0 ? (
          <p className="rounded-3xl border border-dashed border-line p-6 text-center text-muted">No new orders right now.</p>
        ) : (
          <ul className="grid items-start gap-4 md:grid-cols-2">{waiting.map(card)}</ul>
        )}
      </section>

      {working.length > 0 && (
        <section aria-labelledby="working-orders" className="flex flex-col gap-4">
          <h2 id="working-orders" className="text-xl font-semibold">You are working on ({working.length})</h2>
          <ul className="grid items-start gap-4 md:grid-cols-2">{working.map(card)}</ul>
        </section>
      )}

      {finished.length > 0 && (
        <details>
          <summary className="min-h-11 cursor-pointer text-xl font-semibold">Finished ({finished.length})</summary>
          <ul className="mt-2 flex flex-col divide-y divide-line rounded-3xl border border-line bg-white px-5">
            {finished.map((order) => (
              <li key={order.id} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 py-3">
                <span className="min-w-0 break-words">
                  <strong>{order.customer_name}</strong> · {formatRM(order.total_sen)}
                  <span className="block text-sm text-muted">{order.code}</span>
                </span>
                <span className="text-sm text-muted">{LABELS[order.status]}</span>
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

function OrderCard({ order, slug, adminKey, onChanged }: { order: OwnerOrder } & Pick<Props, "slug" | "adminKey" | "onChanged">) {
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sayNo, setSayNo] = useState(false); // the "reject / cancel" box is open
  const [reason, setReason] = useState("");

  const isNew = order.status === "waiting";
  const next = NEXT[order.status];
  const no = isNew ? { status: "rejected" as const, button: "Reject" } : { status: "cancelled" as const, button: "Cancel order" };

  async function move(status: OrderStatus, why = "") {
    setSaving(true);
    setError(null);
    try {
      await moveOrder(slug, adminKey, order.id, status, why);
      setSayNo(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
    }
    await onChanged(); // show the newest status, whether it worked or not
    setSaving(false);
  }

  return (
    <li className={`flex flex-col gap-4 rounded-3xl border bg-white p-5 ${isNew ? "border-accent" : "border-line"}`}>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="break-words text-lg font-semibold">{order.customer_name}</p>
          <a href={`tel:${order.customer_phone}`} className="text-[15px] text-accent">{order.customer_phone}</a>
        </div>
        <span className={`shrink-0 rounded-full px-3 py-1 text-sm font-semibold ${isNew ? "bg-accent text-white" : "bg-accent-soft text-accent"}`}>
          {LABELS[order.status]}
        </span>
      </div>

      <ul className="flex flex-col gap-1 text-[17px]">
        {order.items.map((item, index) => (
          <li key={index} className="break-words"><strong>{item.quantity} ×</strong> {item.name}</li>
        ))}
      </ul>
      {order.note && <p className="break-words rounded-xl bg-orange-50 px-3 py-2 text-orange-900">Note: {order.note}</p>}

      <p className="flex flex-wrap justify-between gap-2 border-t border-line pt-3">
        <span>Pickup at <strong>{timeInMalaysia(order.pickup_at)}</strong></span>
        <strong>{formatRM(order.total_sen)}</strong>
      </p>

      {error && <p role="alert" className="text-sm text-orange-900">{error}</p>}

      {sayNo ? (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            void move(no.status, reason);
          }}
          className="flex flex-col gap-3"
        >
          <label htmlFor={`reason-${order.id}`} className="text-sm font-semibold">
            Tell the customer why{isNew ? " (you can leave this empty)" : ""}
          </label>
          <input
            id={`reason-${order.id}`}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            required={!isNew}
            maxLength={200}
            placeholder="Sorry, we ran out of bread"
            className="input"
          />
          <div className="flex gap-3">
            <button type="button" onClick={() => setSayNo(false)} disabled={saving} className="min-h-12 flex-1 rounded-full border border-line font-semibold">
              Go back
            </button>
            <button type="submit" disabled={saving} className="min-h-12 flex-1 rounded-full bg-ink font-semibold text-white disabled:opacity-50">
              {no.button}
            </button>
          </div>
        </form>
      ) : (
        <div className="flex flex-col gap-2">
          {isNew && <p className="text-sm text-muted">Please answer before {timeInMalaysia(order.expires_at)}.</p>}
          {next && (
            <button type="button" onClick={() => move(next.status)} disabled={saving} className="min-h-12 rounded-full bg-accent font-semibold text-white disabled:opacity-50">
              {saving ? "Saving…" : next.button}
            </button>
          )}
          <button type="button" onClick={() => setSayNo(true)} disabled={saving} className="min-h-11 rounded-full font-semibold text-muted hover:bg-black/5">
            {no.button}
          </button>
        </div>
      )}

      <Link href={`/order/${order.code}`} target="_blank" className="flex min-h-11 items-center justify-center text-sm font-semibold text-accent">
        See what the customer sees ↗
      </Link>
    </li>
  );
}
