const CACHE = "vektor-v1-" + self.registration.scope;
self.addEventListener("install", (e) =>
  e.waitUntil(
    caches
      .open(CACHE)
      .then((c) =>
        c.addAll([
          "./",
          "index.html",
          "manifest.json",
          "icon192.png",
          "icon512.png",
        ]),
      )
      .then(() => self.skipWaiting()),
  ),
);
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (
    e.request.method !== "GET" ||
    (u.origin !== location.origin && u.hostname !== "cdnjs.cloudflare.com")
  )
    return;
  // Haber akışı her zaman ağdan gelir; eski başlıklar güncelmiş gibi gösterilmez.
  if (u.origin === location.origin && u.pathname.endsWith("/news.json")) {
    e.respondWith(fetch(e.request, {cache: "no-store"}));
    return;
  }
  const data = u.pathname.endsWith("/data.json"),
    key = data ? new URL("data.json", self.registration.scope).href : e.request;
  e.respondWith(
    (async () => {
      const cache = await caches.open(CACHE);
      try {
        const r = await fetch(e.request);
        if (!r.ok && r.type !== "opaque") throw Error();
        if (data) await r.clone().json();
        await cache.put(key, r.clone());
        return r;
      } catch {
        const old = await cache.match(key);
        if (data && old)
          return new Response(await old.text(), {
            headers: { "content-type": "application/json", "X-Offline": "1" },
          });
        return old || Response.error();
      }
    })(),
  );
});
