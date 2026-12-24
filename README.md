# ioanniskatsilabros.gr

Static SolidJS 2 site. All content is Markdown in `content/`, with no backend. Every page is prerendered to HTML at build time for SEO, then runs as a single-page app in the browser.

## Commands

```bash
npm install
npm run dev       # local dev server
npm run build     # build + prerender every page into dist/client
npm run check     # after build: verify no internal link is broken
```

## Adding or editing content

The file's location is its URL:

| File | URL |
|---|---|
| `content/index.md` | `/` |
| `content/μουσική/index.md` | `/μουσική/` |
| `content/στίχοι-τραγουδιών/αγάπη-που-γελάς.md` | `/στίχοι-τραγουδιών/αγάπη-που-γελάς/` |

Each file has a header (frontmatter) and a body:

```markdown
---
title: "Νέο τραγούδι"
date: "24/12/2026"
youtube:
  - "https://youtu.be/XXXXXXXXXXX"
pdf: "/uploads/Νέο-τραγούδι.pdf"
image: "/uploads/εικόνα.jpg"
---

Οι στίχοι εδώ.
Κάθε γραμμή μένει όπως τη γράφετε.
```

All header fields except `title` are optional:
- `youtube` shows a video player (one or more URLs).
- `pdf` shows a "Download PDF" button. Put the file in `public/uploads/`.
- `image` is used when the page is shared on social media.

Line breaks in the body are kept, which suits poems and lyrics. HTML is allowed too.

To make a new page show up in a list, add a link to it in that section's `index.md`. For example, in `content/στίχοι-τραγουδιών/index.md`:

```html
<h2 style="text-align: right;"><a href="/στίχοι-τραγουδιών/νέο-τραγούδι/">Νέο τραγούδι</a></h2>
```

The top menu is set in `src/site.ts`.

### Template for the writer

Send [templates/ΠΡΟΤΥΠΟ.md](templates/ΠΡΟΤΥΠΟ.md), which explains everything in Greek, to whoever writes the texts. When a file comes back:
1. Put the `.md` in its section folder, e.g. `content/στίχοι-τραγουδιών/`.
2. Put its images and PDF in `public/uploads/`.
3. Add a link to it in that section's `index.md`.

Lines starting with `- ` or `1. ` and indented lines show exactly as typed, so they don't turn into lists or code blocks. Images are written as `![description](/uploads/name.jpg)` on their own line.

## Deploying to Vercel

Import the repository in Vercel. `vercel.json` already sets the build command and the output folder (`dist/client`). Old links to `/wp-content/uploads/...` are redirected to `/uploads/...`.

## Migration (one-off, already done)

`scripts/migrate.py` generated `content/` and `public/uploads/` from the WordPress backup in `backup/`. Then `scripts/add_pdf_images.py` took the pictures out of the PDFs and put them in `public/uploads/pdf-images/`, placing each one in its `.md`. Neither is needed for building or deploying. See `migration-report.md`. It refuses to overwrite `content/` unless run with `--force`, which would erase manual edits.
