"""One-off migration: WordPress dump + uploads -> content/**/*.md + public/uploads.

Run: scripts/.venv/bin/python -I scripts/migrate.py
Every page/post keeps its old URL in `path`. Each writing (PDF with text) and each song/video
becomes its own item .md; section pages keep their original HTML with links rewritten to items.
"""
import html, json, re, shutil, sys, unicodedata
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import wpdump, pdftext  # noqa: E402

UPLOADS = ROOT / 'backup/files/wp-content/uploads'
CONTENT, PUBLIC = ROOT / 'content', ROOT / 'public/uploads'
SITE = 'https://ioanniskatsilabros.gr'

# Pages whose links become items, in priority order: an item lives under the first page that lists it.
ITEM_PAGES = ['στίχοι-τραγουδιών', 'ηχογραφήματα-τραγουδιών', 'a-κοινωνικά-φιλοσοφικά', 'προσωπικά-ψυχολογικά',
              'θεατρικά', 'λογοτεχνικά', 'μουσική', 'τελευταίες-αναρτήσεις-2']
DIRECT_PAGES = {'home', 'piano-trio', 'sinfonietta-σε-τρία-μέρη', 'ενορχηστρώσεις-μεταγραφές'}  # links stay as-is
SCORE_PAGES = {'μουσική', 'piano-trio', 'sinfonietta-σε-τρία-μέρη'}  # their PDFs are scores, not text
MAX_ITEM_PAGES = 30  # longer PDFs are books: linked directly, not extracted

report = {'missing_files': set(), 'pdf_status': {}, 'notes': []}


# ---------- helpers ----------
def strip_accents(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')

def norm_title(t):
    """Key for matching the same song/writing across pages."""
    t = strip_accents(t.lower())
    t = re.sub(r'\(.*?\)|«.*?»', ' ', t)
    t = re.sub(r'[\d/.,;:!?’\'"«»–\-]+', ' ', t)
    return ' '.join(t.split())

def slugify(t):
    """Like WordPress sanitize_title for Greek: lowercase, keep accents, punctuation removed."""
    t = re.sub(r'[^\w\s-]', '', t.lower().replace('’', '').replace("'", ''))
    return re.sub(r'[\s_-]+', '-', t).strip('-')

DATE_RE = re.compile(r'[.\s(]*(\d{1,2}/\d{1,2}/\d{2,4}|\d{1,2}ος/\d{4}|\d{4}(?:,\s*\d{4})?)\)?\.?\s*$')

def split_date(text):
    """'Ζωή νεκρή. 2013' -> ('Ζωή νεκρή', '2013')."""
    text = ' '.join(text.split())
    m = DATE_RE.search(text)
    if m and m.start() > 0:
        return text[:m.start()].rstrip(' .('), m.group(1)
    return text.rstrip(' .'), None

def yt_id(url):
    m = re.search(r'(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/embed/)([\w-]{11})', url)
    return m and m.group(1)

def local(url):
    """Absolute site URL -> site path; uploads move to /uploads/."""
    url = html.unescape(unquote(url))
    url = re.sub(r'^https?://(www\.)?ioanniskatsilabros\.gr', '', url)
    return url.replace('/wp-content/uploads/', '/uploads/')

def upload_name(path):
    return path.split('/uploads/', 1)[1] if '/uploads/' in path else None


# ---------- WordPress HTML -> clean HTML ----------
BLOCK = r'(?:h[1-6]|p|div|ul|ol|li|hr|audio|figure|table|blockquote)'

def wpautop(s):
    """Simplified WordPress wpautop: blank lines -> paragraphs, single newlines -> <br>."""
    out = []
    for chunk in re.split(r'\n\s*\n', s.strip()):
        chunk = chunk.strip()
        if not chunk:
            continue
        lines = chunk.split('\n')
        joined = lines[0]
        for prev, line in zip(lines, lines[1:]):
            block_edge = re.search(rf'</?{BLOCK}[^>]*>\s*$', prev) or re.match(rf'\s*</?{BLOCK}\b', line)
            joined += ('\n' if block_edge else '<br>\n') + line
        out.append(joined if re.match(rf'<{BLOCK}\b', joined) else f'<p>{joined}</p>')
    return '\n\n'.join(out)

def attrs(s):
    return dict(re.findall(r'(\w+)="([^"]*)"', s))

def clean_html(content, attachments):
    c = content.replace('\r', '')
    c = re.sub(r'\[fusion_content_boxes[^\]]*\]', '<div class="content-boxes">', c)
    c = c.replace('[/fusion_content_boxes]', '</div>')
    c = re.sub(r'\[fusion_content_box([^\]]*)\]',
               lambda m: '<div class="content-box"><h2><a href="{}">{}</a></h2>'.format(
                   local(attrs(m.group(1)).get('link', '')), attrs(m.group(1)).get('title', '')), c)
    c = c.replace('[/fusion_content_box]', '</div>')
    c = re.sub(r'\[fusion_button([^\]]*)\]([^\[]*)\[/fusion_button\]',
               lambda m: '<p class="button-wrap"><a class="button" href="{}">{}</a></p>'.format(
                   local(attrs(m.group(1)).get('link', '')),
                   m.group(2).strip() or attrs(m.group(1)).get('title', '')), c)
    c = re.sub(r'\[fusion_separator[^\]]*\](\[/fusion_separator\])?', '<hr>', c)
    c = re.sub(r'\[gallery([^\]]*)\]', lambda m: gallery(attrs(m.group(1)), attachments), c)
    c = re.sub(r'\[audio([^\]]*)\](\[/audio\])?',
               lambda m: '<audio controls preload="none" src="{}"></audio>'.format(
                   local(next(v for k, v in attrs(m.group(1)).items() if k in ('mp3', 'src')))), c)
    c = re.sub(r'\[/?fusion_[^\]]*\]', '\n\n', c)
    c = c.replace('&nbsp;', '\u00a0')
    c = re.sub(r'(href|src)="([^"]+)"', lambda m: f'{m.group(1)}="{local(m.group(2))}"', c)
    c = re.sub(r'<img [^>]*wp-image-13147[^>]*>', '', c)  # the "5.png" title banner: the layout draws it
    c = re.sub(r'\s(width|height)="\d+"', '', c)
    return wpautop(c)

def gallery(a, attachments):
    figs = []
    for i in a.get('ids', '').split(','):
        f = attachments.get(i.strip())
        if f:
            figs.append(f'<a href="/uploads/{f["file"]}"><img src="/uploads/{f["medium"]}" alt="{html.escape(f["title"])}" loading="lazy"></a>')
    return '<div class="gallery">' + ''.join(figs) + '</div>'

def text_of(h):
    return ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', h)).split())


# ---------- PDF text -> markdown ----------
def text_to_md(text, title):
    lines = [l.rstrip() for l in text.replace('\r', '').split('\n')]
    while lines and not lines[0].strip():
        lines.pop(0)
    if lines and norm_title(lines[0]) and norm_title(lines[0]) in norm_title(title) + ' ' + norm_title(title):
        lines.pop(0)  # PDF repeats the title on its first line
    out, blank = [], 0
    for l in lines:
        if not l.strip():
            blank += 1
            continue
        if out and blank:
            out.append('')
        blank = 0
        indent = len(l) - len(l.lstrip(' '))
        body = re.sub(r'([\\*_`\[\]<])', r'\\\1', l.strip())
        body = re.sub(r'^(#|>|[-+*](?=\s)|\d+(?=[.)]\s))', r'\\\1', body)  # don't turn lines into lists/headings
        out.append('\u00a0' * (min(indent, 40) // 2) + body)  # nbsp keeps poem indentation, never a code block
    return '\n'.join(out).strip() + '\n'


# ---------- output ----------
def yaml_str(v):
    return json.dumps(v, ensure_ascii=False)  # JSON strings are valid YAML

PENDING = {}  # url path -> (meta, body)

def write_md(path, meta, body):
    PENDING[path] = (meta, body)

def flush_md():
    """The folder layout is the URL: /a/b/ -> content/a/b.md, or content/a/b/index.md when /a/b/ has children."""
    for path, (meta, body) in PENDING.items():
        has_children = any(o != path and o.startswith(path) for o in PENDING)
        rel = 'index.md' if path == '/' else path.strip('/') + ('/index.md' if has_children else '.md')
        write_file(CONTENT / rel, meta, body)

def write_file(p, meta, body):
    p.parent.mkdir(parents=True, exist_ok=True)
    fm = []
    for k, v in meta.items():
        if v in (None, '', []):
            continue
        if isinstance(v, list):
            fm.append(f'{k}:\n' + ''.join(f'  - {yaml_str(x)}\n' for x in v).rstrip('\n'))
        else:
            fm.append(f'{k}: {yaml_str(v)}')
    p.write_text('---\n' + '\n'.join(fm) + '\n---\n\n' + body.strip() + '\n', encoding='utf-8')


def main():
    if CONTENT.exists() and '--force' not in sys.argv:
        sys.exit('content/ already exists (it may hold your edits). Re-run with --force to regenerate it.')
    shutil.rmtree(CONTENT, ignore_errors=True)
    cols, data = wpdump.load(str(ROOT / 'backup/sqldump.sql'))
    rows = lambda t: [dict(zip(cols[t], r)) for r in data.get(t, [])]
    posts = rows('wp_posts')
    meta = {}
    for m in rows('wp_postmeta'):
        meta.setdefault(m['post_id'], {})[m['meta_key']] = m['meta_value']
    byid = {p['ID']: p for p in posts}

    attachments = {}
    for p in posts:
        if p['post_type'] == 'attachment' and '_wp_attached_file' in meta.get(p['ID'], {}):
            f = meta[p['ID']]['_wp_attached_file']
            m = re.search(r's:6:"medium";a:\d+:\{s:4:"file";s:\d+:"([^"]+)"', meta[p['ID']].get('_wp_attachment_metadata', ''))
            medium = (f.rsplit('/', 1)[0] + '/' if '/' in f else '') + m.group(1) if m else f
            attachments[p['ID']] = {'file': f, 'medium': medium, 'title': p['post_title']}

    pub = [p for p in posts if p['post_status'] == 'publish' and p['post_type'] in ('page', 'post')]
    def path_of(p):
        if p['post_type'] == 'post':
            d = p['post_date']
            return f'/{d[:4]}/{d[5:7]}/{d[8:10]}/{unquote(p["post_name"])}/'
        if p['ID'] == '10868':
            return '/'
        parts, q = [], p
        while q:
            parts.insert(0, unquote(q['post_name']))
            q = byid.get(q['post_parent']) if q['post_parent'] != '0' else None
        return '/' + '/'.join(parts) + '/'
    pages = {unquote(p['post_name']): p for p in pub if p['post_type'] == 'page'}

    # ---- 1. collect items from list pages (in priority order) ----
    items, by_key = [], {}   # key: 'pdf:<file>' | 'yt:<id>' | 'title:<norm>'
    page_pdf_count = {}
    def pdf_pages(f):
        if f not in page_pdf_count:
            try:
                import pypdf
                page_pdf_count[f] = len(pypdf.PdfReader(str(UPLOADS / f)).pages)
            except Exception:
                page_pdf_count[f] = 0
        return page_pdf_count[f]

    def links(p):
        """[(href, text)] with consecutive same-href links merged (the old HTML split some titles)."""
        out = []
        for href, inner in re.findall(r'<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>', p['post_content'], re.S):
            href, text = local(href), text_of(inner)
            if out and out[-1][0] == href:
                out[-1] = (href, (out[-1][1] + ('' if len(out[-1][1]) < 2 else ' ') + text).strip())
            elif text:
                out.append((href, text))
        return out

    direct_files = set()
    for slug in DIRECT_PAGES | SCORE_PAGES:
        for href, _ in links(pages[slug]):
            if upload_name(href):
                direct_files.add(upload_name(href))

    for slug in ITEM_PAGES:
        page = pages[slug]
        for href, text in links(page):
            title, date = split_date(text)
            f, vid = upload_name(href), yt_id(href)
            if f and f.endswith('.pdf'):
                if f in direct_files or re.search(r'παρτιτούρα|βιβλίο', text, re.I) or slug in SCORE_PAGES:
                    continue
                if not (UPLOADS / f).exists():
                    report['missing_files'].add(f)
                if (UPLOADS / f).exists() and pdf_pages(f) > MAX_ITEM_PAGES:
                    continue
                key = 'pdf:' + f
            elif vid and slug not in SCORE_PAGES - {'μουσική'}:
                key = 'yt:' + vid
            else:
                continue
            it = by_key.get(key)
            if not it and slug in ITEM_PAGES[:2]:  # lyrics + recording of the same song -> one item
                it = by_key.get('title:' + norm_title(title))
            if not it:
                it = {'title': title, 'date': date, 'pdf': None, 'youtube': [], 'section': slug, 'body': None, 'image': None, 'path': None}
                items.append(it)
            if key.startswith('pdf:'):
                it['pdf'] = it['pdf'] or f
            elif vid not in it['youtube']:
                it['youtube'].append(vid)
            it['date'] = it['date'] or date
            by_key[key] = it
            by_key.setdefault('title:' + norm_title(title), it)

    # ---- 2. old posts: attach to their item (keeps the old URL) or stand alone ----
    standalone = []
    for p in pub:
        if p['post_type'] != 'post':
            continue
        title, date = split_date(p['post_title'])
        ls = links(p)
        it = None
        for href, _ in ls:
            k = ('pdf:' + upload_name(href)) if upload_name(href) else ('yt:' + (yt_id(href) or ''))
            it = it or by_key.get(k)
        it = it or by_key.get('title:' + norm_title(title))
        thumb = meta.get(p['ID'], {}).get('_thumbnail_id')
        img = attachments.get(thumb, {}).get('file') if thumb else None
        body = clean_html(p['post_content'], attachments)
        own_text = len(text_of(re.sub(r'<a [^>]*>.*?</a>', '', body))) > 300
        if it:
            it['path'] = path_of(p)
            it['date'] = it['date'] or date
            it['image'] = it['image'] or img
            if own_text:
                it['body'] = body
        else:
            standalone.append(p)

    # ---- 3. write items ----
    used_slugs = {}
    for it in items:
        if not it['path']:
            base = slugify(it['title']) or 'item'
            n = used_slugs[(it['section'], base)] = used_slugs.get((it['section'], base), 0) + 1
            it['path'] = f'/{it["section"]}/{base}{"" if n == 1 else "-" + str(n)}/'
        if it['body'] is None and it['pdf'] and (UPLOADS / it['pdf']).exists():
            text, status = pdftext.extract(str(UPLOADS / it['pdf']))
            report['pdf_status'][it['pdf']] = status
            it['body'] = text_to_md(text, it['title']) if status in ('ok', 'repaired') else ''
        write_md(it['path'], {
            'title': it['title'], 'date': it['date'],
            'youtube': [f'https://youtu.be/{v}' for v in it['youtube']],
            'pdf': f'/uploads/{it["pdf"]}' if it['pdf'] and (UPLOADS / it['pdf']).exists() else None,
            'image': f'/uploads/{it["image"]}' if it['image'] else None,
        }, it['body'] or '')

    # ---- 4. write pages (links rewritten to items) ----
    def rewrite_links(h):
        def sub(m):
            href = m.group(2)
            f, vid = upload_name(href), yt_id(href)
            it = by_key.get('pdf:' + f) if f else by_key.get('yt:' + vid) if vid else None
            return m.group(1) + (it['path'] if it else href) + m.group(3)
        return re.sub(r'(<a [^>]*href=")([^"]+)("[^>]*>)', sub, h)

    for p in pub:
        if p['post_type'] == 'page' or p in standalone:
            body = rewrite_links(clean_html(p['post_content'], attachments))
            # links to items open in the same tab; PDFs/YouTube keep target=_blank
            body = re.sub(r'(<a [^>]*href="/(?!uploads/)[^"]*")\s+target="_blank"(\s+rel="[^"]*")?', r'\1', body)
            title, date = split_date(p['post_title']) if p['post_type'] == 'post' else (p['post_title'], None)
            path = path_of(p)
            write_md(path, {'title': title, 'date': date,
                           'layout': 'home' if path == '/' else None}, body)

    flush_md()

    # ---- 5. copy referenced uploads ----
    PUBLIC.mkdir(parents=True, exist_ok=True)
    refs = set()
    for md in CONTENT.rglob('*.md'):
        refs |= set(re.findall(r'/uploads/([^"\s)<>]+)', md.read_text(encoding='utf-8')))
    refs.add('5.png')
    copied = 0
    for f in sorted(refs):
        src = UPLOADS / html.unescape(f)
        if src.is_file():
            dst = PUBLIC / html.unescape(f)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst); copied += 1
        else:
            report['missing_files'].add(f)

    # ---- 6. report ----
    secs = {}
    for it in items:
        secs[it['section']] = secs.get(it['section'], 0) + 1
    st = {}
    for s in report['pdf_status'].values():
        st[s] = st.get(s, 0) + 1
    lines = ['# Migration report', '', f'- Items: {len(items)}', f'- Pages: {len(pages)}, standalone posts: {len(standalone)}',
             f'- Uploads copied: {copied}', '', '## Items per section', *[f'- {k}: {v}' for k, v in secs.items()],
             '', '## PDF text extraction', *[f'- {k}: {v}' for k, v in st.items()],
             *[f'  - {f}: {s}' for f, s in report['pdf_status'].items() if s not in ('ok', 'repaired')],
             '', '## Missing files', *([f'- {f}' for f in sorted(report['missing_files'])] or ['- none']),
             '', '## Songs with only lyrics or only a recording',
             *[f'- {it["title"]}: ' + ('lyrics only' if it['pdf'] else 'recording only')
               for it in items if it['section'] in ITEM_PAGES[:2] and bool(it['pdf']) != bool(it['youtube'])]]
    (ROOT / 'migration-report.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('\n'.join(lines[:12]))


if __name__ == '__main__':
    main()
