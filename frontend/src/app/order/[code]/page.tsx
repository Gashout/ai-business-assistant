import type { Metadata } from "next";
import { Suspense } from "react";

import Orb from "@/components/Orb";
import OrderScreen from "./OrderScreen";

// LEARN: "noindex" asks Google not to show order pages in search results.
export const metadata: Metadata = { title: "Your order", robots: { index: false } };

export default function Page({ params }: PageProps<"/order/[code]">) {
  return (
    <Suspense fallback={<Loading />}>
      <Order params={params} />
    </Suspense>
  );
}

async function Order({ params }: { params: PageProps<"/order/[code]">["params"] }) {
  const { code } = await params;
  return <OrderScreen code={code} />;
}

function Loading() {
  return (
    <main className="flex flex-1 items-center justify-center p-8">
      <Orb size={80} thinking />
    </main>
  );
}
