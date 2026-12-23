// Dashboard installabile (v9.3.0): il service worker serve solo per «Aggiungi a schermata Home». Niente cache: i dati
// sono sempre quelli del server (e la dashboard senza server non ha senso).
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", () => {});
