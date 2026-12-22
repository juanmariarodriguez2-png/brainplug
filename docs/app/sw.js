// Lets the installed app open without a connection, and receives what other apps share with it.
// It keeps the app's own files. What you add is never kept here, except a file shared from
// another app, for the moment it takes the page to pick it up.
const APP = 'brainplug-app-1', SHARED = 'brainplug-shared';
const FILES = ['./', 'phone.js', 'worker.js', 'viewer.tpl.html', 'manifest.webmanifest', 'icons/192.png',
  'engine/index.js', 'engine/analysis.js', 'engine/brain.js', 'engine/sources.js', 'engine/stopwords.js', 'engine/zip.js',
  'vendor/fflate.js', 'vendor/pdf.min.mjs', 'vendor/pdf.worker.min.mjs',
  '../site.css', '../fonts/inter-latin.woff2', '../icon.svg', '../favicon.ico'];
const PATIENCE = 4000;  // ms to wait for a slow network before using the kept copy

self.addEventListener('install', e => {
  e.waitUntil(caches.open(APP).then(c => c.addAll(FILES)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil((async () => {
    for (const key of await caches.keys()) if (key.startsWith('brainplug-app-') && key !== APP) await caches.delete(key);
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (url.origin !== location.origin) return;
  if (e.request.method === 'POST' && url.pathname === new URL('share', location).pathname) e.respondWith(receive(e.request));
  else if (e.request.method === 'GET') e.respondWith(newest(e, url));
});

// The site's version when there is a connection, so an update never waits; the kept one when there is not.
async function newest(e, url) {
  const key = url.origin + url.pathname;  // ?lang= and the like do not change the file
  const cache = await caches.open(APP);
  const kept = await cache.match(key);
  const network = fetch(e.request);
  if (!kept) return network;
  e.waitUntil(network.then(r => (r.ok && !r.redirected ? cache.put(key, r.clone()) : null)).catch(() => {}));
  const slow = new Promise(resolve => { setTimeout(resolve, PATIENCE, null); });
  const fresh = await Promise.race([network.then(r => (r.ok ? r.clone() : null)).catch(() => null), slow]);
  return fresh || kept;
}

async function receive(request) {
  const files = (await request.formData()).getAll('files').filter(f => f instanceof File);
  const cache = await caches.open(SHARED);
  await Promise.all(files.map((file, i) => cache.put(new URL(`shared/${Date.now()}-${i}`, location).href, new Response(file, {
    headers: { 'x-name': encodeURIComponent(file.name), 'x-mtime': String(file.lastModified) },
  }))));
  return Response.redirect(new URL('./', location).href, 303);
}
