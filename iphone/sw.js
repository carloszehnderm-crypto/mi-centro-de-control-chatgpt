/* Mis Temas · guarda en el teléfono el portal, la lista y la herramienta de documentos
   para que abran aunque no haya internet. Con internet siempre se usa lo más nuevo. */
var V = "mistemas-sw-1";
var BASE = new URL("./", self.location.href).pathname;           /* /…/iphone/ */
var NUCLEO = ["./", "index.html", "manifest.webmanifest", "icono-azul-180.png", "icono-azul-192.png",
              "icono-azul-512.png", "catalogo.enc.json", "apps/documentos-vehiculo.enc.json"];

self.addEventListener("install", function (e) {
  e.waitUntil(caches.open(V).then(function (c) {
    return Promise.all(NUCLEO.map(function (u) {
      return fetch(new Request(u, { cache: "reload" })).then(function (r) {
        if (r.ok && !r.redirected) return c.put(new URL(u, self.location.href).pathname, r);
      }).catch(function () {});
    }));
  }).then(function () { return self.skipWaiting(); }));
});

self.addEventListener("activate", function (e) {
  e.waitUntil(caches.keys().then(function (ks) {
    return Promise.all(ks.filter(function (k) { return k !== V; }).map(function (k) { return caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }));
});

function esMio(rel) {
  return rel === "" || rel === "index.html" || rel === "manifest.webmanifest" || /^icono-[\w-]+\.png$/.test(rel) ||
         rel === "catalogo.enc.json" || /^apps\/[^\/]+\.enc\.json$/.test(rel);
}

function marcada(r) {                      /* respuesta sacada de lo guardado: la herramienta lo sabe por este encabezado */
  return r.blob().then(function (b) {
    var h = new Headers(r.headers); h.set("X-Cache-SW", "1");
    return new Response(b, { status: r.status, statusText: r.statusText, headers: h });
  });
}

self.addEventListener("fetch", function (e) {
  var rq = e.request;
  if (rq.method !== "GET") return;
  var u = new URL(rq.url);
  if (u.origin !== self.location.origin || u.pathname.indexOf(BASE) !== 0) return;
  if (!esMio(u.pathname.slice(BASE.length))) return;
  e.respondWith(responder(e, rq, u));
});

function responder(e, rq, u) {
  var clave = u.pathname;
  var nav = rq.mode === "navigate";
  var paciente = rq.headers.get("X-Fresco") === "1";                /* "Actualizar lista": espera más a la red */
  var espera = paciente ? 20000 : (nav ? 2000 : (u.pathname.indexOf("/apps/") >= 0 ? 4000 : 2500));
  return caches.open(V).then(function (c) {
    var red = fetch(rq).then(function (r) {
      if (r.ok && !r.redirected && r.status === 200) c.put(clave, r.clone());
      return r;
    });
    e.waitUntil(red.catch(function () {}));                         /* si llega tarde, igual se guarda */
    var tope = new Promise(function (_, no) { setTimeout(function () { no(new Error("tarde")); }, espera); });
    return Promise.race([red, tope]).catch(function () {
      return c.match(clave).then(function (g) {
        if (!g && nav) return c.match(BASE + "index.html").then(function (h) { return h || c.match(BASE); });
        return g;
      }).then(function (g) {
        if (g) return marcada(g);
        return red;                                                 /* no hay nada guardado: esperar a la red */
      });
    });
  });
}
