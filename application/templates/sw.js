{% load static %}// Service worker d'AYKAN Gestion (NF-06) : app shell en cache, tournée et dépôt disponibles hors ligne.
// Les saisies hors ligne ne passent pas par ici : elles attendent dans IndexedDB (aykan/js/hors-ligne.js).
const VERSION = "aykan-{{ version }}";
const SHELL = [
  "{% static 'aykan/tokens.css' %}", "{% static 'aykan/aykan.css' %}", "{% static 'aykan/app.css' %}",
  "{% static 'aykan/utilitaires.css' %}", "{% static 'aykan/js/confirmer.js' %}",
  "{% static 'aykan/js/app.js' %}", "{% static 'aykan/js/hors-ligne.js' %}", "{% static 'vendor/htmx.min.js' %}",
  "{% static 'aykan/fonts/inter-latin-wght-normal.woff2' %}", "{% url 'core:hors_ligne' %}",
];
const PAGES_TERRAIN = ["/tournee/", "/stock/"];

self.addEventListener("install", (e) => {
  // cache: "reload" : la nouvelle version prend les fichiers au serveur, jamais la copie du cache HTTP du navigateur
  // (sans empreinte dans le nom en développement, un app.css périmé restait sinon servi sous la nouvelle version).
  const requetes = SHELL.map((u) => new Request(u, { cache: "reload" }));
  e.waitUntil(caches.open(VERSION).then((c) => c.addAll(requetes)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((cles) => Promise.all(cles.filter((k) => k !== VERSION).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/static/")) {
    e.respondWith(caches.match(req).then((r) => r || fetch(req).then((rep) => {
      const copie = rep.clone(); caches.open(VERSION).then((c) => c.put(req, copie)); return rep;
    })));
    return;
  }
  if (req.mode === "navigate" && PAGES_TERRAIN.some((p) => url.pathname.startsWith(p))) {
    // Réseau d'abord ; hors ligne, la dernière version vue de la page.
    // ignoreVary : les pages portent « Vary: Accept-Language, Cookie » (LocaleMiddleware, sessions) et celles
    // gardées à l'avance sont rangées sous leur seule adresse ; sans lui, une navigation qui annonce sa langue
    // ne les retrouvait pas et le chauffeur voyait « page pas ouverte avant la coupure ».
    e.respondWith(fetch(req).then((rep) => {
      if (rep.ok && !rep.redirected) { const copie = rep.clone(); caches.open(VERSION).then((c) => c.put(req, copie)); }
      return rep;
    }).catch(() => caches.match(req, { ignoreVary: true })
      .then((r) => r || caches.match("{% url 'core:hors_ligne' %}"))));
  }
});

self.addEventListener("message", (e) => {
  // La tournée demande de garder ses pages de confirmation pour une coupure à venir.
  if (e.data && e.data.type === "mettre-en-cache") {
    caches.open(VERSION).then((c) => Promise.all(e.data.urls.map((u) =>
      fetch(u, { credentials: "same-origin" }).then((rep) => { if (rep.ok && !rep.redirected) return c.put(u, rep); }).catch(() => null))));
  }
});
