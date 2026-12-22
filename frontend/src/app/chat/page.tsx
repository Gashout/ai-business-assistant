import { redirect } from "next/navigation";

// /chat on its own goes to the demo shop.
export default function ChatIndex() {
  redirect("/chat/sunrise-bakery");
}
