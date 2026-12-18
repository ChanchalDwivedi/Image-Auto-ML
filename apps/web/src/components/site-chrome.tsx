"use client";

import { usePathname } from "next/navigation";
import { SiteHeader } from "./site-header";
import { SiteFooter } from "./site-footer";
import { AssistantLauncher } from "./assistant/assistant-ui";
import { useEffect } from "react";
import { VioraCompanion } from "./robot/viora-companion";

export function SiteChrome({ children }: { children: React.ReactNode }) {
  const protectedApp = usePathname().startsWith("/dashboard");
  useEffect(() => { if ("serviceWorker" in navigator) void navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => undefined); }, []);
  return <><VioraCompanion />{!protectedApp && <SiteHeader />}{children}{!protectedApp && <><AssistantLauncher /><SiteFooter /></>}</>;
}
