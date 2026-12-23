"use client";

import Link from "next/link";
import {
  ChangeEvent,
  DragEvent,
  FormEvent,
  useEffect,
  useState,
  useSyncExternalStore,
} from "react";

import HoursPanel from "@/components/HoursPanel";
import MenuEditor from "@/components/MenuEditor";
import Orb from "@/components/Orb";
import OrdersPanel from "@/components/OrdersPanel";
import ShopStatus from "@/components/ShopStatus";
import { useOrders } from "@/components/useOrders";
import { useSettings } from "@/components/useSettings";
import {
  Business,
  DocumentInfo,
  getBusiness,
  keyStorageName,
  listDocuments,
  uploadDocument,
} from "@/lib/api";

// LEARN: where do we keep the admin key in the browser?
//  - localStorage   = stays forever, even after closing the browser (risky on a shared computer)
//  - sessionStorage = forgotten when the tab is closed (safer)  <- we use this
// Either way, any script running on our page could read it, so we never load
// scripts we don't trust on the admin page.

type Tab = "orders" | "menu" | "hours" | "documents";

const TAB_LABELS: Record<Tab, string> = { orders: "🛒 Orders", menu: "🍽️ Menu", hours: "🕐 Hours", documents: "📄 Documents" };

type UploadStatus =
  | { state: "idle" }
  | { state: "uploading"; filename: string }
  | { state: "done"; filename: string; chunks: number }
  | { state: "error"; filename: string; message: string };

export default function AdminScreen({ slug }: { slug: string }) {
  const KEY_STORAGE = keyStorageName(slug); // one saved key per shop
  const [business, setBusiness] = useState<Business | null | undefined>(
    undefined,
  );
  const [keyInput, setKeyInput] = useState("");
  const [adminKey, setAdminKey] = useState<string | null>(null);
  const [keyError, setKeyError] = useState<string | null>(null);
  const [checking, setChecking] = useState(false);
  const [documents, setDocuments] = useState<DocumentInfo[]>([]);
  const [upload, setUpload] = useState<UploadStatus>({ state: "idle" });
  const [dragging, setDragging] = useState(false);
  const [tab, setTab] = useState<Tab>("orders");
  const orders = useOrders(slug, adminKey);
  const { settings, setSettings } = useSettings(slug, adminKey);
  // The site's address (https://...) only exists in the browser, not on the server.
  // useSyncExternalStore reads it safely: "" on the server, the real one in the browser.
  const origin = useSyncExternalStore(
    noSubscribe,
    () => window.location.origin,
    () => "",
  );
  const chatLink = `${origin}/chat/${slug}`;
  const [linkCopied, setLinkCopied] = useState(false);

  // When the page opens: load the shop's name, and reuse a key saved earlier in this tab.
  useEffect(() => {
    getBusiness(slug)
      .then(setBusiness)
      .catch(() => setBusiness(null));
    const saved = sessionStorage.getItem(KEY_STORAGE);
    if (saved) void unlock(saved);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [slug]);

  /** Check the key by asking for the document list. 200 = right key. */
  async function unlock(key: string) {
    setChecking(true);
    setKeyError(null);
    try {
      const found = await listDocuments(slug, key);
      setDocuments(found);
      setTab(found.length > 0 ? "orders" : "documents"); // a new shop starts with the setup steps
      setAdminKey(key);
      sessionStorage.setItem(KEY_STORAGE, key);
    } catch (err) {
      sessionStorage.removeItem(KEY_STORAGE);
      setAdminKey(null);
      setKeyError(
        err instanceof Error ? err.message : "Could not check the key.",
      );
    } finally {
      setChecking(false);
    }
  }

  function handleUnlock(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (keyInput.trim()) void unlock(keyInput.trim());
  }

  function lock() {
    sessionStorage.removeItem(KEY_STORAGE);
    setAdminKey(null);
    setKeyInput("");
    setDocuments([]);
    setUpload({ state: "idle" });
  }

  async function sendFile(file: File) {
    if (!adminKey) return;
    // Quick checks in the browser save a trip to the server. The SERVER still
    // checks everything again: never trust the browser for security.
    if (file.type !== "application/pdf") {
      setUpload({
        state: "error",
        filename: file.name,
        message: "Only PDF files are accepted.",
      });
      return;
    }
    setUpload({ state: "uploading", filename: file.name });
    try {
      const result = await uploadDocument(slug, adminKey, file);
      setUpload({
        state: "done",
        filename: result.filename,
        chunks: result.num_chunks,
      });
      setDocuments(await listDocuments(slug, adminKey));
    } catch (err) {
      const message = err instanceof Error ? err.message : "Upload failed.";
      setUpload({ state: "error", filename: file.name, message });
      if (message === "Wrong owner key.") lock();
    }
  }

  async function copyChatLink() {
    await navigator.clipboard.writeText(chatLink);
    setLinkCopied(true);
  }

  const hasDocuments = documents.length > 0;

  function handleFileInput(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (file) void sendFile(file);
    event.target.value = ""; // allow choosing the same file again
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragging(false);
    const file = event.dataTransfer.files?.[0];
    if (file) void sendFile(file);
  }

  return (
    <div className="min-h-dvh">
      <header className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-6 sm:px-8">
        <Link href="/" className="flex items-center gap-2.5">
          <Orb size={30} />
          <span className="font-display text-[22px] font-bold">Pearl</span>
          <span className="rounded-full bg-ink px-2.5 py-1 text-xs font-semibold text-white">
            Admin
          </span>
        </Link>
        <div className="flex gap-3">
          <Link
            href={`/chat/${slug}`}
            className="rounded-full border border-line bg-white px-5 py-3 text-[15px] font-semibold"
          >
            Open customer chat
          </Link>
          {adminKey && (
            <button
              type="button"
              onClick={lock}
              className="rounded-full px-5 py-3 text-[15px] font-semibold text-muted hover:bg-black/5"
            >
              Lock
            </button>
          )}
        </div>
      </header>

      <main className="mx-auto flex max-w-6xl flex-col gap-8 px-6 pb-16 sm:px-8">
        <div>
          <h1 className="font-display text-4xl font-semibold tracking-tight sm:text-5xl">
            {business === null
              ? "Shop not found"
              : (business?.name ?? "…")}
          </h1>
          {(!adminKey || tab === "documents") && (
            <p className="mt-2 text-[17px] text-muted">
              Your Pearl only uses what you add here: documents for answers, the menu for orders.
            </p>
          )}
        </div>

        {adminKey && business && (business.plan === "trial" || tab === "documents") && (
          <section aria-label="Getting started" className="flex flex-col gap-4">
            {business.plan === "trial" && (
              <p className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-2xl bg-accent-soft px-5 py-3 text-[15px]">
                <strong>Free trial</strong>
                <span className="text-muted">
                  {business.messages_left} of 3 free answers left · upload up to
                  3 times
                </span>
                <Link
                  href={`/demo?shop=${encodeURIComponent(slug)}`}
                  className="font-semibold text-accent"
                >
                  Get unlimited →
                </Link>
              </p>
            )}
            {tab === "documents" && (
            <ol className="grid gap-4 md:grid-cols-3">
              <Step
                number={1}
                done={hasDocuments}
                title="Upload your menu or FAQ"
              >
                A PDF with hours, prices, delivery, halal and parking.
              </Step>
              <Step number={2} done={false} title="Test your Pearl">
                <Link
                  href={`/chat/${slug}`}
                  className="font-semibold text-accent"
                >
                  Ask a question →
                </Link>
              </Step>
              <Step number={3} done={linkCopied} title="Share your chat link">
                <span className="flex flex-wrap items-center gap-2">
                  <code className="break-all text-xs">{chatLink}</code>
                  <button
                    type="button"
                    onClick={copyChatLink}
                    className="rounded-full border border-line bg-white px-3 py-1 text-xs font-semibold"
                  >
                    {linkCopied ? "Copied ✓" : "Copy"}
                  </button>
                </span>
              </Step>
            </ol>
            )}
          </section>
        )}

        {!adminKey ? (
          <form
            onSubmit={handleUnlock}
            className="flex max-w-xl flex-col gap-3 rounded-3xl border border-line bg-white p-6"
          >
            <label htmlFor="key" className="text-sm font-semibold">
              Owner key
            </label>
            <div className="flex flex-wrap gap-3">
              <input
                id="key"
                type="password"
                autoComplete="off"
                value={keyInput}
                onChange={(event) => setKeyInput(event.target.value)}
                className="min-h-12 min-w-0 flex-1 rounded-2xl border border-line bg-ground px-4 text-base outline-none focus:border-accent"
              />
              <button
                type="submit"
                disabled={checking || !keyInput.trim()}
                className="min-h-12 rounded-full bg-accent px-6 font-semibold text-white disabled:opacity-40"
              >
                {checking ? "Checking…" : "Unlock"}
              </button>
            </div>
            {keyError && (
              <p role="alert" className="text-sm text-orange-900">
                {keyError}
              </p>
            )}
            <p className="text-[13px] text-muted">
              Only people with this key can change what Pearl knows.
            </p>
          </form>
        ) : (
          <>
            <div
              role="tablist"
              aria-label="Dashboard sections"
              className="flex border-b border-line sm:gap-2"
            >
              {(["orders", "menu", "hours", "documents"] as const).map((name) => (
                <button
                  key={name}
                  type="button"
                  role="tab"
                  aria-selected={tab === name}
                  onClick={() => setTab(name)}
                  className={`-mb-px min-h-11 border-b-2 px-2 font-semibold sm:px-4 ${
                    tab === name
                      ? "border-accent text-accent"
                      : "border-transparent text-muted hover:text-ink"
                  }`}
                >
                  {TAB_LABELS[name]}
                  {name === "orders" && orders.newCount > 0 && (
                    <span className="ml-2 rounded-full bg-accent px-2 py-0.5 text-sm text-white">
                      {orders.newCount}
                      <span className="sr-only"> new</span>
                    </span>
                  )}
                </button>
              ))}
            </div>
            {/* Hidden, not removed: changes that are not saved yet stay here when the owner looks at another tab. */}
            {settings && (
              <div hidden={tab !== "hours"}>
                <HoursPanel slug={slug} adminKey={adminKey} settings={settings} onSaved={setSettings} />
              </div>
            )}
            {tab === "orders" ? (
              <>
              {settings && (
                <ShopStatus
                  slug={slug}
                  adminKey={adminKey}
                  settings={settings}
                  onSaved={setSettings}
                  onOpenHours={() => setTab("hours")}
                />
              )}
              <OrdersPanel
                slug={slug}
                adminKey={adminKey}
                orders={orders.orders}
                error={orders.error}
                soundOn={orders.soundOn}
                onToggleSound={orders.toggleSound}
                onChanged={orders.refresh}
              />
              </>
            ) : tab === "hours" ? (
              !settings && <p className="text-muted">Loading your hours…</p>
            ) : tab === "menu" ? (
              <MenuEditor
                slug={slug}
                adminKey={adminKey}
                hasDocuments={hasDocuments}
              />
            ) : (
              <div className="flex flex-wrap items-start gap-6">
                <section className="flex min-w-0 flex-[999_1_560px] flex-col gap-4">
                  <div
                    onDragOver={(event) => {
                      event.preventDefault();
                      setDragging(true);
                    }}
                    onDragLeave={() => setDragging(false)}
                    onDrop={handleDrop}
                    className={`flex flex-col items-center gap-4 rounded-[28px] border-2 border-dashed px-8 py-14 text-center transition-colors ${
                      dragging
                        ? "border-accent bg-accent-soft"
                        : "border-indigo-300 bg-white"
                    }`}
                  >
                    <Orb size={84} thinking={upload.state === "uploading"} />
                    <h2 className="text-2xl font-semibold">
                      {upload.state === "uploading"
                        ? `Learning ${upload.filename}…`
                        : "Drop a PDF here"}
                    </h2>
                    <p className="text-[15px] text-muted">
                      FAQ, menu, price list or policies · PDF only · up to 10 MB
                    </p>
                    <label
                      htmlFor="file"
                      className="flex min-h-12 cursor-pointer items-center rounded-full bg-accent px-6 font-semibold text-white"
                    >
                      Choose a file
                    </label>
                    <input
                      id="file"
                      type="file"
                      accept="application/pdf"
                      onChange={handleFileInput}
                      className="sr-only"
                    />
                  </div>

                  <div aria-live="polite">
                    {upload.state === "done" && (
                      <p className="rounded-2xl bg-green-50 px-4 py-3 text-sm text-green-900">
                        {upload.filename} is ready: Pearl learned it in{" "}
                        {upload.chunks} pieces.
                      </p>
                    )}
                    {upload.state === "error" && (
                      <p
                        role="alert"
                        className="rounded-2xl border border-orange-200 bg-orange-50 px-4 py-3 text-sm text-orange-900"
                      >
                        {upload.filename}: {upload.message}
                      </p>
                    )}
                  </div>
                </section>

                <aside className="flex min-w-0 flex-[1_1_340px] flex-col gap-3 rounded-3xl border border-line bg-white p-6">
                  <h2 className="text-lg font-semibold">What Pearl knows</h2>
                  {documents.length === 0 && (
                    <p className="text-sm text-muted">
                      No documents yet. Upload your first PDF.
                    </p>
                  )}
                  {documents.map((doc) => (
                    <div
                      key={doc.id}
                      className="flex gap-3 rounded-2xl bg-ground p-4"
                    >
                      <svg
                        aria-hidden="true"
                        width="24"
                        height="24"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="#4338CA"
                        strokeWidth="1.8"
                        className="flex-none"
                      >
                        <path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z" />
                        <path d="M14 3v5h5" />
                      </svg>
                      <div className="min-w-0">
                        <p className="break-all text-[15px] font-semibold">
                          {doc.filename}
                        </p>
                        <p className="text-[13px] font-medium text-green-800">
                          Ready · {doc.num_chunks} pieces ·{" "}
                          {new Date(doc.created_at).toLocaleDateString()}
                        </p>
                      </div>
                    </div>
                  ))}
                </aside>
              </div>
            )}
          </>
        )}
      </main>
    </div>
  );
}

const noSubscribe = () => () => {}; // the address never changes while the page is open

function Step({
  number,
  done,
  title,
  children,
}: {
  number: number;
  done: boolean;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <li className="flex gap-4 rounded-3xl border border-line bg-white p-5">
      <span
        className={`flex size-9 flex-none items-center justify-center rounded-full font-display font-bold ${
          done ? "bg-green-700 text-white" : "bg-accent-soft text-accent"
        }`}
        aria-label={done ? "Done" : `Step ${number}`}
      >
        {done ? "✓" : number}
      </span>
      <div className="flex min-w-0 flex-col gap-1">
        <p className="font-semibold">{title}</p>
        <div className="text-sm text-muted">{children}</div>
      </div>
    </li>
  );
}
