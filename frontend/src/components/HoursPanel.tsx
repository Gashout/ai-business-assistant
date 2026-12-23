"use client";

import { FormEvent, useState } from "react";

import { ClosedDay, saveSettings, ShopSettings } from "@/lib/api";

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
const LAST_ORDER = [0, 15, 30, 45, 60];

type Day = { open: boolean; opens_at: string; closes_at: string };

type Props = {
  slug: string;
  adminKey: string;
  settings: ShopSettings;
  onSaved: (settings: ShopSettings) => void;
};

export default function HoursPanel({ slug, adminKey, settings, onSaved }: Props) {
  // The form keeps its own copy, so nothing changes for customers until the owner presses Save.
  const [week, setWeek] = useState<Day[]>(() =>
    DAYS.map((_, weekday) => {
      const saved = settings.hours.find((day) => day.weekday === weekday);
      return { open: !!saved, opens_at: saved?.opens_at ?? "08:00", closes_at: saved?.closes_at ?? "18:00" };
    }),
  );
  const [closedDays, setClosedDays] = useState<ClosedDay[]>(settings.closed_days);
  const [lastOrder, setLastOrder] = useState(settings.last_order_minutes);
  const [mode, setMode] = useState(settings.order_mode);
  const [newDay, setNewDay] = useState("");
  const [newReason, setNewReason] = useState("");
  const [status, setStatus] = useState<"idle" | "changed" | "saving" | "saved">("idle");
  const [error, setError] = useState<string | null>(null);

  function change(weekday: number, changes: Partial<Day>) {
    setWeek(week.map((day, index) => (index === weekday ? { ...day, ...changes } : day)));
    setStatus("changed");
  }

  function addClosedDay() {
    if (!newDay) return;
    const others = closedDays.filter((closed) => closed.day !== newDay);
    setClosedDays([...others, { day: newDay, reason: newReason.trim() }].sort((a, b) => a.day.localeCompare(b.day)));
    setNewDay("");
    setNewReason("");
    setStatus("changed");
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    setStatus("saving");
    setError(null);
    try {
      onSaved(
        await saveSettings(slug, adminKey, {
          hours: week.flatMap((day, weekday) =>
            day.open ? [{ weekday, opens_at: day.opens_at, closes_at: day.closes_at }] : [],
          ),
          closed_days: closedDays,
          last_order_minutes: lastOrder,
          order_mode: mode,
        }),
      );
      setStatus("saved");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
      setStatus("changed");
    }
  }

  return (
    <form onSubmit={save} className="flex max-w-3xl flex-col gap-6">
      <fieldset className="rounded-3xl border border-line bg-white p-5">
        <legend className="sr-only">Opening hours</legend>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-xl font-semibold">When are you open?</h2>
          <button
            type="button"
            onClick={() => {
              setWeek(DAYS.map(() => ({ ...week[0] })));
              setStatus("changed");
            }}
            className="min-h-11 font-semibold text-accent"
          >
            Copy Monday to every day
          </button>
        </div>
        <ul className="mt-2 flex flex-col divide-y divide-line">
          {week.map((day, weekday) => (
            <li key={weekday} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-3">
              <label className="flex min-h-11 w-36 items-center gap-3 font-semibold">
                <input
                  type="checkbox"
                  checked={day.open}
                  onChange={(event) => change(weekday, { open: event.target.checked })}
                  className="size-5 accent-accent"
                />
                {DAYS[weekday]}
              </label>
              {day.open ? (
                <div className="flex flex-wrap items-center gap-2">
                  <input
                    type="time"
                    required
                    aria-label={`${DAYS[weekday]} opens at`}
                    value={day.opens_at}
                    onChange={(event) => change(weekday, { opens_at: event.target.value })}
                    className="min-h-11 rounded-xl border border-line bg-ground px-3"
                  />
                  <span>to</span>
                  <input
                    type="time"
                    required
                    aria-label={`${DAYS[weekday]} closes at`}
                    value={day.closes_at}
                    onChange={(event) => change(weekday, { closes_at: event.target.value })}
                    className="min-h-11 rounded-xl border border-line bg-ground px-3"
                  />
                  {day.opens_at === day.closes_at ? (
                    <span className="text-sm text-muted">Open 24 hours</span>
                  ) : (
                    day.closes_at < day.opens_at && <span className="text-sm text-muted">Closes the next day</span>
                  )}
                </div>
              ) : (
                <span className="text-muted">Closed</span>
              )}
            </li>
          ))}
        </ul>
        <label className="mt-2 flex flex-wrap items-center gap-3 border-t border-line pt-4">
          <span className="font-semibold">Last order</span>
          <select
            value={lastOrder}
            onChange={(event) => {
              setLastOrder(Number(event.target.value));
              setStatus("changed");
            }}
            className="min-h-11 rounded-xl border border-line bg-ground px-3"
          >
            {[...new Set([...LAST_ORDER, lastOrder])].map((minutes) => (
              <option key={minutes} value={minutes}>
                {minutes === 0 ? "At closing time" : `${minutes} minutes before closing`}
              </option>
            ))}
          </select>
        </label>
      </fieldset>

      <section aria-labelledby="closed-days" className="flex flex-col gap-3 rounded-3xl border border-line bg-white p-5">
        <h2 id="closed-days" className="text-xl font-semibold">Special closed days</h2>
        <p className="text-muted">For example Hari Raya, Chinese New Year or Deepavali.</p>
        {closedDays.length > 0 && (
          <ul className="flex flex-col divide-y divide-line">
            {closedDays.map((closed) => (
              <li key={closed.day} className="flex items-center justify-between gap-3 py-2">
                <span className="min-w-0 break-words">
                  <strong>{niceDate(closed.day)}</strong> {closed.reason}
                </span>
                <button
                  type="button"
                  aria-label={`Remove ${niceDate(closed.day)}`}
                  onClick={() => {
                    setClosedDays(closedDays.filter((one) => one.day !== closed.day));
                    setStatus("changed");
                  }}
                  className="min-h-11 shrink-0 px-2 font-semibold text-muted"
                >
                  Remove
                </button>
              </li>
            ))}
          </ul>
        )}
        <div className="flex flex-wrap gap-3">
          <input
            type="date"
            aria-label="Closed day"
            value={newDay}
            onChange={(event) => setNewDay(event.target.value)}
            className="min-h-11 rounded-xl border border-line bg-ground px-3"
          />
          <input
            aria-label="Reason (you can leave this empty)"
            placeholder="Reason, like Hari Raya"
            value={newReason}
            maxLength={80}
            onChange={(event) => setNewReason(event.target.value)}
            className="min-h-11 min-w-0 flex-1 basis-44 rounded-xl border border-line bg-ground px-3"
          />
          <button type="button" onClick={addClosedDay} disabled={!newDay} className="min-h-11 rounded-full border border-line px-5 font-semibold disabled:opacity-40">
            Add day
          </button>
        </div>
      </section>

      <fieldset className="rounded-3xl border border-line bg-white p-5">
        <legend className="sr-only">New orders</legend>
        <h2 className="text-xl font-semibold">When a new order comes</h2>
        <div className="mt-3 flex flex-col gap-3">
          {(
            [
              ["approve", "I accept each order myself", "You have 15 minutes to answer. Good for most shops."],
              ["auto", "Accept every order automatically", "The customer gets a yes right away."],
            ] as const
          ).map(([value, title, more]) => (
            <label key={value} className={`flex cursor-pointer gap-3 rounded-2xl border p-4 ${mode === value ? "border-accent" : "border-line"}`}>
              <input
                type="radio"
                name="mode"
                checked={mode === value}
                onChange={() => {
                  setMode(value);
                  setStatus("changed");
                }}
                className="mt-1 size-5 shrink-0 accent-accent"
              />
              <span>
                <span className="block font-semibold">{title}</span>
                <span className="block text-muted">{more}</span>
              </span>
            </label>
          ))}
        </div>
      </fieldset>

      <div className="sticky bottom-0 flex flex-wrap items-center gap-4 bg-ground py-4">
        <button type="submit" disabled={status === "saving"} className="min-h-12 rounded-full bg-accent px-8 font-semibold text-white disabled:opacity-50">
          {status === "saving" ? "Saving…" : "Save"}
        </button>
        <p aria-live="polite" className="text-[15px]">
          {status === "changed" && <span className="text-muted">You have changes that are not saved.</span>}
          {status === "saved" && <span className="font-semibold text-green-800">Saved ✓</span>}
        </p>
        {error && <p role="alert" className="text-sm text-orange-900">{error}</p>}
      </div>
    </form>
  );
}

/** "2026-12-25" -> "Fri, 25 Dec 2026" */
function niceDate(day: string) {
  // LEARN: "2026-12-25" means midnight UTC. We also SHOW it in UTC, so the day never moves.
  return new Date(day).toLocaleDateString("en-GB", { timeZone: "UTC", weekday: "short", day: "numeric", month: "short", year: "numeric" });
}
