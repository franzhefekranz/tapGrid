// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Taxis Instruments – tapGrid (https://github.com/franzhefekranz/tapGrid)
//
// Service Worker der Handy-Seite: hält Seite, Skript und Logo vor, damit sie ohne Netz öffnet.
// Die Seite selbst kommt zuerst vom Server (aktuelle Version), ohne Netz aus dem Speicher.
// API-Aufrufe werden nie zwischengespeichert.
const SPEICHER = "tapgrid-mobil-v1";
const DATEIEN = ["/mobil/", "/static/mobil.js", "/static/tapgrid_mark.svg", "/mobil/manifest.webmanifest"];

self.addEventListener("install", (ev) => {
  ev.waitUntil(caches.open(SPEICHER).then((c) => c.addAll(DATEIEN)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (ev) => {
  ev.waitUntil(caches.keys()
    .then((ks) => Promise.all(ks.filter((k) => k !== SPEICHER).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener("fetch", (ev) => {
  const url = new URL(ev.request.url);
  if (ev.request.method !== "GET" || url.origin !== location.origin || url.pathname.startsWith("/api/")) return;
  const name = url.pathname === "/mobil/index.html" ? "/mobil/" : url.pathname;
  if (!DATEIEN.includes(name)) return;
  // Netz zuerst (kurze Wartezeit), damit Updates ankommen; ohne Netz die gespeicherte Fassung.
  // Die Seite wird auch mit ?stempeln=1 aus dem Speicher geliefert.
  ev.respondWith((async () => {
    const c = await caches.open(SPEICHER);
    try {
      const ctrl = new AbortController();
      const t = setTimeout(() => ctrl.abort(), 3000);
      const r = await fetch(name === "/mobil/" ? ev.request : name, { signal: ctrl.signal, cache: "no-store" });
      clearTimeout(t);
      if (r.ok) c.put(name, r.clone());
      return r;
    } catch (e) {
      return (await c.match(name)) || Response.error();
    }
  })());
});
