"use client";

import { usePathname } from "next/navigation";
import { SiteHeader } from "./site-header";
import { SiteFooter } from "./site-footer";

export function SiteChrome({ children }: { children: React.ReactNode }) {
  const protectedApp = usePathname().startsWith("/dashboard");
  return <>{!protectedApp && <SiteHeader />}{children}{!protectedApp && <SiteFooter />}</>;
}
