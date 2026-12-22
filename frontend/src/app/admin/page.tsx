import { redirect } from "next/navigation";

// /admin on its own goes to the demo shop's admin page.
export default function AdminIndex() {
  redirect("/admin/sunrise-bakery");
}
