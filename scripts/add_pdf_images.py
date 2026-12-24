"""One-off: pull the pictures out of the PDFs behind content/**/*.md and place them in the .md
where they sit in the PDF (before the first text line below the picture's top edge).

Run: scripts/.venv/bin/python -I scripts/add_pdf_images.py
Safe to re-run: a .md that already has pdf-images lines is skipped.
"""
import hashlib, io, re, sys, unicodedata
from pathlib import Path
import pypdf
from pypdf.generic import ContentStream

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import pdftext  # noqa: E402  (Greek font repair)

UP = ROOT / 'public/uploads'
OUT = UP / 'pdf-images'
MIN_SIDE = 120      # smaller pictures are bullets/ornaments
MAX_WIDTH = 1600    # web size


def norm(s):
    """Compare lines ignoring spacing, nbsp, markdown escapes and accents."""
    s = unicodedata.normalize('NFD', s.replace('\\', ''))
    return re.sub(r'\W+', '', ''.join(c for c in s if unicodedata.category(c) != 'Mn')).lower()


def mul(a, b):
    return [a[0]*b[0] + a[1]*b[2], a[0]*b[1] + a[1]*b[3], a[2]*b[0] + a[3]*b[2],
            a[2]*b[1] + a[3]*b[3], a[4]*b[0] + a[5]*b[2] + b[4], a[4]*b[1] + a[5]*b[3] + b[5]]


def image_tops(page, reader):
    """{xobject name: (top y, left x)} for images drawn on the page, from the content stream's CTM."""
    tops, ctm, stack = {}, [1, 0, 0, 1, 0, 0], []
    contents = page.get_contents()
    if contents is None:
        return tops
    for operands, op in ContentStream(contents, reader).operations:
        if op == b'q':
            stack.append(ctm)
        elif op == b'Q' and stack:
            ctm = stack.pop()
        elif op == b'cm':
            ctm = mul([float(x) for x in operands], ctm)
        elif op == b'Do':
            tops.setdefault(str(operands[0]).lstrip('/'), (max(ctm[5], ctm[5] + ctm[3]), min(ctm[4], ctm[4] + ctm[0])))
    return tops


def text_lines(page):
    """[(y, text)] in reading order."""
    lines = []
    def visit(text, cm, tm, *_):
        if text.strip():
            y = mul(tm, cm)[5]
            if lines and abs(lines[-1][0] - y) < 2:
                lines[-1] = (lines[-1][0], lines[-1][1] + text)
            else:
                lines.append((y, text))
    page.extract_text(visitor_text=visit)
    return [(y, t) for y, t in lines if norm(t)]


def save(img, base):
    im = img.image
    if im.width > MAX_WIDTH:
        im = im.resize((MAX_WIDTH, round(im.height * MAX_WIDTH / im.width)))
    alpha = im.mode in ('RGBA', 'LA', 'P') and im.convert('RGBA').getextrema()[3][0] < 255
    name = base + ('.png' if alpha else '.jpg')
    OUT.mkdir(parents=True, exist_ok=True)
    if alpha:
        im.convert('RGBA').save(OUT / name, optimize=True)
    else:
        im.convert('RGB').save(OUT / name, quality=85, optimize=True)
    return name


def process(md_path):
    text = md_path.read_text(encoding='utf-8')
    m = re.search(r'^pdf: "/uploads/(.+?)"', text, re.M)
    if not m or '/uploads/pdf-images/' in text:
        return []
    reader = pypdf.PdfReader(str(UP / m.group(1)))
    pdftext.repair(reader)  # so text lines match the (repaired) .md text
    pages = []
    counts = {}
    for page in reader.pages:
        imgs = [im for im in page.images if min(im.image.size) >= MIN_SIDE]
        for im in imgs:
            h = hashlib.md5(im.image.tobytes()).hexdigest()
            counts[h] = counts.get(h, 0) + 1
            im.hash = h
        pages.append(imgs)
    if not any(pages):
        return []

    title = re.search(r'^title: "(.*)"', text, re.M).group(1)
    head, body = text.split('\n---\n', 1)
    lines = body.split('\n')
    keyed = [norm(l) for l in lines]
    slug = md_path.stem
    cursor, inserts, added, n = 0, [], [], 0
    for page, imgs in zip(reader.pages, pages):
        imgs = [im for im in imgs if counts[im.hash] == 1]  # repeated on several pages = page decoration
        tops = image_tops(page, reader)
        tl = text_lines(page)
        where = lambda im: tops.get(Path(im.name).stem) or tops.get(im.name) or (None, 0)
        # reading order: top to bottom, then left to right for pictures on one row
        for im in sorted(imgs, key=lambda im: (-round((where(im)[0] or 0) / 10), where(im)[1])):
            top = where(im)[0]
            below = next((t for y, t in tl if top is not None and y < top - 1), None)
            # find that line in the .md at/after the cursor; else put the picture at the page's end
            pos = None
            if below:
                k = norm(below)[:25]
                pos = next((i for i in range(cursor, len(lines)) if k and keyed[i].startswith(k[:max(8, len(k))]) or (k and k in keyed[i])), None)
            if pos is None and below:
                pos = cursor  # the line under it isn't in the .md (e.g. the removed title): start of this page
            if pos is None:
                last = norm(tl[-1][1])[:25] if tl else ''
                pos = next((i + 1 for i in range(cursor, len(lines)) if last and last in keyed[i]), len(lines))
            n += 1
            name = save(im, f'{slug}-{n}')
            inserts.append((pos, n, f'![{title} – εικόνα {n}](/uploads/pdf-images/{name})'))
            added.append(name)
            cursor = pos
        # advance cursor past this page's last line
        if tl:
            last = norm(tl[-1][1])[:25]
            cursor = next((i + 1 for i in range(cursor, len(lines)) if last and last in keyed[i]), cursor)
    for pos, _, md in sorted(inserts, reverse=True):  # same spot: keep PDF order
        lines[pos:pos] = ['', md, '']
    body = re.sub(r'\n{3,}', '\n\n', '\n'.join(lines))
    md_path.write_text(head + '\n---\n' + body, encoding='utf-8')
    return added


if __name__ == '__main__':
    total = 0
    for md in sorted((ROOT / 'content').rglob('*.md')):
        added = process(md)
        if added:
            total += len(added)
            print(f'{len(added):2} {md.relative_to(ROOT / "content")}')
    print(f'{total} images added')
