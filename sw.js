"use strict";
const CACHE = "syl-v4";
const APP_FILES = ["./", "./index.html", "./manifest.json"];
self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(APP_FILES)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(
    caches.keys()
      .then(ks => Promise.all(ks
        .filter(k => k.startsWith("syl-") && k !== CACHE)
        .map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});
self.addEventListener("fetch", e => {
  if (e.request.method !== "GET" || new URL(e.request.url).origin !== self.location.origin) return;
  e.respondWith(
    caches.match(e.request, {ignoreSearch:true})
      .then(r => r || fetch(e.request).catch(err => {
        if (e.request.mode === "navigate") return caches.match("./index.html");
        throw err;
      }))
  );
});