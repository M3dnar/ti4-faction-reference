"""Build the TI4 Faction Reference PDF from public/faction-data.json.

Layout follows the original reference PDF: cover, linked table of contents, then four pages
per faction (faction sheets, lore and setup, technologies and units, leaders).

Run:                 python3 tools/make_pdf.py
Needs once:          python3 -m pip install reportlab pillow
Writes:              public/ti4-faction-reference.pdf (served at /pdf)
Optional arguments:  python3 tools/make_pdf.py <public folder> <output.pdf>

Faction sheet images are optional. Put them in tools/sheets/ named <faction id>_front.<ext>
and <faction id>_back.<ext> (jpg, png or webp). A faction without them gets a placeholder.
"""
import sys, json, os, io, glob
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Table, TableStyle,
                                PageBreak, Image, KeepTogether, NextPageTemplate, Flowable, CondPageBreak)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from PIL import Image as PILImage
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
PUB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'public')
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(PUB, 'ti4-faction-reference.pdf')
SHEETS = os.path.join(HERE, 'sheets')
# JPEG quality for embedded images; 72 keeps the PDF under Cloudflare Pages' 25 MiB file limit
JPEG_Q = int(os.environ.get('PDF_JPEG_QUALITY', '58'))
DATA = json.load(open(os.path.join(PUB, 'faction-data.json'), encoding='utf-8'))
ART = os.path.join(PUB, 'art')
pdfmetrics.registerFont(TTFont('DV', os.path.join(HERE, 'fonts', 'DejaVuSans.ttf')))
pdfmetrics.registerFont(TTFont('DVB', os.path.join(HERE, 'fonts', 'DejaVuSans-Bold.ttf')))
registerFontFamily('DV', normal='DV', bold='DVB', italic='DV', boldItalic='DVB')

BG = colors.HexColor('#1E1E24'); ROW1 = colors.HexColor('#262630'); ROW2 = colors.HexColor('#1F1F27')
HEAD = colors.HexColor('#2C2F48'); GOLD = colors.HexColor('#C9A845'); WHITE = colors.HexColor('#EFEFEF')
MUTED = colors.HexColor('#AAAABC'); DIM = colors.HexColor('#888899'); BORDER = colors.HexColor('#3C3C50')

def ss(name, **kw):
    base = dict(fontName='DV', textColor=WHITE, fontSize=9, leading=12); base.update(kw)
    return ParagraphStyle(name, **base)

S = {
    'exp': ss('exp', fontName='DVB', fontSize=17, leading=21, textColor=GOLD),
    'fname': ss('fname', fontName='DVB', fontSize=14, leading=18, textColor=GOLD),
    'h2': ss('h2', fontName='DVB', fontSize=12, leading=15, textColor=GOLD, spaceBefore=8, spaceAfter=4),
    'body': ss('body'), 'muted': ss('muted', textColor=MUTED),
    'lore': ss('lore', spaceAfter=5, leading=12.5),
    'bold': ss('bold', fontName='DVB'),
    'th': ss('th', fontName='DVB', fontSize=8.5, leading=10.5, textColor=GOLD),
    'td': ss('td', fontSize=8.5, leading=10.8), 'tdb': ss('tdb', fontName='DVB', fontSize=8.5, leading=10.8),
    'toch': ss('toch', fontName='DVB', fontSize=11.5, leading=15, textColor=GOLD, spaceBefore=7),
    'toc': ss('toc', fontSize=9, leading=12.5),
    'link': ss('link', textColor=GOLD, fontSize=9, spaceBefore=10),
    'note': ss('note', textColor=DIM, fontSize=8, leading=10.5),
}

def P(text, st='body'):
    return Paragraph(escape(str(text if text is not None else '')).replace('\n', '<br/>'), S[st])

def PM(markup, st='body'):
    return Paragraph(markup, S[st])

def as_list(x):
    return [] if x is None else (x if isinstance(x, list) else [x])

def pil_image(path, max_w, max_h):
    im = PILImage.open(path)
    if im.mode in ('RGBA', 'P', 'LA'):
        im = im.convert('RGBA'); bg = PILImage.new('RGBA', im.size, (30, 30, 36, 255)); bg.alpha_composite(im); im = bg.convert('RGB')
    elif im.mode != 'RGB':
        im = im.convert('RGB')
    iw, ih = im.size
    scale = min(max_w / iw, max_h / ih)
    px = int(iw * scale * 165 / 72)          # about 165 dpi at the printed size
    if px < iw:
        im = im.resize((px, int(ih * px / iw)), PILImage.LANCZOS)
    buf = io.BytesIO(); im.save(buf, 'JPEG', quality=JPEG_Q, optimize=True, progressive=True); buf.seek(0)
    return Image(buf, width=iw * scale, height=ih * scale)

def find_sheet(fid, side):
    for ext in ('jpg', 'jpeg', 'png', 'webp'):
        p = os.path.join(SHEETS, f'{fid}_{side}.{ext}')
        if os.path.exists(p): return p
    return None

class Anchor(Flowable):
    """Zero-size flowable that sets a link target and an outline entry."""
    def __init__(self, key, title=None, level=0):
        super().__init__(); self.key, self.title, self.level = key, title, level
    def wrap(self, *a): return (0, 0)
    def draw(self):
        self.canv.bookmarkPage(self.key)
        if self.title: self.canv.addOutlineEntry(self.title, self.key, level=self.level, closed=True)

W, H = letter
M = 0.75 * inch
TOTAL = {'n': 0}

def header_footer(c, doc):
    c.saveState(); c.setFillColor(BG); c.rect(0, 0, W, H, stroke=0, fill=1)
    c.setFont('DV', 8); c.setFillColor(DIM)
    c.drawString(M, H - 0.55 * inch, 'Twilight Imperium 4th Edition — Faction Reference')
    c.setStrokeColor(DIM); c.setLineWidth(0.5); c.line(M, H - 0.6 * inch, W - M, H - 0.6 * inch)
    c.drawRightString(W - M, 0.45 * inch, f'Page {doc.page}' + (f' of {TOTAL["n"]}' if TOTAL['n'] else ''))
    c.restoreState()

def cover(c, doc):
    c.saveState(); c.setFillColor(BG); c.rect(0, 0, W, H, stroke=0, fill=1)
    p = os.path.join(ART, 'cover_page.jpg')
    if os.path.exists(p): c.drawImage(p, 0, 0, W, H)
    c.restoreState()

CW = W - 2 * M

def table(header, rows, widths, bold_first=True):
    data = [[P(h, 'th') for h in header]]
    for r in rows:
        data.append([P(v, 'tdb' if (i == 0 and bold_first) else 'td') for i, v in enumerate(r)])
    t = Table(data, colWidths=widths, repeatRows=1)
    st = [('BACKGROUND', (0, 0), (-1, 0), HEAD), ('LINEBELOW', (0, 0), (-1, 0), 0.8, GOLD),
          ('LINEBELOW', (0, -1), (-1, -1), 0.6, BORDER), ('INNERGRID', (0, 0), (-1, -1), 0.4, BORDER),
          ('BOX', (0, 0), (-1, -1), 0.4, BORDER), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
          ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
          ('LEFTPADDING', (0, 0), (-1, -1), 5), ('RIGHTPADDING', (0, 0), (-1, -1), 5)]
    for i in range(1, len(data)):
        st.append(('BACKGROUND', (0, i), (-1, i), ROW1 if i % 2 else ROW2))
    t.setStyle(TableStyle(st))
    return t

def unit_rows(units):
    rows = []
    for u in units:
        ab = u.get('ability') or ''
        kw = ', '.join(k for k in (u.get('keywords') or []) if k != 'SUSTAIN DAMAGE')
        if kw: ab = (kw + ('\n' + ab if ab else ''))
        rows.append([u['name'], str(u.get('cost', '—')).replace(' units', ''), u.get('combat', '—'), u.get('move', '—'), u.get('cap', '—'),
                     'Yes' if u.get('sustain') else 'No', ab or '—'])
    return rows

UW = [1.2 * inch, 0.5 * inch, 0.72 * inch, 0.52 * inch, 0.42 * inch, 0.66 * inch]
UW.append(CW - sum(UW))

missing_sheets = []

def faction_pages(f, first_in_exp):
    st = [Anchor('f_' + f['id'], f['name'], 1)]
    # Page A: faction sheets
    if first_in_exp:
        st += [P(f['expansion'], 'exp'), Spacer(1, 4)]
        t = Table([['']], colWidths=[CW], rowHeights=[2]); t.setStyle(TableStyle([('LINEABOVE', (0, 0), (-1, 0), 1.2, GOLD)]))
        st += [t, Spacer(1, 6)]
    st += [P(f['name'], 'fname'), P('Expansion: ' + f['expansion'], 'muted'), Spacer(1, 6)]
    front, back = find_sheet(f['id'], 'front'), find_sheet(f['id'], 'back')
    avail_h = H - 1.7 * inch - (0.9 * inch if first_in_exp else 0.5 * inch)
    imgs = [x for x in (front, back) if x]
    if imgs:
        for p in imgs:
            st.append(pil_image(p, CW, (avail_h - 6) / len(imgs)))
    else:
        missing_sheets.append(f['id'])
        sym = os.path.join(ART, f'symbol_{f["id"]}.webp')
        if os.path.exists(sym): st.append(pil_image(sym, 1.4 * inch, 1.4 * inch))
        st.append(Spacer(1, 8))
        st.append(P('Faction sheet images are not included in this copy.', 'note'))
    st.append(PageBreak())
    # Page B: lore and setup
    if f.get('lore'):
        st.append(P('Lore', 'h2'))
        st += [P(lp, 'lore') for lp in f['lore']]
    st.append(P('Home System', 'h2'))
    st.append(table(['Planet Name', 'Type', 'Resources', 'Influence', 'Trait'],
                    [[p['name'], p.get('type') or '', p.get('res'), p.get('inf'), p.get('trait') or '—'] for p in f.get('planets') or []],
                    [1.7 * inch, CW - 4.35 * inch, 0.85 * inch, 0.85 * inch, 0.95 * inch]))
    st += [Spacer(1, 6), PM(f'<b>Commodities:</b> {escape(str(f.get("commodities")))}')]
    st.append(P('Starting Units', 'h2'))
    st += [P('• ' + u) for u in f.get('startingUnits') or []] or [P('None')]
    if f.get('abilities'):
        st.append(P('Faction Abilities', 'h2'))
        for a in f['abilities']:
            st.append(KeepTogether([P(a['name'], 'bold'), P(a['text']), Spacer(1, 4)]))
    st.append(P('Starting Technologies', 'h2'))
    st += [P('• ' + t) for t in f.get('startingTech') or []] or [P('None')]
    st.append(PageBreak())
    # Page C: technologies, units, cards
    if f.get('factionTech'):
        st.append(P('Faction Technologies', 'h2'))
        st.append(table(['Technology', 'Color', 'Prereqs', 'Ability / Effect'],
                        [[t['name'], t.get('color') or '', t.get('prereqs') or '', t.get('ability') or ''] for t in f['factionTech']],
                        [1.35 * inch, 0.95 * inch, 0.7 * inch, CW - 3.0 * inch]))
    hdr = ['Name', 'Cost', 'Combat', 'Move', 'Cap', 'Sustain', 'Special Ability']
    if f.get('flagship'):
        st += [P('Flagship', 'h2'), table(hdr, unit_rows([f['flagship']]), UW)]
    if f.get('mech'):
        st += [P('Mech', 'h2'), table(hdr, unit_rows([f['mech']]), UW)]
    if f.get('otherUnits'):
        st += [P('Other Faction Units', 'h2'),
               table(['Name'] + hdr[1:], [[f'{u["name"]} ({u.get("type", "")})'] + r[1:] for u, r in zip(f['otherUnits'], unit_rows(f['otherUnits']))], UW)]
    for pn in [x for x in [f.get('promissory')] + (f.get('promissoryExtra') or []) if x]:
        st.append(KeepTogether([P('Promissory Note', 'h2'),
                                PM(f'<font color="#C9A845"><b>{escape(pn["name"])}:</b></font> {escape(pn["text"]).replace(chr(10), "<br/>")}')]))
    b = f.get('breakthrough')
    if b:
        blk = [P('Breakthrough (Thunder\'s Edge)', 'h2'),
               PM(f'<font color="#C9A845"><b>{escape(b["name"])}:</b></font> {escape(b["text"]).replace(chr(10), "<br/>")}')]
        if b.get('synergy'): blk.append(PM(f'<b>Tech Synergy:</b> {escape(b["synergy"])}', 'muted'))
        st.append(KeepTogether(blk))
    st.append(PageBreak())
    # Page D: leaders
    L = f.get('leaders') or {}
    st.append(P('Leaders', 'h2'))
    for key, role in (('agent', 'Agent'), ('commander', 'Commander'), ('hero', 'Hero')):
        for l in as_list(L.get(key)):
            title = f'{role} — {l["name"]}' + (f' ({l["ability"]})' if l.get('ability') else '')
            blk = [P(title, 'bold'), P(l.get('text'))]
            if l.get('unlock'): blk.append(PM(f'<b>Unlock:</b> {escape(l["unlock"])}', 'muted'))
            blk.append(Spacer(1, 7))
            st.append(KeepTogether(blk))
    st.append(PM('<a href="#toc" color="#C9A845">↑ Back to Table of Contents</a>', 'link'))
    st.append(PageBreak())
    return st

ORDER = ['Base Game (TI4)', 'Prophecy of Kings', 'Codex Volume III: Vigil', "Thunder's Edge", 'Discordant Stars (Fan Expansion)']
ORDER += sorted({f['expansion'] for f in DATA} - set(ORDER))

def build(path):
    doc = BaseDocTemplate(path, pagesize=letter, leftMargin=M, rightMargin=M, topMargin=0.85 * inch,
                          bottomMargin=0.75 * inch, title='TI4 Faction Reference', author='TI4 Faction Reference')
    frame = Frame(M, 0.75 * inch, CW, H - 1.6 * inch, id='f', leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    doc.addPageTemplates([PageTemplate('cover', frames=[frame], onPage=cover),
                          PageTemplate('page', frames=[frame], onPage=header_footer)])
    story = [NextPageTemplate('page'), PageBreak(), Anchor('toc', 'Table of Contents', 0), P('Table of Contents', 'exp'),
             P('Card text follows the current printed cards (base game, Prophecy of Kings, Codex revisions, '
               "Thunder's Edge) and the current Discordant Stars release.", 'note')]
    for e in ORDER:
        fs = [f for f in DATA if f['expansion'] == e]
        if not fs: continue
        story.append(P(e, 'toch'))
        story += [PM(f'<a href="#f_{f["id"]}" color="#EFEFEF">{escape(f["name"])}</a>', 'toc') for f in fs]
    story.append(PageBreak())
    for e in ORDER:
        fs = [f for f in DATA if f['expansion'] == e]
        if not fs: continue
        story.append(Anchor('e_' + e, e, 0))
        for i, f in enumerate(fs):
            story += faction_pages(f, i == 0)
    if isinstance(story[-1], PageBreak): story.pop()
    doc.build(story)
    return doc.page

missing_sheets.clear()
n = build(OUT)            # first pass counts pages
TOTAL['n'] = n
missing_sheets.clear()
build(OUT)                # second pass prints "Page X of N"
print(f'Wrote {OUT} ({n} pages). Factions without faction sheet images: {len(missing_sheets)}')
