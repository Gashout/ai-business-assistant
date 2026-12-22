import { Suspense } from "react";

import Orb from "@/components/Orb";
import ChatScreen from "./ChatScreen";

// LEARN: [slug] in the folder name means this ONE page serves EVERY shop:
// /chat/sunrise-bakery, /chat/house-of-taipei, ...
// Next.js 16 (with Cache Components) wants anything that reads the address
// inside a <Suspense> boundary, with a fallback to show while it loads.
export default function Page({ params }: PageProps<"/chat/[slug]">) {
  return (
    <Suspense fallback={<Loading />}>
      <ShopScreen params={params} />
    </Suspense>
  );
}

async function ShopScreen({ params }: { params: PageProps<"/chat/[slug]">["params"] }) {
  const { slug } = await params;
  return <ChatScreen slug={slug} />;
}

function Loading() {
  return (
    <main className="flex flex-1 items-center justify-center p-8">
      <Orb size={80} thinking />
    </main>
  );
}
