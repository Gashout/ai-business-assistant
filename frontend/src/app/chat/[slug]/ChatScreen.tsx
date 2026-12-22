"use client";
// LEARN: "use client" = this page runs in the BROWSER, because it needs
// interactivity (typing, clicking, state). Pages without it run on the server.

import Link from "next/link";
import { FormEvent, useEffect, useRef, useState } from "react";

import Orb from "@/components/Orb";
import { askPearl, Business, getBusiness, TrialOverError } from "@/lib/api";

type Message = {
  role: "customer" | "pearl";
  text: string;
  sources?: string[];
};

const SUGGESTIONS = ["When are you open on Saturday?", "Ada parking tak?", "你们是清真的吗？"];

export default function ChatScreen({ slug }: { slug: string }) {
  // undefined = still loading, null = no shop with this slug
  const [business, setBusiness] = useState<Business | null | undefined>(undefined);
  // LEARN: useState = memory for this page. When it changes, React redraws the page.
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [thinking, setThinking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Free trial: how many answers are left (null = paying shop, no limit).
  const [messagesLeft, setMessagesLeft] = useState<number | null>(null);
  const trialOver = messagesLeft === 0;
  const bottomRef = useRef<HTMLDivElement>(null);

  // Load the shop's name once, when the page opens.
  useEffect(() => {
    getBusiness(slug)
      .then((found) => {
        setBusiness(found);
        setMessagesLeft(found?.messages_left ?? null);
      })
      .catch(() => setBusiness(null));
  }, [slug]);

  // LEARN: useEffect runs AFTER the page draws. Here: scroll to the newest message.
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, thinking]);

  async function send(question: string) {
    const text = question.trim();
    if (!text || thinking || trialOver) return; // ignore empty questions and double-clicks

    setError(null);
    setInput("");
    setMessages((previous) => [...previous, { role: "customer", text }]);
    setThinking(true);

    try {
      const result = await askPearl(slug, text);
      setMessages((previous) => [
        ...previous,
        { role: "pearl", text: result.answer, sources: result.sources },
      ]);
      setMessagesLeft(result.messages_left);
    } catch (err) {
      if (err instanceof TrialOverError) {
        setMessagesLeft(0); // shows the "trial finished" card instead of the input
        return;
      }
      setError(err instanceof Error ? err.message : "Something went wrong.");
    } finally {
      setThinking(false); // runs whether it worked or failed
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); // stop the browser from reloading the page
    send(input);
  }

  if (business === null) {
    return (
      <main className="flex flex-1 flex-col items-center justify-center gap-4 p-8 text-center">
        <Orb size={80} />
        <h1 className="font-display text-3xl font-semibold">Shop not found</h1>
        <p className="text-muted">There is no shop at this address.</p>
        <Link href="/" className="font-semibold text-accent">Back to home</Link>
      </main>
    );
  }

  const shopName = business?.name ?? "…";

  return (
    <div className="flex h-dvh flex-col">
      <header className="flex items-center justify-between gap-4 border-b border-line bg-white/70 px-4 py-3 sm:px-7">
        <div className="flex items-center gap-3">
          <Link
            href="/"
            aria-label="Back to home"
            className="flex size-11 items-center justify-center rounded-xl hover:bg-black/5"
          >
            <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M15 18l-6-6 6-6" />
            </svg>
          </Link>
          <div>
            <p className="font-display text-lg font-semibold">{shopName}</p>
            <p className="flex items-center gap-1.5 text-[13px] text-muted">
              <span className="size-2 rounded-full bg-green-700" />
              Assistant online · English, BM, 中文, தமிழ்
            </p>
          </div>
        </div>
        <span className="text-[13px] text-muted">
          Powered by <strong className="text-ink">Pearl</strong>
        </span>
      </header>

      <main className="flex-1 overflow-y-auto px-4 py-8">
        <div className="mx-auto flex max-w-3xl flex-col gap-5">
          <div className="flex flex-col items-center gap-3 pb-4">
            <Orb size={92} thinking={thinking} />
            <p className="text-sm font-semibold text-accent" aria-live="polite">
              {thinking ? "Pearl is thinking…" : `Ask me anything about ${shopName}`}
            </p>
          </div>

          {messages.map((message, index) =>
            message.role === "customer" ? (
              <p
                key={index}
                className="max-w-[75%] self-end rounded-[22px] rounded-br-md bg-ink px-4 py-3 text-white"
              >
                {message.text}
              </p>
            ) : (
              <div key={index} className="flex max-w-[80%] flex-col gap-2 self-start">
                <p className="rounded-[22px] rounded-bl-md border border-line bg-white px-5 py-4 leading-relaxed shadow-sm">
                  {message.text}
                </p>
                {message.sources && message.sources.length > 0 && (
                  <details className="text-[13px] text-accent">
                    <summary className="cursor-pointer select-none font-medium">
                      From the documents ({message.sources.length})
                    </summary>
                    <ul className="mt-2 flex flex-col gap-1.5 text-muted">
                      {message.sources.map((source, i) => (
                        <li key={i} className="rounded-xl bg-accent-soft px-3 py-2">
                          {source.slice(0, 160)}…
                        </li>
                      ))}
                    </ul>
                  </details>
                )}
              </div>
            ),
          )}

          {thinking && (
            <div className="flex gap-1.5 self-start rounded-[22px] rounded-bl-md border border-line bg-white px-5 py-4" aria-label="Pearl is typing">
              <span className="size-2 animate-bounce rounded-full bg-accent" />
              <span className="size-2 animate-bounce rounded-full bg-accent [animation-delay:150ms]" />
              <span className="size-2 animate-bounce rounded-full bg-accent [animation-delay:300ms]" />
            </div>
          )}

          {error && (
            <p role="alert" className="self-center rounded-xl bg-orange-50 px-4 py-3 text-sm text-orange-900">
              {error}
            </p>
          )}

          <div ref={bottomRef} />
        </div>
      </main>

      <footer className="border-t border-line bg-white/80 px-4 pb-6 pt-4">
        {trialOver ? (
          <div className="mx-auto flex max-w-3xl flex-col items-center gap-3 rounded-3xl bg-accent-soft px-6 py-6 text-center">
            <p className="text-lg font-semibold">This Pearl&apos;s free trial is finished ✨</p>
            <p className="text-sm text-muted">Is this your shop? Book a demo to get unlimited answers, WhatsApp and more.</p>
            <Link href={`/demo?shop=${encodeURIComponent(slug)}`} className="rounded-full bg-accent px-6 py-3 font-semibold text-white">
              Book a demo
            </Link>
          </div>
        ) : (
        <div className="mx-auto flex max-w-3xl flex-col gap-3">
          {messagesLeft !== null && (
            <p className="self-center rounded-full bg-accent-soft px-3 py-1 text-xs font-semibold text-accent">
              Free trial · {messagesLeft} {messagesLeft === 1 ? "answer" : "answers"} left
            </p>
          )}
          <div className="flex flex-wrap gap-2">
            {SUGGESTIONS.map((suggestion) => (
              <button
                key={suggestion}
                type="button"
                onClick={() => send(suggestion)}
                disabled={thinking}
                className="min-h-10 rounded-full border border-line bg-white px-4 text-sm hover:border-accent disabled:opacity-50"
              >
                {suggestion}
              </button>
            ))}
          </div>
          <form
            onSubmit={handleSubmit}
            className="flex items-center gap-2 rounded-full border border-line bg-white py-2 pl-5 pr-2 shadow-sm"
          >
            <label htmlFor="question" className="sr-only">
              Ask {shopName} a question
            </label>
            <input
              id="question"
              value={input}
              onChange={(event) => setInput(event.target.value)}
              maxLength={500}
              placeholder="Ask about hours, delivery, halal…"
              className="min-w-0 flex-1 bg-transparent text-base outline-none"
            />
            <button
              type="submit"
              aria-label="Send question"
              disabled={thinking || !input.trim()}
              className="flex size-12 items-center justify-center rounded-full bg-accent text-white disabled:opacity-40"
            >
              <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M5 12h14M13 6l6 6-6 6" />
              </svg>
            </button>
          </form>
          <p className="text-center text-xs text-muted">Answers come only from {shopName}&apos;s documents.</p>
        </div>
        )}
      </footer>
    </div>
  );
}
