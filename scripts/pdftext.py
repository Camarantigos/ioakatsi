"""Extract text from PDFs, repairing Word's broken Greek ToUnicode maps using reference fonts."""
import re
from pathlib import Path
import pypdf
from pypdf.generic import NameObject, StreamObject
from fontTools.ttLib import TTFont

FONTS = Path(__file__).parent / 'fonts'
REF = {'Calibri': 'calibri.ttf', 'Calibri,Bold': 'calibrib.ttf', 'Calibri,Italic': 'calibrii.ttf',
       'Calibri,BoldItalic': 'calibriz.ttf', 'Mistral': 'mistral.ttf'}
_cache = {}

def gid_to_unicode(name):
    if name not in _cache:
        f = TTFont(FONTS / REF[name]); m = {}
        for code, glyph in sorted(f.getBestCmap().items(), reverse=True):  # prefer lowest codepoint
            m[f.getGlyphID(glyph)] = code
        _cache[name] = m
    return _cache[name]

def cmap_stream(m):
    lines = [f'<{g:04X}> <{u:04X}>' for g, u in sorted(m.items()) if u <= 0xFFFF]
    body = ''.join(f'{len(lines[i:i+100])} beginbfchar\n' + '\n'.join(lines[i:i+100]) + '\nendbfchar\n'
                   for i in range(0, len(lines), 100))
    s = StreamObject()
    s.set_data(('/CIDInit /ProcSet findresource begin 12 dict begin begincmap '
                '/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def '
                '/CMapName /Fixed def /CMapType 2 def 1 begincodespacerange <0000> <FFFF> endcodespacerange\n'
                + body + 'endcmap CMapName currentdict /CMap defineresource pop end end').encode())
    return s

def repair(reader):
    for page in reader.pages:
        for ref in (page.get('/Resources', {}).get('/Font') or {}).values():
            font = ref.get_object()
            name = re.sub(r'^/?([A-Z]{6}\+)?', '', str(font.get('/BaseFont', '')))
            if name in REF and font.get('/Encoding') == '/Identity-H':
                desc = font['/DescendantFonts'][0].get_object()
                if desc.get('/CIDToGIDMap', '/Identity') == '/Identity':
                    font[NameObject('/ToUnicode')] = cmap_stream(gid_to_unicode(name))

def looks_broken(text):
    words = re.findall(r"[α-ωάέήίόύώϊϋΐΰς]+(?![’'])", text)  # skip elisions like σ’
    return len(words) >= 20 and sum(w.endswith('σ') for w in words) / len(words) > 0.03

def extract(path):
    """Return (text, status): status is 'ok', 'repaired', 'broken' or 'no-text'."""
    get = lambda r: '\n\n'.join((p.extract_text(extraction_mode='layout') or '').rstrip() for p in r.pages)
    text = get(pypdf.PdfReader(path))
    if len(re.findall(r'\w+', text)) < 20:
        return text, 'no-text'
    if not looks_broken(text):
        return text, 'ok'
    r = pypdf.PdfReader(path)  # fresh reader: pypdf caches font maps after the first extraction
    repair(r)
    text = get(r)
    return text, ('broken' if looks_broken(text) else 'repaired')

if __name__ == '__main__':
    import sys
    t, s = extract(sys.argv[1]); print(s); print(t[:1500])
