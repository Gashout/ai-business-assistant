import Link from "next/link";

import Orb from "@/components/Orb";

/** The top bar on the public pages (home, start, login, demo). */
export default function SiteHeader() {
  return (
    <header className="mx-auto flex w-full max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-6 sm:px-8">
      <Link href="/" className="flex items-center gap-2.5">
        <Orb size={30} />
        <span className="font-display text-[22px] font-bold">Pearl</span>
      </Link>
      <nav className="flex items-center gap-2">
        <Link href="/login" className="rounded-full px-4 py-3 text-[15px] font-semibold hover:bg-black/5">
          Owner login
        </Link>
        <Link href="/start" className="rounded-full bg-ink px-5 py-3 text-[15px] font-semibold text-white">
          Start free trial
        </Link>
      </nav>
    </header>
  );
}
