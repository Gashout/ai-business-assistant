"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { FormEvent, useState } from "react";

import Orb from "@/components/Orb";
import { bookDemo } from "@/lib/api";

export default function DemoForm() {
  // When a trial ends, the chat sends people here with ?shop=their-slug, so we know who they are.
  const shop = useSearchParams().get("shop") ?? undefined;
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [message, setMessage] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sent, setSent] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSending(true);
    setError(null);
    try {
      await bookDemo({
        name: name.trim(),
        email: email.trim(),
        phone: phone.trim() || undefined,
        message: message.trim() || undefined,
        business_slug: shop,
      });
      setSent(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="flex w-full max-w-lg flex-col gap-6">
      <div className="flex flex-col items-center gap-4 text-center">
        <Orb size={84} thinking={sending} />
        <h1 className="font-display text-4xl font-semibold tracking-tight">{sent ? "Thank you! 🙏" : "Book a demo"}</h1>
        <p className="text-muted">
          {sent
            ? "We got your message and will contact you within 1 working day."
            : "Unlimited answers, WhatsApp, voice and a website for your shop. Tell us about your shop."}
        </p>
      </div>

      {sent ? (
        <Link href="/" className="self-center rounded-full border border-line bg-white px-7 py-4 font-semibold">
          Back to home
        </Link>
      ) : (
        <form onSubmit={handleSubmit} className="flex flex-col gap-5 rounded-3xl border border-line bg-white p-7">
          <Input id="name" label="Your name" value={name} onChange={setName} required maxLength={80} />
          <Input id="email" label="Email" type="email" value={email} onChange={setEmail} required maxLength={120} />
          <Input id="phone" label="WhatsApp number (optional)" type="tel" value={phone} onChange={setPhone} maxLength={30} placeholder="+60 12 345 6789" />
          <div className="flex flex-col gap-2">
            <label htmlFor="message" className="text-sm font-semibold">About your shop (optional)</label>
            <textarea
              id="message"
              rows={4}
              maxLength={1000}
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              placeholder="We're a café in Bangsar. Customers ask about halal and parking all day…"
              className="rounded-2xl border border-line bg-ground p-4 text-base outline-none focus:border-accent"
            />
          </div>
          {shop && <p className="text-[13px] text-muted">About your Pearl: {shop}</p>}
          {error && <p role="alert" className="rounded-2xl bg-orange-50 px-4 py-3 text-sm text-orange-900">{error}</p>}
          <button type="submit" disabled={sending} className="min-h-12 rounded-full bg-accent px-6 font-semibold text-white disabled:opacity-40">
            {sending ? "Sending…" : "Send"}
          </button>
        </form>
      )}
    </div>
  );
}

type InputProps = {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  type?: string;
  required?: boolean;
  maxLength?: number;
  placeholder?: string;
};

function Input({ id, label, value, onChange, ...rest }: InputProps) {
  return (
    <div className="flex flex-col gap-2">
      <label htmlFor={id} className="text-sm font-semibold">{label}</label>
      <input id={id} value={value} onChange={(e) => onChange(e.target.value)} className="input" {...rest} />
    </div>
  );
}
