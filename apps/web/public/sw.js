const CACHE = "image-automl-shell-v2";
const SHELL = ["/", "/offline"];
const PUBLIC_PAGES = new Set(["/", "/about", "/contact", "/docs", "/privacy", "/terms", "/cookies", "/offline"]);

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", (event) => {
  event.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((key) => key !== CACHE && key.startsWith("image-automl-shell-" )).map((key) => caches.delete(key)))).then(() => self.clients.claim()));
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
