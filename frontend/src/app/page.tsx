import Link from "next/link";

import Orb from "@/components/Orb";
import SiteHeader from "@/components/SiteHeader";

// The homepage: explains Pearl to a NEW shop owner, and shows them where to go next.
// (The full KL scroll story from the design comes later.)

const STEPS = [
  { number: "1", title: "Create your Pearl", text: "Type your shop's name and email. It takes 30 seconds, no card needed." },
  { number: "2", title: "Upload your menu or FAQ", text: "A PDF with your hours, prices, delivery and halal info. Pearl learns it in seconds." },
  { number: "3", title: "Share your chat link", text: "Put it on Instagram, Google Maps or a QR code. Pearl answers 24/7." },
];

export default function Home() {
  return (
    <div className="flex min-h-dvh flex-col">
      <SiteHeader />

      <main className="flex flex-1 flex-col items-center gap-20 px-6 pb-24 pt-10">
        <section className="flex max-w-3xl flex-col items-center gap-7 text-center">
          <Orb size={150} />
          <h1 className="font-display text-5xl font-semibold tracking-tight sm:text-6xl">
            Never miss a customer question again.
          </h1>
          <p className="max-w-xl text-lg text-muted">
            Pearl answers your customers 24/7 in English, Bahasa Melayu, 中文 and தமிழ், using only your shop&apos;s
            information.
          </p>
          <div className="flex flex-wrap justify-center gap-3">
            <Link
              href="/start"
              className="rounded-full bg-accent px-7 py-4 font-semibold text-white shadow-lg shadow-accent/30 hover:bg-indigo-800"
            >
              Start free trial
            </Link>
            <Link href="/chat/sunrise-bakery" className="rounded-full border border-line bg-white px-7 py-4 font-semibold">
              See a live demo
            </Link>
          </div>
          <p className="text-sm text-muted">Free trial: 3 answers to try Pearl with your own menu.</p>
        </section>

        <section aria-labelledby="how" className="flex w-full max-w-5xl flex-col gap-8">
          <h2 id="how" className="text-center font-display text-3xl font-semibold">
            How it works
          </h2>
          <ol className="grid gap-5 md:grid-cols-3">
            {STEPS.map((step) => (
              <li key={step.number} className="flex flex-col gap-3 rounded-3xl border border-line bg-white p-7">
                <span className="flex size-10 items-center justify-center rounded-full bg-accent-soft font-display text-lg font-bold text-accent">
                  {step.number}
                </span>
                <h3 className="text-xl font-semibold">{step.title}</h3>
                <p className="text-muted">{step.text}</p>
              </li>
            ))}
          </ol>
        </section>

        <section className="flex max-w-2xl flex-col items-center gap-4 rounded-[32px] bg-ink px-8 py-12 text-center text-white">
          <h2 className="font-display text-3xl font-semibold">Want Pearl on WhatsApp, or a website for your shop?</h2>
          <p className="text-white/70">Tell us about your shop and we&apos;ll show you a demo.</p>
          <Link href="/demo" className="rounded-full bg-white px-7 py-4 font-semibold text-ink">
            Book a demo
          </Link>
        </section>
      </main>
    </div>
  );
}
