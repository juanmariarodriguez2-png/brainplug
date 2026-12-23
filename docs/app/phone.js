// What makes the web app an app on a phone: installing it, opening it without a connection,
// receiving files that other apps share, and keeping the last result on the device.
const SHARED = 'brainplug-shared';
const apple = /iPhone|iPad|iPod/.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);

export const touch = matchMedia('(pointer: coarse)').matches;
export const installed = matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;

export function startWorker() {
  if ('serviceWorker' in navigator) navigator.serviceWorker.register(new URL('./sw.js', import.meta.url)).catch(() => { /* works online all the same */ });
}

// Calls back with 'button' when the browser can install the app itself, or 'apple' where only the person can.
let offer = null;
export function onInstallable(show) {
  if (installed || !touch) return;
  if (apple) show('apple');
  addEventListener('beforeinstallprompt', e => { e.preventDefault(); offer = e; show('button'); });
  addEventListener('appinstalled', () => show(null));
}
export async function install() {
  if (!offer) return;
  const event = offer;
  offer = null;  // a browser lets each offer be used once
  await event.prompt();
}

// Files another app shared: the service worker left them in a cache; they are taken out as they are read.
export async function takeShared() {
  if (!('caches' in window) || !(await caches.has(SHARED))) return [];
  const cache = await caches.open(SHARED), files = [];
  for (const request of await cache.keys()) {
    const kept = await cache.match(request);
    if (!kept) continue;
    files.push(new File([await kept.blob()], decodeURIComponent(kept.headers.get('x-name') || 'shared.txt'),
      { lastModified: +kept.headers.get('x-mtime') || Date.now() }));
    await cache.delete(request);
  }
  return files;
}

// The files that `brainplug --share` writes, one per computer: { name, saved, items, blob }. Null for any other file.
export async function readComputer(file) {
  if (!/\.json$/i.test(file.name)) return null;
  const text = await file.text();
  if (!text.slice(0, 200).includes('brainplug-device')) return null;
  try {
    const data = JSON.parse(text);
    if (data.format !== 'brainplug-device' || !Array.isArray(data.items)) return null;
    return { name: String(data.device || '').trim() || 'computer', saved: String(data.saved || ''), items: data.items.length,
      blob: new Blob([text], { type: 'application/json' }) };
  } catch { return null; }  // cut short while it was syncing
}

// The last result and the computers it came from, on this device only. Used by the installed app: a page in a
// browser keeps nothing.
function store(mode, work) {
  return new Promise((resolve, reject) => {
    const open = indexedDB.open('brainplug', 1);
    open.onupgradeneeded = () => open.result.createObjectStore('result');
    open.onerror = () => reject(open.error);
    open.onsuccess = () => {
      const db = open.result, tx = db.transaction('result', mode), request = work(tx.objectStore('result'));
      tx.oncomplete = () => { db.close(); resolve(request.result); };
      tx.onerror = tx.onabort = () => { db.close(); reject(tx.error); };
    };
  });
}
export const keepResult = html => store('readwrite', s => s.put({ html, saved: Date.now() }, 'last'))
  .then(() => { if (navigator.storage && navigator.storage.persist) navigator.storage.persist().catch(() => {}); });
export const lastResult = () => store('readonly', s => s.get('last'));
export const keepComputers = list => store('readwrite', s => s.put(list, 'computers'));
export const keptComputers = () => store('readonly', s => s.get('computers'));
export const forgetResult = () => store('readwrite', s => s.clear());

// An installed app on an iPhone has no downloads list: the share sheet is how a file is saved there.
export function shareFile(html, name) {
  if (!apple || !installed || !navigator.canShare) return false;
  const files = [new File([html], name, { type: 'text/html' })];
  if (!navigator.canShare({ files })) return false;
  navigator.share({ files }).catch(() => { /* closed without choosing */ });
  return true;
}
