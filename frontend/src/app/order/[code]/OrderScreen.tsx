"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import Orb from "@/components/Orb";
import { cancelOrder, formatRM, OrderStatus, TrackedOrder, trackOrder } from "@/lib/api";

const REFRESH_MS = 10_000; // ask the server again every 10 seconds

const STEPS: { status: OrderStatus; label: string }[] = [
  { status: "waiting", label: "Waiting for the shop" },
  { status: "accepted", label: "Accepted" },
  { status: "preparing", label: "Preparing" },
  { status: "ready", label: "Ready to pick up" },
  { status: "done", label: "Done" },
];

const MESSAGES: Record<OrderStatus, { title: string; text: string }> = {
  waiting: { title: "Waiting for the shop", text: "The shop is checking your order." },
  accepted: { title: "Your order is accepted", text: "The shop will start preparing it soon." },
  preparing: { title: "Your order is being prepared", text: "It won't be long now." },
  ready: { title: "Your order is ready", text: "Come and pick it up. You pay at the shop." },
  done: { title: "Enjoy!", text: "Thank you for your order." },
  rejected: { title: "The shop can't take this order", text: "Sorry about that. You don't need to pay anything." },
  expired: { title: "The shop didn't answer in time", text: "Sorry about that. You don't need to pay anything. You can order again." },
  cancelled: { title: "This order is cancelled", text: "You don't need to pay anything." },
};

/** "1:00 pm", always in Malaysia time, even if the phone is set to another country. */
const timeInMalaysia = (iso: string) =>
  new Date(iso).toLocaleTimeString("en-MY", { timeZone: "Asia/Kuala_Lumpur", hour: "numeric", minute: "2-digit" });

export default function OrderScreen({ code }: { code: string }) {
  // undefined = still loading, null = no order with this code
  const [order, setOrder] = useState<TrackedOrder | null | undefined>(undefined);
  const [error, setError] = useState<string | null>(null);
  const [askCancel, setAskCancel] = useState(false);
  const [cancelling, setCancelling] = useState(false);

  // After these, nothing changes anymore, so we stop asking.
  const finished = order === null || (!!order && ["done", "rejected", "expired", "cancelled"].includes(order.status));

  useEffect(() => {
    if (finished) return;
    let active = true; // LEARN: ignore an answer that arrives after we left the page
    const load = () =>
      trackOrder(code)
        .then((found) => {
          if (!active) return;
          setOrder(found);
          setError(null);
        })
        .catch((err) => active && setError(err instanceof Error ? err.message : "Something went wrong."));
    load();
    const timer = setInterval(load, REFRESH_MS);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [code, finished]);

  async function cancel() {
    setCancelling(true);
    setError(null);
    try {
      setOrder(await cancelOrder(code));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
      // Maybe the shop just started cooking: show the newest status.
      await trackOrder(code).then(setOrder).catch(() => {});
    } finally {
      setCancelling(false);
      setAskCancel(false);
    }
  }

  if (order === null) {
    return (
      <main className="flex flex-1 flex-col items-center justify-center gap-4 p-8 text-center">
        <Orb size={80} />
        <h1 className="font-display text-3xl font-semibold">Order not found</h1>
        <p className="text-muted">Please check the code in your link.</p>
      </main>
    );
  }

  if (order === undefined) {
    return (
      <main className="flex flex-1 flex-col items-center justify-center gap-4 p-8 text-center">
        <Orb size={80} thinking={!error} />
        {error && <p role="alert">{error}</p>}
      </main>
    );
  }

  const message = MESSAGES[order.status];
  const step = STEPS.findIndex((one) => one.status === order.status); // -1 = rejected, expired or cancelled

  return (
    <main className="mx-auto flex w-full max-w-lg flex-1 flex-col gap-6 px-4 py-8">
      <header className="flex flex-col items-center gap-3 text-center">
        <Orb size={72} thinking={!finished} />
        <p className="text-sm text-muted">{order.shop_name}</p>
        <div aria-live="polite" className="flex flex-col gap-1">
          <h1 className="font-display text-3xl font-semibold">{message.title}</h1>
          <p className="text-muted">{message.text}</p>
          {order.status === "waiting" && (
            <p className="text-muted">They will answer before {timeInMalaysia(order.expires_at)}.</p>
          )}
        </div>
        {order.status_reason && (
          <p className="rounded-xl bg-orange-50 px-4 py-3 text-orange-900">The shop says: {order.status_reason}</p>
        )}
      </header>

      {step >= 0 && (
        <ol className="flex flex-col gap-3 rounded-3xl border border-line bg-white p-5">
          {STEPS.map((one, index) => (
            <li
              key={one.status}
              aria-current={index === step ? "step" : undefined}
              className={`flex items-center gap-3 ${index === step ? "font-semibold" : index > step ? "text-muted" : ""}`}
            >
              <span
                aria-hidden="true"
                className={`flex size-7 shrink-0 items-center justify-center rounded-full text-sm ${
                  index <= step ? "bg-accent text-white" : "border border-line"
                }`}
              >
                {index < step ? "✓" : index + 1}
              </span>
              {one.label}
            </li>
          ))}
        </ol>
      )}

      <section aria-label="Your order" className="flex flex-col gap-3 rounded-3xl border border-line bg-white p-5">
        <ul className="flex flex-col gap-2">
          {order.items.map((item, index) => (
            <li key={index} className="flex justify-between gap-4">
              <span className="min-w-0 break-words">{item.quantity} × {item.name}</span>
              <span className="shrink-0">{formatRM(item.price_sen * item.quantity)}</span>
            </li>
          ))}
        </ul>
        <p className="flex justify-between border-t border-line pt-3 font-semibold">
          <span>Total</span>
          <span>{formatRM(order.total_sen)}</span>
        </p>
        <p className="text-sm text-muted">
          Pickup at {timeInMalaysia(order.pickup_at)} · Pay at the shop
          <br />
          Order code: <span className="whitespace-nowrap font-semibold text-ink">{order.code}</span>
        </p>
      </section>

      {error && (
        <p role="alert" className="rounded-xl bg-orange-50 px-4 py-3 text-center text-sm text-orange-900">{error}</p>
      )}

      {order.can_cancel &&
        (askCancel ? (
          <div className="flex flex-col gap-3 rounded-3xl border border-line bg-white p-5 text-center">
            <p className="font-semibold">Cancel this order?</p>
            <div className="flex gap-3">
              <button type="button" onClick={() => setAskCancel(false)} disabled={cancelling} className="min-h-12 flex-1 rounded-full border border-line font-semibold">
                Keep it
              </button>
              <button type="button" onClick={cancel} disabled={cancelling} className="min-h-12 flex-1 rounded-full bg-ink font-semibold text-white disabled:opacity-50">
                {cancelling ? "Cancelling…" : "Yes, cancel"}
              </button>
            </div>
          </div>
        ) : (
          <button type="button" onClick={() => setAskCancel(true)} className="min-h-12 rounded-full border border-line bg-white font-semibold">
            Cancel order
          </button>
        ))}

      <Link href={`/chat/${order.shop_slug}`} className="flex min-h-11 items-center justify-center font-semibold text-accent">
        Ask {order.shop_name} a question
      </Link>
    </main>
  );
}
