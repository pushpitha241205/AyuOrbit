const CACHE_NAME = "ayuorbit-shell-v7";
const SHELL_ASSETS = [
  "/",
  "/index.html",
  "/login.html",
  "/register.html",
  "/forgot-password.html",
  "/offline.html",
  "/assets/css/ayuorbit.css",
  "/assets/img/ayuorbit-logo.svg",
  "/assets/img/icon-192.png",
  "/assets/img/icon-512.png",
  "/assets/img/wallpaper-snow.svg",
  "/assets/img/wallpaper-serenity.svg",
  "/assets/img/wallpaper-sunrise.svg",
  "/assets/img/wallpaper-ocean-orbit.svg",
  "/assets/img/tablet-metformin.png",
  "/assets/img/tablet-amlodipine.png",
  "/assets/img/tablet-capsule.svg",
  "/assets/js/api.js",
  "/assets/js/i18n.js",
  "/assets/js/timezone.js",
  "/assets/js/auth.js",
  "/assets/js/wallpaper.js",
  "/assets/js/pwa-install.js",
  "/assets/js/alarm.js"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_ASSETS)).catch(() => null)
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (url.pathname.startsWith("/api/") || event.request.method !== "GET") {
    return;
  }
  event.respondWith(
    fetch(event.request).catch(() =>
      caches.match(event.request).then((cached) => cached || caches.match("/offline.html"))
    )
  );
});
