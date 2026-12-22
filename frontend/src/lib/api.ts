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
};

export type Business = {
  slug: string;
  name: string;
};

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
  if (response.status === 401) return new Error("Wrong admin key.");
  if (response.status === 404) return new Error("This shop doesn't exist.");
  if (response.status === 413) return new Error("This file is too big. The maximum is 10 MB.");
  if (response.status === 503) {
    // Two different 503s: uploads switched off, or the AI is busy. The backend's
    // "detail" message tells us which one, so we show it to the owner.
    const body = await response.json().catch(() => null);
    return new Error(body?.detail ?? "The service is busy. Please try again in a moment.");
  }
  if (response.status === 400 || response.status === 422) {
    const body = await response.json().catch(() => null);
    return new Error(typeof body?.detail === "string" ? body.detail : "This file can't be used.");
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
