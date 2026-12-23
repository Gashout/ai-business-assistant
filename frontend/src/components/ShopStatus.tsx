"use client";

import { useState } from "react";

import { saveSettings, ShopSettings } from "@/lib/api";

type Props = {
  slug: string;
  adminKey: string;
  settings: ShopSettings;
  onSaved: (settings: ShopSettings) => void;
  onOpenHours: () => void;
};

/** One line on top of the Orders tab: can customers order right now? */
export default function ShopStatus({ slug, adminKey, settings, onSaved, onOpenHours }: Props) {
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const noHours = settings.hours.length === 0;
  const text = noHours
    ? { icon: "🕐", title: "Set your opening hours first", more: "Customers can't order until Pearl knows when you are open." }
    : settings.orders_paused
      ? { icon: "⏸️", title: "Orders are paused", more: "Customers can't order until you start again." }
      : settings.taking_orders
        ? { icon: "🟢", title: "You are taking orders", more: "Too busy? You can pause new orders." }
        : { icon: "🌙", title: "Closed for orders now", more: "Orders start again at your next opening time." };

  async function togglePause() {
    setSaving(true);
    setError(null);
    try {
      onSaved(await saveSettings(slug, adminKey, { orders_paused: !settings.orders_paused }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <section aria-label="Shop status" className="flex flex-wrap items-center justify-between gap-4 rounded-3xl border border-line bg-white p-5">
      <div className="min-w-0" aria-live="polite">
        <p className="text-lg font-semibold">{text.icon} {text.title}</p>
        <p className="text-muted">{text.more}</p>
        {error && <p role="alert" className="text-sm text-orange-900">{error}</p>}
      </div>
      {noHours ? (
        <button type="button" onClick={onOpenHours} className="min-h-12 rounded-full bg-accent px-6 font-semibold text-white">
          Set opening hours
        </button>
      ) : (
        <button
          type="button"
          onClick={togglePause}
          disabled={saving}
          className={`min-h-12 rounded-full px-6 font-semibold disabled:opacity-50 ${
            settings.orders_paused ? "bg-accent text-white" : "border border-line"
          }`}
        >
          {settings.orders_paused ? "Start orders again" : "Pause orders"}
        </button>
      )}
    </section>
  );
}
