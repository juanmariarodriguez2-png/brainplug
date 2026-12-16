// Load files and folders with the browser engine and print every item, to compare with the Python package:
//   node tests/js/load_items.mjs '<"who you are" as JSON>' <file or folder>...
// Files are dropped one by one; a folder is dropped as a folder (its files carry its name).
import fs from 'node:fs';
import path from 'node:path';
import { load } from '../../docs/app/engine/sources.js';

const [me, ...paths] = process.argv.slice(2);
const inputs = [];
async function add(file, rel, inside) {
  inputs.push({ path: rel, blob: await fs.openAsBlob(file), mtime: fs.statSync(file).mtimeMs, inside });
}
async function walk(dir, rel) {
  for (const name of fs.readdirSync(dir).sort()) {
    const full = path.join(dir, name);
    if (fs.statSync(full).isDirectory()) await walk(full, `${rel}/${name}`);
    else await add(full, `${rel}/${name}`, true);
  }
}
for (const p of paths) {
  if (fs.statSync(p).isDirectory()) await walk(p, path.basename(p));
  else await add(p, path.basename(p), false);
}
const { items, notes } = await load(inputs, { me: JSON.parse(me) });
console.log(JSON.stringify({
  notes,
  items: items.map(i => ({ id: i.id, title: i.title, created: i.created, source: i.source, kind: i.kind, text: i.text,
    parts: i.parts, size: i.size, links: i.links, tags: i.tags, msgs: i.msgs || [], dated: i.dated, words: i.words })),
}));
