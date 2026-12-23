"use client";

import { FormEvent, useEffect, useState } from "react";

import Orb from "@/components/Orb";
import {
  addMenuItem,
  deleteMenuItem,
  getMenu,
  MenuItem,
  parseRM,
  publishMenu,
  readMenuFromDocuments,
  updateMenuItem,
} from "@/lib/api";

// The owner's menu editor. Flow "B + A":
//   B) Pearl reads the PDFs and suggests items (drafts)  ->  the owner checks and publishes
//   A) the owner can always add, edit, hide (sold out) or delete items by hand

type Props = { slug: string; adminKey: string; hasDocuments: boolean };

export default function MenuEditor({ slug, adminKey, hasDocuments }: Props) {
  const [items, setItems] = useState<MenuItem[] | null>(null); // null = loading
  const [busy, setBusy] = useState<"reading" | "publishing" | null>(null);
  const [message, setMessage] = useState<{ kind: "ok" | "error"; text: string } | null>(null);

  useEffect(() => {
    getMenu(slug, adminKey)
      .then(setItems)
      .catch((err) => setMessage({ kind: "error", text: err.message }));
  }, [slug, adminKey]);

  const drafts = items?.filter((item) => !item.published) ?? [];

  async function reload() {
    setItems(await getMenu(slug, adminKey));
  }

  async function handleRead() {
    setBusy("reading");
    setMessage(null);
    try {
      const { drafts: found } = await readMenuFromDocuments(slug, adminKey);
      await reload();
      setMessage(
        found > 0
          ? { kind: "ok", text: `Pearl found ${found} items. Check the names and prices, then publish.` }
          : { kind: "error", text: "Pearl found no items with a clear price. Add them by hand below." },
      );
    } catch (err) {
      setMessage({ kind: "error", text: err instanceof Error ? err.message : "Something went wrong." });
    } finally {
      setBusy(null);
    }
  }

  async function handlePublish() {
    setBusy("publishing");
    try {
      const { published } = await publishMenu(slug, adminKey);
      await reload();
      setMessage({ kind: "ok", text: `${published} items are live. Customers can see them now.` });
    } catch (err) {
      setMessage({ kind: "error", text: err instanceof Error ? err.message : "Something went wrong." });
    } finally {
      setBusy(null);
    }
  }

  function replaceItem(updated: MenuItem) {
    setItems((current) => current?.map((item) => (item.id === updated.id ? updated : item)) ?? null);
  }

  async function removeItem(id: number) {
    try {
      await deleteMenuItem(slug, adminKey, id);
      setItems((current) => current?.filter((item) => item.id !== id) ?? null);
    } catch (err) {
      setMessage({ kind: "error", text: err instanceof Error ? err.message : "Could not delete." });
    }
  }

  // Group items by category, like a real menu.
  const groups = new Map<string, MenuItem[]>();
  for (const item of items ?? []) {
    const key = item.category || "Other";
    groups.set(key, [...(groups.get(key) ?? []), item]);
  }

  return (
    <section className="flex flex-col gap-5">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 className="text-2xl font-semibold">Your menu</h2>
          <p className="text-[15px] text-muted">Pearl uses these exact prices for orders. It never makes up a price.</p>
        </div>
        <button
          type="button"
          onClick={handleRead}
          disabled={!hasDocuments || busy !== null}
          title={hasDocuments ? undefined : "Upload a PDF with your menu first"}
          className="flex min-h-12 items-center gap-2 rounded-full bg-accent px-6 font-semibold text-white disabled:opacity-40"
        >
          {busy === "reading" ? <Orb size={20} thinking /> : <span aria-hidden="true">✨</span>}
          {busy === "reading" ? "Pearl is reading…" : "Read menu from my PDFs"}
        </button>
      </div>

      <div aria-live="polite">
        {message && (
          <p
            role={message.kind === "error" ? "alert" : undefined}
            className={`rounded-2xl px-4 py-3 text-sm ${message.kind === "ok" ? "bg-green-50 text-green-900" : "bg-orange-50 text-orange-900"}`}
          >
            {message.text}
          </p>
        )}
      </div>

      {drafts.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-accent-soft px-5 py-4">
          <p className="text-[15px]">
            <strong>{drafts.length} drafts</strong> from Pearl. Customers can&apos;t see them until you publish.
          </p>
          <button
            type="button"
            onClick={handlePublish}
            disabled={busy !== null}
            className="min-h-11 rounded-full bg-ink px-5 font-semibold text-white disabled:opacity-40"
          >
            {busy === "publishing" ? "Publishing…" : `Publish ${drafts.length} items`}
          </button>
        </div>
      )}

      <AddItemForm slug={slug} adminKey={adminKey} onAdded={(item) => setItems((current) => [...(current ?? []), item])} />

      {items === null ? (
        <p className="text-sm text-muted">Loading your menu…</p>
      ) : items.length === 0 ? (
        <p className="rounded-2xl border border-dashed border-line bg-white px-5 py-8 text-center text-muted">
          No items yet. Let Pearl read your PDF, or add items by hand.
        </p>
      ) : (
        [...groups.entries()].map(([category, groupItems]) => (
          <div key={category} className="flex flex-col gap-2">
            <h3 className="text-sm font-semibold uppercase tracking-wide text-muted">{category}</h3>
            <ul className="flex flex-col gap-2">
              {groupItems.map((item) => (
                <MenuRow key={item.id} slug={slug} adminKey={adminKey} item={item} onSaved={replaceItem} onDelete={removeItem} />
              ))}
            </ul>
          </div>
        ))
      )}
    </section>
  );
}

type RowProps = {
  slug: string;
  adminKey: string;
  item: MenuItem;
  onSaved: (item: MenuItem) => void;
  onDelete: (id: number) => void;
};

/** One menu item. Changes are saved when the owner leaves a box (on blur). */
function MenuRow({ slug, adminKey, item, onSaved, onDelete }: RowProps) {
  const [name, setName] = useState(item.name);
  const [price, setPrice] = useState((item.price_sen / 100).toFixed(2));
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function save(changes: Parameters<typeof updateMenuItem>[3]) {
    setSaving(true);
    setError(null);
    // LEARN: an "optimistic update": show the change RIGHT AWAY (feels instant),
    // and go back to the old item if the server says no.
    const before = item;
    onSaved({ ...item, ...changes });
    try {
      onSaved(await updateMenuItem(slug, adminKey, item.id, changes));
    } catch (err) {
      onSaved(before);
      setError(err instanceof Error ? err.message : "Could not save.");
    } finally {
      setSaving(false);
    }
  }

  function saveName() {
    const clean = name.trim();
    if (!clean) return setName(item.name); // never save an empty name
    if (clean !== item.name) void save({ name: clean });
  }

  function savePrice() {
    const sen = parseRM(price);
    if (sen === null) {
      setError("Price must be like 4.50 (more than RM 0).");
      return;
    }
    setError(null); // the price is good again: remove the old error
    setPrice((sen / 100).toFixed(2));
    if (sen !== item.price_sen) void save({ price_sen: sen });
  }

  return (
    <li className={`flex flex-wrap items-center gap-3 rounded-2xl border bg-white px-4 py-3 ${item.published ? "border-line" : "border-indigo-300"}`}>
      <label className="sr-only" htmlFor={`name-${item.id}`}>Name</label>
      <input
        id={`name-${item.id}`}
        value={name}
        maxLength={80}
        onChange={(e) => setName(e.target.value)}
        onBlur={saveName}
        className={`min-h-10 min-w-0 flex-[1_1_220px] rounded-xl px-2 font-medium outline-none hover:bg-ground focus:bg-ground ${item.available ? "" : "text-muted line-through"}`}
      />
      <div className="flex items-center rounded-xl bg-ground px-2">
        <span className="text-sm text-muted">RM</span>
        <label className="sr-only" htmlFor={`price-${item.id}`}>Price in RM</label>
        <input
          id={`price-${item.id}`}
          value={price}
          inputMode="decimal"
          onChange={(e) => setPrice(e.target.value)}
          onBlur={savePrice}
          className="min-h-10 w-20 bg-transparent px-1 text-right tabular-nums outline-none"
        />
      </div>
      <label className="flex items-center gap-2 text-sm">
        <input
          type="checkbox"
          checked={item.available}
          onChange={(e) => void save({ available: e.target.checked })}
          className="size-5 accent-accent"
        />
        {item.available ? "Available" : "Sold out"}
      </label>
      {!item.published && <span className="rounded-full bg-accent-soft px-2.5 py-1 text-xs font-semibold text-accent">Draft</span>}
      {saving && <span className="text-xs text-muted">Saving…</span>}
      <button
        type="button"
        onClick={() => onDelete(item.id)}
        aria-label={`Delete ${item.name}`}
        className="ml-auto flex size-10 items-center justify-center rounded-xl text-muted hover:bg-orange-50 hover:text-orange-900"
      >
        <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14" />
        </svg>
      </button>
      {error && <p role="alert" className="w-full text-sm text-orange-900">{error}</p>}
    </li>
  );
}

function AddItemForm({ slug, adminKey, onAdded }: { slug: string; adminKey: string; onAdded: (item: MenuItem) => void }) {
  const [name, setName] = useState("");
  const [category, setCategory] = useState("");
  const [price, setPrice] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const sen = parseRM(price);
    if (sen === null) return setError("Price must be like 4.50 (more than RM 0).");
    setError(null);
    try {
      onAdded(await addMenuItem(slug, adminKey, { name: name.trim(), category: category.trim(), description: "", price_sen: sen, available: true }));
      setName("");
      setPrice("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add the item.");
    }
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-wrap items-end gap-3 rounded-2xl border border-line bg-white p-4">
      <div className="flex min-w-0 flex-[2_1_200px] flex-col gap-1">
        <label htmlFor="new-name" className="text-xs font-semibold">New item</label>
        <input id="new-name" required maxLength={80} value={name} onChange={(e) => setName(e.target.value)} placeholder="Teh tarik" className="input" />
      </div>
      <div className="flex min-w-0 flex-[1_1_140px] flex-col gap-1">
        <label htmlFor="new-category" className="text-xs font-semibold">Category</label>
        <input id="new-category" maxLength={40} value={category} onChange={(e) => setCategory(e.target.value)} placeholder="Drinks" className="input" />
      </div>
      <div className="flex w-28 flex-col gap-1">
        <label htmlFor="new-price" className="text-xs font-semibold">Price (RM)</label>
        <input id="new-price" required inputMode="decimal" value={price} onChange={(e) => setPrice(e.target.value)} placeholder="3.50" className="input" />
      </div>
      <button type="submit" className="min-h-12 rounded-full border border-line px-5 font-semibold hover:border-accent">
        Add
      </button>
      {error && <p role="alert" className="w-full text-sm text-orange-900">{error}</p>}
    </form>
  );
}
