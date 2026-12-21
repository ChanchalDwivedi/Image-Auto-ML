"use client";

import type { QueryClient } from "@tanstack/react-query";

const PREFIX = "clasviora-offline:";
const MAX_AGE_MS = 24 * 60 * 60 * 1000;
const SAFE_KEYS = new Set(["profile", "summary", "projects", "project", "evaluation", "preferences"]);

function storageKey(userId: string) { return `${PREFIX}${userId}`; }

export function restoreOfflineQueries(queryClient: QueryClient, userId: string): boolean {
  try {
    const raw = localStorage.getItem(storageKey(userId));
    if (!raw) return false;
    const snapshot = JSON.parse(raw) as { savedAt?: number; entries?: Array<{ key: unknown[]; data: unknown }> };
    if (!snapshot.savedAt || Date.now() - snapshot.savedAt > MAX_AGE_MS || !Array.isArray(snapshot.entries)) return false;
    for (const entry of snapshot.entries) {
      if (!Array.isArray(entry.key) || typeof entry.key[0] !== "string" || !SAFE_KEYS.has(entry.key[0])) continue;
      queryClient.setQueryData(entry.key, entry.data);
    }
    return snapshot.entries.length > 0;
  } catch { return false; }
}

export function persistOfflineQueries(queryClient: QueryClient, userId: string): void {
  if (!navigator.onLine) return;
  try {
    const entries = queryClient.getQueryCache().getAll()
      .filter((query) => typeof query.queryKey[0] === "string" && SAFE_KEYS.has(query.queryKey[0] as string) && query.state.data !== undefined)
      .map((query) => ({ key: query.queryKey, data: query.state.data }));
    localStorage.setItem(storageKey(userId), JSON.stringify({ savedAt: Date.now(), entries }));
  } catch { /* Private browsing or quota exhaustion never blocks the app. */ }
}

export function clearOfflineQueries(): void {
  try {
    for (let index = localStorage.length - 1; index >= 0; index -= 1) {
      const key = localStorage.key(index);
      if (key?.startsWith(PREFIX)) localStorage.removeItem(key);
    }
  } catch { /* Logout must continue even when storage is unavailable. */ }
}
