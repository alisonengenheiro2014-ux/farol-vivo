/* Farol Alto service worker: app shell offline, always try the network first for the page so updates arrive */
const C = "farolalto-v31";
const SHELL = ["./", "index.html", "demo.jpg", "logo.png", "modelos/bmw-m4-off.jpg", "modelos/bmw-m4-on.jpg", "modelos/bmw-m4-thumb.jpg", "modelos/audi-estudio-off.jpg", "modelos/audi-estudio-on.jpg", "modelos/audi-estudio-thumb.jpg", "icon-192.png", "icon-512.png", "apple-touch-icon.png", "manifest.webmanifest", "vendor/mp4-muxer.js", "vendor/livephoto.js"];
self.addEventListener("install", e => { e.waitUntil(caches.open(C).then(c => c.addAll(SHELL)).then(() => self.skipWaiting())); });
self.addEventListener("activate", e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== C).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.hostname === "api.openai.com") return;
  if (e.request.mode === "navigate") { e.respondWith(fetch(e.request).then(r => { caches.open(C).then(c => c.put("index.html", r.clone())); return r; }).catch(() => caches.match("index.html"))); return; }
  e.respondWith(caches.match(e.request).then(hit => hit || fetch(e.request).then(r => { if (r.ok && u.origin === location.origin) { const cp = r.clone(); caches.open(C).then(c => c.put(e.request, cp)); } return r; })));
});
