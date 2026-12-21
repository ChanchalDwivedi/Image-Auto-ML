const CACHE = "image-automl-shell-v3";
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
  const publicAsset = url.pathname.startsWith("/_next/static/") || PUBLIC_PAGES.has(url.pathname);
  if (request.method !== "GET" || url.origin !== self.location.origin || !publicAsset || url.pathname.startsWith("/dashboard") || url.pathname.startsWith("/auth/") || request.headers.has("authorization")) return;
  event.respondWith(fetch(request).then((response) => {
    const cacheControl = response.headers.get("cache-control") ?? "";
    if (response.ok && !cacheControl.includes("private") && !cacheControl.includes("no-store")) {
      const copy = response.clone();
      void caches.open(CACHE).then((cache) => cache.put(request, copy));
    }
    return response;
  }).catch(() => caches.match(request).then((cached) => cached ?? caches.match("/offline"))));
});
