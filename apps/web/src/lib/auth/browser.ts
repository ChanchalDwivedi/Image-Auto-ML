"use client";

import { createBrowserClient } from "@supabase/ssr";
import type { SupabaseClient } from "@supabase/supabase-js";
import { publicAuthConfig } from "./config";

let client: SupabaseClient | null = null;

export function browserAuth(): SupabaseClient | null {
  const config = publicAuthConfig();
  if (!config) return null;
  if (!client) client = createBrowserClient(config.url, config.key);
  return client;
}

export async function clearPrivateBrowserCaches() {
  // Preserve the public theme preference; remove only app-scoped private caches.
  if (typeof caches === "undefined") return;
  try {
    const keys = await caches.keys();
    await Promise.all(keys.filter((key) => key.startsWith("image-automl-private-")).map((key) => caches.delete(key)));
  } catch {
    // Cache API may be unavailable in private browsing; logout still proceeds.
  }
  try {
    sessionStorage.removeItem("clasviora-assistant-session");
    for (let index = localStorage.length - 1; index >= 0; index -= 1) {
      const key = localStorage.key(index);
      if (key?.startsWith("clasviora-offline:") || key?.startsWith("clasviora-draft:") || key?.startsWith("clasviora-local-draft:")) localStorage.removeItem(key);
    }
  } catch { /* Browser storage is optional and never blocks logout. */ }
}
