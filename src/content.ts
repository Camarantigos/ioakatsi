import { parse } from 'yaml';
import { marked } from 'marked';
import { asWritten } from './markdown';

// Every .md file under content/ is a page; its location is its URL:
//   content/index.md -> /   content/a/b.md -> /a/b/   content/a/index.md -> /a/
const files = import.meta.glob('/content/**/*.md', { query: '?raw', import: 'default' }) as Record<
  string,
  () => Promise<string>
>;

export function fileToPath(file: string) {
  const p = file.slice('/content'.length).replace(/(\/index)?\.md$/, '');
  return p.endsWith('/') ? p : p + '/';
}

const loaders = new Map(Object.entries(files).map(([file, load]) => [fileToPath(file), load]));
export const allPaths = [...loaders.keys()].sort();

export type Page = {
  path: string;
  title: string;
  date?: string;
  youtube: string[];
  pdf?: string;
  image?: string;
  layout?: string;
  description?: string;
  html: string;
};

/** "/%CE%B1/" or "/α" -> "/α/" */
export function normalizePath(pathname: string) {
  let p = pathname;
  try {
    p = decodeURIComponent(pathname);
  } catch {}
  return p.endsWith('/') ? p : p + '/';
}

export async function loadPage(pathname: string): Promise<Page | null> {
  const path = normalizePath(pathname);
  const load = loaders.get(path);
  if (!load) return null;
  const raw = (await load()).replace(/^\uFEFF/, '').replace(/\r\n?/g, '\n'); // files saved on Windows
  const m = raw.match(/^---\n([\s\S]*?)\n---\n?([\s\S]*)$/);
  const meta = (m ? parse(m[1]) : {}) ?? {};
  const body = m ? m[2] : raw;
  const html = (marked.parse(asWritten(body), { breaks: true, async: false }) as string)
    // files in /uploads are not app routes: keep the router's hands off them
    .replace(/<a (?![^>]*\brel=)([^>]*href="\/uploads\/)/g, '<a rel="external" $1');
  const youtube = meta.youtube ? [].concat(meta.youtube) : [];
  return {
    path,
    title: String(meta.title ?? ''),
    date: meta.date ? String(meta.date) : undefined,
    youtube,
    pdf: meta.pdf,
    image: meta.image,
    layout: meta.layout,
    description: meta.description ?? summary(html),
    html,
  };
}

function summary(html: string) {
  const text = html
    .replace(/<[^>]+>/g, ' ')
    .replace(/&[a-z#0-9]+;/gi, ' ')
    .replace(/\s+/g, ' ')
    .trim();
  return text.length > 160 ? text.slice(0, 157).replace(/\s\S*$/, '') + '…' : text;
}

export function youtubeId(url: string) {
  return url.match(/(?:youtube\.com\/watch\?v=|youtu\.be\/|youtube\.com\/embed\/)([\w-]{11})/)?.[1];
}
