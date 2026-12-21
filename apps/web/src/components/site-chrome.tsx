"use client";

import { usePathname } from "next/navigation";
import { SiteHeader } from "./site-header";
import { SiteFooter } from "./site-footer";
import { AssistantLauncher } from "./assistant/assistant-ui";
import { useEffect } from "react";
import { VioraCompanion } from "./robot/viora-companion";

export function SiteChrome({ children }: { children: React.ReactNode }) {
  const protectedApp = usePathname().startsWith("/dashboard");
  useEffect(() => {
    if (!("serviceWorker" in navigator)) return;
    let disposed = false;
    void navigator.serviceWorker.register("/sw.js", { scope: "/" }).then((registration) => {
      if (disposed) return;
      void registration.update();
      if (registration.waiting) registration.waiting.postMessage({ type: "SKIP_WAITING" });
      registration.addEventListener("updatefound", () => {
        const worker = registration.installing;
        if (!worker) return;
        worker.addEventListener("statechange", () => {
          if (worker.state === "installed" && navigator.serviceWorker.controller) worker.postMessage({ type: "SKIP_WAITING" });
        });
      });
    }).catch(() => undefined);
    return () => { disposed = true; };
  }, []);
  return <><VioraCompanion />{!protectedApp && <SiteHeader />}{children}<AssistantLauncher />{!protectedApp && <SiteFooter />}</>;
}
