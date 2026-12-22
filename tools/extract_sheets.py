"""Pull faction sheet images out of the old reference PDF (whole or split into parts).

Usage: python3 tools/extract_sheets.py old-part1.pdf [old-part2.pdf ...]
Needs: python3 -m pip install pypdf pillow
Writes tools/sheets/<faction id>_front.<ext> and _back.<ext> for make_pdf.py.
"""
import sys, os, re, json, io
from pypdf import PdfReader
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'sheets')
DATA = json.load(open(os.path.join(HERE, '..', 'public', 'faction-data.json'), encoding='utf-8'))

def norm(s):
    return re.sub(r'[^a-z0-9]', '', s.lower().replace('the ', ''))

NAMES = sorted(((norm(f['name']), f['id']) for f in DATA), key=lambda x: -len(x[0]))
ALIASES = {norm('The Firmament / The Obsidian'): 'firmament'}

def faction_on_page(text):
    """The sheet page's heading lines: the page header, maybe an expansion title, then the faction name."""
    lines = [l.strip() for l in text.splitlines() if l.strip()][:6]
    for cand in lines:
        n = norm(cand)
        if n in ALIASES: return ALIASES[n]
        for nm, fid in NAMES:
            if n == nm: return fid
    return None

def main(paths):
    os.makedirs(OUT, exist_ok=True)
    found = {}
    for p in paths:
        r = PdfReader(p)
        for page in r.pages:
            if len(page.images) < 1: continue
            fid = faction_on_page(page.extract_text() or '')
            if not fid or fid in found: continue
            imgs = sorted(page.images, key=lambda im: -len(im.data))[:2]
            # keep page order (front above back): sort the two largest by their order on the page
            imgs = [im for im in page.images if im in imgs]
            for side, im in zip(('front', 'back'), imgs):
                ext = os.path.splitext(im.name)[1].lower() or '.png'
                if ext not in ('.jpg', '.jpeg', '.png', '.webp'):
                    pil = Image.open(io.BytesIO(im.data)); ext = '.png'
                    buf = io.BytesIO(); pil.save(buf, 'PNG'); data = buf.getvalue()
                else:
                    data = im.data
                with open(os.path.join(OUT, f'{fid}_{side}{ext}'), 'wb') as fh: fh.write(data)
            found[fid] = len(imgs)
    missing = [f['id'] for f in DATA if f['id'] not in found]
    print(f'Saved sheets for {len(found)} factions. Not found: {", ".join(missing) or "none"}')

if __name__ == '__main__':
    main(sys.argv[1:])
