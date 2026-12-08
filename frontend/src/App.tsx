import { AdminWorkspace } from "@/features/admin/AdminWorkspace";
import { AssistantPage } from "@/features/assistant/AssistantPage";

export function App() {
  const { pathname } = window.location;
  if (pathname === "/admin" || pathname.startsWith("/admin/")) return <AdminWorkspace />;
  return <AssistantPage />;
}
