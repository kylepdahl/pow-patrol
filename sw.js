// Pow Patrol offline cache. Same-origin GET requests only: try the network first so
// forecasts are always fresh, keep a copy, and fall back to that copy when offline.
// Nothing here talks to any other site, and nothing is sent anywhere.
const CACHE = 'pp-v1', MAX = 400;
self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(['./', 'index.html', 'map.html', 'manifest.webmanifest', 'icon-192.png', 'logo.svg']).catch(() => {})));
  self.skipWaiting();
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
async function trim(c) {
  const ks = await c.keys();
  for (let i = 0; i < ks.length - MAX; i++) await c.delete(ks[i]);
}
self.addEventListener('fetch', e => {
  const r = e.request, u = new URL(r.url);
  if (r.method !== 'GET' || u.origin !== location.origin) return;
  e.respondWith((async () => {
    const c = await caches.open(CACHE);
    try {
      const res = await fetch(r);
      if (res.ok && res.type === 'basic') { c.put(r, res.clone()).then(() => trim(c)); }
      return res;
    } catch (err) {
      const hit = await c.match(r, {ignoreSearch: true});
      if (hit) return hit;
      if (r.mode === 'navigate') { const home = await c.match('index.html'); if (home) return home; }
      throw err;
    }
  })());
});
