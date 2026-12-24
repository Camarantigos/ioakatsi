// After `vite build`: render every content page through the built SSR handler and save it as
// static HTML in dist/client (what gets deployed), plus 404.html, sitemap.xml and robots.txt.
import { mkdir, readdir, writeFile, rm } from 'node:fs/promises';
import { join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('..', import.meta.url));
const out = join(root, 'dist/client');
const SITE = 'https://ioanniskatsilabros.gr';
const { handleRequest } = await import(join(root, 'dist/server/server.js'));

async function mdFiles(dir) {
  const entries = await readdir(dir, { withFileTypes: true });
  const nested = await Promise.all(entries.map(e => (e.isDirectory() ? mdFiles(join(dir, e.name)) : e.name.endsWith('.md') ? [join(dir, e.name)] : [])));
  return nested.flat();
}

// same rule as src/content.ts fileToPath
const toPath = file => {
  const p = '/' + relative(join(root, 'content'), file).split('\\').join('/').replace(/(^|\/)index\.md$/, '').replace(/\.md$/, '');
  return p.endsWith('/') ? p : p + '/';
};

async function render(path) {
  const res = await handleRequest(new Request(SITE + encodeURI(path), { headers: { accept: 'text/html' } }));
  const html = await res.text();
  if (res.status >= 500 || !html.includes('</html>')) throw new Error(`${path}: HTTP ${res.status}\n${html.slice(0, 500)}`);
  return html;
}

const paths = (await mdFiles(join(root, 'content'))).map(toPath).sort();
let failed = 0;
for (const path of paths) {
  try {
    const html = await render(path);
    if (html.includes('Η σελίδα δεν βρέθηκε')) throw new Error(`${path}: rendered as 404`);
    const dir = join(out, path);
    await mkdir(dir, { recursive: true });
    await writeFile(join(dir, 'index.html'), html);
  } catch (e) {
    failed++;
    console.error(e.message);
  }
}
await writeFile(join(out, '404.html'), await render('/__not-found__/'));

const today = new Date().toISOString().slice(0, 10);
await writeFile(
  join(out, 'sitemap.xml'),
  `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n` +
    paths.map(p => `  <url><loc>${SITE}${encodeURI(p)}</loc><lastmod>${today}</lastmod></url>`).join('\n') +
    `\n</urlset>\n`
);
await writeFile(join(out, 'robots.txt'), `User-agent: *\nAllow: /\n\nSitemap: ${SITE}/sitemap.xml\n`);
await rm(join(root, 'dist/server/uploads'), { recursive: true, force: true }); // public/ copy the server doesn't need

console.log(`prerendered ${paths.length - failed}/${paths.length} pages + 404.html, sitemap.xml, robots.txt`);
if (failed) process.exit(1);
