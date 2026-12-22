"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import Orb from "@/components/Orb";
import SiteHeader from "@/components/SiteHeader";
import { keyStorageName, listDocuments, toSlug } from "@/lib/api";

// Owner login: shop link + owner key. (Email login can come later.)

export default function LoginPage() {
  const router = useRouter();
  const [shop, setShop] = useState("");
  const [key, setKey] = useState("");
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    // Owners may paste the whole link (".../chat/nasi-lemak-corner"): keep only the last part.
    const slug = toSlug(shop.trim().replace(/\/+$/, "").split("/").pop() ?? "");
    setChecking(true);
    setError(null);
    try {
      await listDocuments(slug, key.trim()); // 200 = the key opens this shop
      sessionStorage.setItem(keyStorageName(slug), key.trim());
      router.push(`/admin/${slug}`);
    } catch (err) {
      // Same message for "no such shop" and "wrong key", so strangers can't
      // use this form to find out which shop links exist.
      setError(err instanceof Error && err.message.includes("busy") ? err.message : "Shop link or key is not right.");
      setChecking(false);
    }
  }

  return (
    <div className="flex min-h-dvh flex-col">
      <SiteHeader />
      <main className="flex flex-1 justify-center px-6 pb-20 pt-6">
        <div className="flex w-full max-w-lg flex-col gap-6">
          <div className="flex flex-col items-center gap-4 text-center">
            <Orb size={84} thinking={checking} />
            <h1 className="font-display text-4xl font-semibold tracking-tight">Owner login</h1>
            <p className="text-muted">Manage what your Pearl knows.</p>
          </div>
          <form onSubmit={handleSubmit} className="flex flex-col gap-5 rounded-3xl border border-line bg-white p-7">
            <div className="flex flex-col gap-2">
              <label htmlFor="shop" className="text-sm font-semibold">Your Pearl&apos;s link</label>
              <input id="shop" required value={shop} onChange={(e) => setShop(e.target.value)} placeholder="nasi-lemak-corner" className="input" />
            </div>
            <div className="flex flex-col gap-2">
              <label htmlFor="key" className="text-sm font-semibold">Owner key</label>
              <input id="key" type="password" autoComplete="off" required value={key} onChange={(e) => setKey(e.target.value)} className="input" />
            </div>
            {error && <p role="alert" className="rounded-2xl bg-orange-50 px-4 py-3 text-sm text-orange-900">{error}</p>}
            <button type="submit" disabled={checking} className="min-h-12 rounded-full bg-accent px-6 font-semibold text-white disabled:opacity-40">
              {checking ? "Checking…" : "Log in"}
            </button>
            <p className="text-center text-sm text-muted">
              New here? <Link href="/start" className="font-semibold text-accent">Start a free trial</Link>
              {" · "}Lost your key? <Link href="/demo" className="font-semibold text-accent">Contact us</Link>
            </p>
          </form>
        </div>
      </main>
    </div>
  );
}
