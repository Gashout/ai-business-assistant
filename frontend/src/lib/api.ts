/**
 * api.ts: the ONLY place where the frontend talks to the Pearl backend.
 *
 * LEARN: keeping every API call in one file means that if the backend URL
 * or a response shape changes, we fix it here once, not in every component.
 */

// LEARN: NEXT_PUBLIC_ variables are readable in the browser.
// NEVER put a secret (like the Gemini key) in a NEXT_PUBLIC_ variable:
// anyone can see it by opening the browser's developer tools.
const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type ChatAnswer = {
  answer: string;
  sources: string[];
  messages_left: number | null; // null = paying shop, no limit
};

export type Business = {
  slug: string;
  name: string;
  plan: "trial" | "active";
  messages_left: number | null;
};

/** Thrown when a free trial has no answers left (the backend says 402). */
export class TrialOverError extends Error {
  constructor() {
    super("This Pearl's free trial is finished.");
    this.name = "TrialOverError";
  }
}

/** Read the backend's friendly "detail" message, if it sent one. */
async function detailOf(response: Response, fallback: string): Promise<string> {
  const body = await response.json().catch(() => null);
  return typeof body?.detail === "string" ? body.detail : fallback;
}

/** Public info about a shop (its name), or null if no shop has this slug. */
export async function getBusiness(slug: string): Promise<Business | null> {
  const response = await fetch(`${API_URL}/businesses/${encodeURIComponent(slug)}`);
  if (response.status === 404) return null;
  if (!response.ok) throw new Error("Could not load this shop. Please try again.");
  return response.json();
}

/** Send a customer question to ONE shop's Pearl and return the answer. */
export async function askPearl(slug: string, question: string): Promise<ChatAnswer> {
  const response = await fetch(`${API_URL}/businesses/${encodeURIComponent(slug)}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });

  // LEARN: fetch() does NOT throw on 4xx/5xx errors, so we check ourselves.
  if (!response.ok) {
    if (response.status === 402) throw new TrialOverError();
    if (response.status === 503) {
      throw new Error("Pearl is busy right now. Please try again in a moment.");
    }
    if (response.status === 422) {
      throw new Error("Please type a question (up to 500 characters).");
    }
    throw new Error("Something went wrong. Please try again.");
  }

  return response.json();
}

// ---------------------------------------------------------------------------
// Admin (shop owner) calls. These need the admin key, sent in the
// "X-Admin-Key" header, exactly like you did in /docs.
// ---------------------------------------------------------------------------

export type DocumentInfo = {
  id: number;
  filename: string;
  created_at: string;
  num_chunks: number;
};

export type UploadResult = {
  document_id: number;
  filename: string;
  characters: number;
  num_chunks: number;
  preview: string;
};

/** Turn a backend error into a friendly sentence for the owner. */
async function adminError(response: Response): Promise<Error> {
  if (response.status === 401) return new Error("Wrong owner key.");
  if (response.status === 404) return new Error("This shop doesn't exist.");
  if (response.status === 413) return new Error("This file is too big. The maximum is 10 MB.");
  if (response.status === 402) return new Error("Your free trial uploads are finished. Book a demo to continue.");
  if (response.status === 429) return new Error("Too many tries. Please wait a while and try again.");
  if (response.status === 503) {
    // Two different 503s: uploads switched off, or the AI is busy. The backend's
    // "detail" message tells us which one, so we show it to the owner.
    const body = await response.json().catch(() => null);
    return new Error(body?.detail ?? "The service is busy. Please try again in a moment.");
  }
  if ([400, 409, 422].includes(response.status)) {
    const body = await response.json().catch(() => null);
    return new Error(typeof body?.detail === "string" ? body.detail : "Please check what you entered.");
  }
  return new Error("Something went wrong. Please try again.");
}

/** List the documents Pearl knows. Also used to check that the key is right. */
export async function listDocuments(slug: string, adminKey: string): Promise<DocumentInfo[]> {
  const response = await fetch(`${API_URL}/businesses/${encodeURIComponent(slug)}/documents`, {
    headers: { "X-Admin-Key": adminKey },
  });
  if (!response.ok) throw await adminError(response);
  return response.json();
}

/** Upload one PDF. Uploading the same filename again replaces the old version. */
export async function uploadDocument(slug: string, adminKey: string, file: File): Promise<UploadResult> {
  // LEARN: FormData is how a browser sends a FILE (the same as /docs did for you).
  const form = new FormData();
  form.append("file", file);

  const response = await fetch(`${API_URL}/businesses/${encodeURIComponent(slug)}/documents`, {
    method: "POST",
    headers: { "X-Admin-Key": adminKey }, // no Content-Type: the browser sets it for FormData
    body: form,
  });
  if (!response.ok) throw await adminError(response);
  return response.json();
}

// ---------------------------------------------------------------------------
// Self-service: sign up for a free trial, and book a demo.
// ---------------------------------------------------------------------------

export type SignUpResult = {
  slug: string;
  name: string;
  admin_key: string; // shown ONCE: the backend only keeps its hash
};

export async function signUp(name: string, slug: string, email: string): Promise<SignUpResult> {
  const response = await fetch(`${API_URL}/signup`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, slug, email }),
  });
  if (!response.ok) {
    if (response.status === 422) {
      throw new Error("Please check the form: the link can only use a-z, 0-9 and dashes, and the email must be valid.");
    }
    throw new Error(await detailOf(response, "Could not create your Pearl. Please try again."));
  }
  return response.json();
}

export type DemoForm = {
  name: string;
  email: string;
  phone?: string;
  business_slug?: string;
  message?: string;
};

export async function bookDemo(form: DemoForm): Promise<void> {
  const response = await fetch(`${API_URL}/demo-requests`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(form),
  });
  if (!response.ok) {
    if (response.status === 422) throw new Error("Please add your name and a valid email.");
    throw new Error(await detailOf(response, "Could not send the form. Please try again."));
  }
}

/** Turn a shop name into a safe web-address part: "Nasi Lemak Corner!" -> "nasi-lemak-corner" */
export function toSlug(name: string): string {
  return name
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 40)
    .replace(/-+$/g, "");
}

/** Where the owner's key is kept in this browser tab (see the admin page for why sessionStorage). */
export const keyStorageName = (slug: string) => `pearl-admin-key:${slug}`;

// ---------------------------------------------------------------------------
// Menu (owner). Prices are in SEN (whole numbers): RM 4.50 = 450.
// ---------------------------------------------------------------------------

export type MenuItem = {
  id: number;
  name: string;
  category: string;
  description: string;
  price_sen: number;
  available: boolean;
  published: boolean; // false = a draft Pearl suggested, not live yet
};

export type MenuItemInput = Pick<MenuItem, "name" | "category" | "description" | "price_sen" | "available">;

/** 450 -> "RM 4.50" */
export function formatRM(sen: number): string {
  return `RM ${(sen / 100).toFixed(2)}`;
}

/** "4.5" or "RM 4.50" -> 450. null if it's not a valid price. */
export function parseRM(text: string): number | null {
  const clean = text.trim().toUpperCase().replace("RM", "").replace(/,/g, "").trim();
  if (!/^\d+(\.\d{1,2})?$/.test(clean)) return null;
  // LEARN: split into ringgit and sen instead of multiplying a decimal by 100,
  // because 4.35 * 100 = 434.99999999999994 in JavaScript (the float problem!).
  const [ringgit, cents = ""] = clean.split(".");
  const sen = Number(ringgit) * 100 + Number(cents.padEnd(2, "0"));
  return sen > 0 && sen <= 1_000_000 ? sen : null;
}

async function ownerRequest<T>(slug: string, adminKey: string, path: string, method = "GET", body?: unknown): Promise<T> {
  const response = await fetch(`${API_URL}/businesses/${encodeURIComponent(slug)}${path}`, {
    method,
    headers: { "X-Admin-Key": adminKey, ...(body ? { "Content-Type": "application/json" } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!response.ok) throw await adminError(response);
  return response.status === 204 ? (undefined as T) : response.json();
}

export const getMenu = (slug: string, key: string) => ownerRequest<MenuItem[]>(slug, key, "/menu");
export const readMenuFromDocuments = (slug: string, key: string) =>
  ownerRequest<{ drafts: number }>(slug, key, "/menu/read", "POST");
export const addMenuItem = (slug: string, key: string, item: MenuItemInput) =>
  ownerRequest<MenuItem>(slug, key, "/menu", "POST", item);
export const updateMenuItem = (slug: string, key: string, id: number, changes: Partial<MenuItemInput>) =>
  ownerRequest<MenuItem>(slug, key, `/menu/${id}`, "PATCH", changes);
export const deleteMenuItem = (slug: string, key: string, id: number) =>
  ownerRequest<void>(slug, key, `/menu/${id}`, "DELETE");
export const publishMenu = (slug: string, key: string) =>
  ownerRequest<{ published: number }>(slug, key, "/menu/publish", "POST");

// ---------------------------------------------------------------------------
// Tracking page (customer). The order code is the only "key" they have.
// ---------------------------------------------------------------------------

export type OrderStatus =
  | "waiting" | "accepted" | "preparing" | "ready" | "done"
  | "rejected" | "expired" | "cancelled";

export type TrackedOrder = {
  code: string;
  status: OrderStatus;
  status_reason: string; // the shop's reason, if it rejected or cancelled
  shop_name: string;
  shop_slug: string;
  can_cancel: boolean; // the SERVER decides this, not the page
  pickup_at: string;
  expires_at: string;
  total_sen: number;
  items: { name: string; price_sen: number; quantity: number }[];
};

/** One order, or null if nobody has this code. */
export async function trackOrder(code: string): Promise<TrackedOrder | null> {
  const response = await fetch(`${API_URL}/orders/${encodeURIComponent(code)}`);
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(await detailOf(response, "Could not load your order. Please try again."));
  return response.json();
}

export async function cancelOrder(code: string): Promise<TrackedOrder> {
  const response = await fetch(`${API_URL}/orders/${encodeURIComponent(code)}/cancel`, { method: "POST" });
  if (!response.ok) throw new Error(await detailOf(response, "Could not cancel your order. Please try again."));
  return response.json();
}

// ---------------------------------------------------------------------------
// Orders (owner)
// ---------------------------------------------------------------------------

export type OwnerOrder = {
  id: number;
  code: string;
  status: OrderStatus;
  status_reason: string;
  customer_name: string;
  customer_phone: string;
  note: string;
  pickup_at: string;
  created_at: string;
  expires_at: string;
  total_sen: number;
  items: { name: string; price_sen: number; quantity: number }[];
};

export const getOrders = (slug: string, key: string) => ownerRequest<OwnerOrder[]>(slug, key, "/orders");
export const moveOrder = (slug: string, key: string, id: number, status: OrderStatus, reason = "") =>
  ownerRequest<OwnerOrder>(slug, key, `/orders/${id}`, "PATCH", { status, reason });

// ---------------------------------------------------------------------------
// Order settings (owner): opening hours, closed days, Pause, accept automatically
// ---------------------------------------------------------------------------

export type DayHours = { weekday: number; opens_at: string; closes_at: string }; // Monday = 0, times like "08:00"
export type ClosedDay = { day: string; reason: string }; // day like "2026-12-25"

export type ShopSettings = {
  hours: DayHours[]; // a day that is not in the list = closed
  closed_days: ClosedDay[];
  last_order_minutes: number;
  orders_paused: boolean;
  order_mode: "approve" | "auto";
  taking_orders: boolean; // the SERVER decides: open now, and not paused
};

export const getSettings = (slug: string, key: string) => ownerRequest<ShopSettings>(slug, key, "/settings");
export const saveSettings = (slug: string, key: string, changes: Partial<Omit<ShopSettings, "taking_orders">>) =>
  ownerRequest<ShopSettings>(slug, key, "/settings", "PATCH", changes);
