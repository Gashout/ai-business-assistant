import { redirect } from "next/navigation";

// /admin on its own: owners log in first, then go to THEIR shop's dashboard.
export default function AdminIndex() {
  redirect("/login");
}
