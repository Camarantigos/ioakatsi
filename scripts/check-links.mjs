// Check every internal href/src in dist/client resolves to a built page or file. Run after `npm run build`.
import { readdir, readFile, stat } from 'node:fs/promises';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const out = fileURLToPath(new URL('../dist/client', import.meta.url));

async function htmlFiles(dir) {
  const entries = await readdir(dir, { withFileTypes: true });
  const nested = await Promise.all(
    entries.map(e => (e.isDirectory() ? (e.name === 'uploads' || e.name === 'assets' ? [] : htmlFiles(join(dir, e.name))) : e.name.endsWith('.html') ? [join(dir, e.name)] : []))
  );
  return nested.flat();
}

const exists = p => stat(p).then(() => true, () => false);
const broken = new Map();
const pages = await htmlFiles(out);
for (const file of pages) {
  const html = await readFile(file, 'utf8');
  for (const [, url] of html.matchAll(/\b(?:href|src)="(\/[^"#?]*)/g)) {
    if (url.startsWith('//')) continue;
    let path;
    try {
      path = decodeURIComponent(url.replace(/&amp;/g, '&'));
    } catch {
      path = url;
    }
    const target = path.endsWith('/') ? join(out, path, 'index.html') : join(out, path);
    if (!(await exists(target)) && !(await exists(join(out, path, 'index.html')))) {
      (broken.get(path) ?? broken.set(path, new Set()).get(path)).add(file.slice(out.length));
    }
  }
}
for (const [path, from] of broken) console.log(`BROKEN ${path}\n   from ${[...from].slice(0, 3).join(', ')}${from.size > 3 ? ` (+${from.size - 3})` : ''}`);
console.log(`${pages.length} pages checked, ${broken.size} broken link targets`);
process.exit(broken.size ? 1 : 0);
