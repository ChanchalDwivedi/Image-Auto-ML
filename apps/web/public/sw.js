const CACHE = "image-automl-shell-v4";
const SHELL = ["/", "/offline"];
const PUBLIC_PAGES = new Set(["/", "/contact", "/docs", "/privacy", "/terms", "/cookies", "/offline"]);

self.addEventListener("message", (event) => {
  if (event.data && event.data.type === "SKIP_WAITING") self.skipWaiting();
});

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", (event) => {
  event.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((key) => key !== CACHE && key.startsWith("image-automl-shell-" )).map((key) => caches.delete(key)))).then(() => self.clients.claim()));
});
self.addEventListener("push", (event) => {
  let data = {};
  try { data = event.data ? event.data.json() : {}; } catch { data = {}; }
  const title = typeof data.title === "string" && data.title.length <= 160 ? data.title : "CLASVIORA AI";
  const body = typeof data.body === "string" && data.body.length <= 500 ? data.body : "A project update is available.";
  event.waitUntil(self.registration.showNotification(title, {
    body,
    tag: typeof data.project_id === "string" ? `project-${data.project_id}` : "clasviora-notification",
    data: { project_id: typeof data.project_id === "string" ? data.project_id : null },
  }));
});
self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const projectId = event.notification.data?.project_id;
  const target = projectId ? `/dashboard/projects/${encodeURIComponent(projectId)}` : "/dashboard/notifications";
  event.waitUntil(clients.matchAll({ type: "window", includeUncontrolled: true }).then((windows) => {
    const existing = windows.find((client) => "focus" in client);
    if (existing) { existing.navigate(target); return existing.focus(); }
    return clients.openWindow(target);
  }));
});
self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);
  // Next development bundles are content-addressed during a running dev
  // session but are not safe to persist in the shell cache. A stale bundle can
  // prevent hydrated controls and auth changes from reaching the page.
  const nextBundle = url.pathname.startsWith("/_next/");
  const publicAsset = PUBLIC_PAGES.has(url.pathname);
  if (request.method !== "GET" || url.origin !== self.location.origin || request.headers.has("authorization")) return;
  if (nextBundle) return;
  // Private dashboard HTML is never cached. When a user is already offline,
  // return the existing public shell instead of exposing a browser error page;
  // the shell contains no account data and is already in the public cache.
  if (request.mode === "navigate" && (url.pathname.startsWith("/dashboard") || url.pathname.startsWith("/auth/"))) {
    event.respondWith(fetch(request).catch(() => caches.match("/offline")));
    return;
  }
  if (!publicAsset || url.pathname.startsWith("/dashboard") || url.pathname.startsWith("/auth/")) return;
  event.respondWith(fetch(request).then((response) => {
    const cacheControl = response.headers.get("cache-control") ?? "";
    if (response.ok && !cacheControl.includes("private") && !cacheControl.includes("no-store")) {
      const copy = response.clone();
      void caches.open(CACHE).then((cache) => cache.put(request, copy));
    }
    return response;
  }).catch(() => caches.match(request).then((cached) => cached ?? caches.match("/offline"))));
});
