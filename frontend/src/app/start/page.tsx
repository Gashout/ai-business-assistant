"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import Orb from "@/components/Orb";
import SiteHeader from "@/components/SiteHeader";
import { keyStorageName, signUp, SignUpResult, toSlug } from "@/lib/api";

// Step 1 of the owner journey: create a free-trial Pearl, then save the key.

export default function StartPage() {
  const router = useRouter();
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [slugEdited, setSlugEdited] = useState(false); // stop auto-filling once the owner types their own link
  const [email, setEmail] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<SignUpResult | null>(null);
  const [copied, setCopied] = useState(false);
  const [saved, setSaved] = useState(false);

  function handleName(value: string) {
    setName(value);
    if (!slugEdited) setSlug(toSlug(value));
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSending(true);
    setError(null);
    try {
      setCreated(await signUp(name.trim(), slug, email.trim()));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
    } finally {
      setSending(false);
    }
  }

  async function copyKey() {
    if (!created) return;
    await navigator.clipboard.writeText(created.admin_key);
    setCopied(true);
  }

  function goToDashboard() {
    if (!created) return;
    // Keep the key in THIS tab only, so the dashboard opens already unlocked.
    sessionStorage.setItem(keyStorageName(created.slug), created.admin_key);
    router.push(`/admin/${created.slug}`);
  }

  return (
    <div className="flex min-h-dvh flex-col">
      <SiteHeader />
      <main className="flex flex-1 justify-center px-6 pb-20 pt-6">
        <div className="flex w-full max-w-lg flex-col gap-6">
          <div className="flex flex-col items-center gap-4 text-center">
            <Orb size={84} thinking={sending} />
            <h1 className="font-display text-4xl font-semibold tracking-tight">
              {created ? "Your Pearl is ready! 🎉" : "Create your Pearl"}
            </h1>
            <p className="text-muted">
              {created
                ? "One last step: save your owner key."
                : "Free trial · 3 answers to test it with your own menu · no card needed."}
            </p>
          </div>

          {!created ? (
            <form onSubmit={handleSubmit} className="flex flex-col gap-5 rounded-3xl border border-line bg-white p-7">
              <Field label="Shop name" htmlFor="name">
                <input
                  id="name"
                  required
                  maxLength={80}
                  value={name}
                  onChange={(event) => handleName(event.target.value)}
                  placeholder="Nasi Lemak Corner"
                  className="input"
                />
              </Field>
              <Field label="Your Pearl's link" htmlFor="slug" hint="Lowercase letters, numbers and dashes.">
                <div className="flex items-center rounded-2xl border border-line bg-ground focus-within:border-accent">
                  <span className="pl-4 text-muted">pearl/chat/</span>
                  <input
                    id="slug"
                    required
                    minLength={3}
                    maxLength={40}
                    pattern="[a-z0-9]+(-[a-z0-9]+)*"
                    value={slug}
                    onChange={(event) => {
                      setSlugEdited(true);
                      setSlug(event.target.value.toLowerCase());
                    }}
                    placeholder="nasi-lemak-corner"
                    className="min-h-12 min-w-0 flex-1 bg-transparent pr-4 text-base outline-none"
                  />
                </div>
              </Field>
              <Field label="Email" htmlFor="email" hint="So we can help you. We never show it to customers.">
                <input
                  id="email"
                  type="email"
                  required
                  maxLength={120}
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  placeholder="you@yourshop.com"
                  className="input"
                />
              </Field>
              {error && (
                <p role="alert" className="rounded-2xl bg-orange-50 px-4 py-3 text-sm text-orange-900">
                  {error}
                </p>
              )}
              <button
                type="submit"
                disabled={sending}
                className="min-h-12 rounded-full bg-accent px-6 font-semibold text-white disabled:opacity-40"
              >
                {sending ? "Creating…" : "Create my Pearl"}
              </button>
              <p className="text-center text-sm text-muted">
                Already have one? <Link href="/login" className="font-semibold text-accent">Owner login</Link>
              </p>
            </form>
          ) : (
            <div className="flex flex-col gap-5 rounded-3xl border border-line bg-white p-7">
              <p className="font-semibold">Your owner key</p>
              <div className="flex flex-wrap items-center gap-3">
                <code className="min-w-0 flex-1 break-all rounded-2xl bg-ground px-4 py-3 text-sm">{created.admin_key}</code>
                <button type="button" onClick={copyKey} className="min-h-12 rounded-full border border-line px-5 font-semibold">
                  {copied ? "Copied ✓" : "Copy"}
                </button>
              </div>
              <p className="rounded-2xl bg-orange-50 px-4 py-3 text-sm text-orange-900">
                We show this key only <strong>once</strong>. We don&apos;t keep a copy, so we can&apos;t show it again. Save it in a
                password manager or somewhere safe. Never share it.
              </p>
              <label className="flex items-center gap-3 text-[15px]">
                <input type="checkbox" checked={saved} onChange={(event) => setSaved(event.target.checked)} className="size-5 accent-accent" />
                I saved my key somewhere safe
              </label>
              <button
                type="button"
                onClick={goToDashboard}
                disabled={!saved}
                className="min-h-12 rounded-full bg-accent px-6 font-semibold text-white disabled:opacity-40"
              >
                Go to my dashboard
              </button>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}

function Field({ label, htmlFor, hint, children }: { label: string; htmlFor: string; hint?: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-2">
      <label htmlFor={htmlFor} className="text-sm font-semibold">
        {label}
      </label>
      {children}
      {hint && <p className="text-[13px] text-muted">{hint}</p>}
    </div>
  );
}
