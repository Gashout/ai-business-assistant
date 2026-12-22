import { Suspense } from "react";

import SiteHeader from "@/components/SiteHeader";
import DemoForm from "./DemoForm";

// The form reads ?shop=... from the address, so (like the [slug] pages)
// Next.js wants it inside <Suspense>.
export default function DemoPage() {
  return (
    <div className="flex min-h-dvh flex-col">
      <SiteHeader />
      <main className="flex flex-1 justify-center px-6 pb-20 pt-6">
        <Suspense>
          <DemoForm />
        </Suspense>
      </main>
    </div>
  );
}
