import Link from "next/link";
import Orb from "@/components/Orb";

// A simple homepage for now. The full landing page + KL scroll story comes later.
export default function Home() {
  return (
    <main className="flex flex-1 flex-col items-center justify-center gap-8 px-6 py-24 text-center">
      <Orb size={160} />
      <h1 className="font-display text-5xl font-semibold tracking-tight sm:text-6xl">
        Never miss a customer question again.
      </h1>
      <p className="max-w-xl text-lg text-muted">
        Pearl answers your customers 24/7 in English, Bahasa Melayu, 中文 and தமிழ், using only your
        shop&apos;s information.
      </p>
      <Link
        href="/chat/sunrise-bakery"
        className="rounded-full bg-accent px-7 py-4 font-semibold text-white shadow-lg shadow-accent/30 hover:bg-indigo-800"
      >
        See the live demo
      </Link>
    </main>
  );
}
