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

/** Send a customer question to POST /chat and return Pearl's answer. */
export async function askPearl(question: string): Promise<ChatAnswer> {
  const response = await fetch(`${API_URL}/chat`, {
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
