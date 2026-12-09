import { AdminWorkspace } from "@/features/admin/AdminWorkspace";
import { AssistantPage } from "@/features/assistant/AssistantPage";

const REFERENCE_PATH = /^\/reference\/?$/;

/** The admin workspace is the primary entry point; the reference application lives at `/reference`. */
export function App() {
  const { pathname, search } = window.location;
  if (REFERENCE_PATH.test(pathname)) return <AssistantPage />;
  if (pathname !== "/admin" && !pathname.startsWith("/admin/")) {
    window.history.replaceState(null, "", `/admin${pathname === "/" ? search : ""}`);
  }
  return <AdminWorkspace />;
}
