import json, re, sys
from docx import Document
from docx.shared import Pt, Inches, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import c1, c2, c3

S = json.load(open('/home/claude/crossledger/results/summary.json'))
REFS = {r['n']: r for r in json.load(open('/home/claude/refs_full.json'))}
FIG = '/home/claude/crossledger/figures/'
doc_items = c1.build(S, None) + c2.build(S, None) + c3.build(S, None)

# ---------- citation numbering by first appearance
order = []
def scan(txt):
    for m in re.finditer(r'\[@([\d,\s]+)\]', txt):
        for n in [int(x) for x in m.group(1).split(',')]:
            if n not in order: order.append(n)
def walk(it):
    k = it[0]
    if k in ('p', 'eq', 'abstract'): scan(it[1])
    elif k == 'bul':
        for x in it[1]: scan(x)
    elif k == 'table':
        for row in it[3]:
            for c in row: scan(c)
for it in doc_items: walk(it)
num = {n: i + 1 for i, n in enumerate(order)}
unused = [n for n in REFS if n not in num]
assert not unused, f'uncited references: {unused}'
missing = [n for n in order if n not in REFS]
assert not missing, f'cited but not in list: {missing}'

def fmt_cites(m):
    ns = sorted(num[int(x)] for x in m.group(1).split(','))
    out, i = [], 0
    while i < len(ns):
        j = i
        while j + 1 < len(ns) and ns[j + 1] == ns[j] + 1: j += 1
        out.append(f'[{ns[i]}]' if j == i else (f'[{ns[i]}], [{ns[j]}]' if j == i + 1 else f'[{ns[i]}]–[{ns[j]}]'))
        i = j + 1
    return ', '.join(out)
def cite(t): return re.sub(r'\[@([\d,\s]+)\]', fmt_cites, t)

# ---------- docx helpers
doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
for a in ('left_margin', 'right_margin', 'top_margin', 'bottom_margin'): setattr(sec, a, Cm(2.54))
st = doc.styles['Normal']; st.font.name = 'Times New Roman'; st.font.size = Pt(11)
st.element.rPr.rFonts.set(qn('w:eastAsia'), 'Times New Roman')
st.paragraph_format.space_after = Pt(6); st.paragraph_format.line_spacing = 1.15
for nm, sz in (('Heading 1', 14), ('Heading 2', 12)):
    h = doc.styles[nm]; h.font.name = 'Times New Roman'; h.font.size = Pt(sz); h.font.bold = True
    h.font.color.rgb = RGBColor(0, 0, 0); rf = h.element.rPr.rFonts
    for a in ('w:asciiTheme','w:hAnsiTheme','w:eastAsiaTheme','w:cstheme'):
        if rf.get(qn(a)) is not None: del rf.attrib[qn(a)]
    for a in ('w:ascii','w:hAnsi','w:eastAsia','w:cs'): rf.set(qn(a), 'Times New Roman')
    h.paragraph_format.space_before = Pt(12 if nm == 'Heading 1' else 8); h.paragraph_format.space_after = Pt(4)
    h.paragraph_format.keep_with_next = True

def runs(par, text, size=None, base_bold=False):
    text = cite(text)
    for tok in re.split(r'(<b>.*?</b>|<i>.*?</i>)', text):
        if not tok: continue
        b, i = base_bold, False
        if tok.startswith('<b>'): tok, b = tok[3:-4], True
        elif tok.startswith('<i>'): tok, i = tok[3:-4], True
        r = par.add_run(tok); r.bold = b; r.italic = i
        if size: r.font.size = Pt(size)

def para(text, align=WD_ALIGN_PARAGRAPH.JUSTIFY, size=None, bold=False, after=None, indent=None):
    p = doc.add_paragraph(); p.alignment = align
    runs(p, text, size, bold)
    if after is not None: p.paragraph_format.space_after = Pt(after)
    if indent: p.paragraph_format.left_indent = Cm(indent)
    return p

def shade(cell, color):
    tcPr = cell._tc.get_or_add_tcPr(); sh = OxmlElement('w:shd')
    sh.set(qn('w:val'), 'clear'); sh.set(qn('w:color'), 'auto'); sh.set(qn('w:fill'), color); tcPr.append(sh)

def add_table(caption, header, rows, widths):
    p = para(caption, align=WD_ALIGN_PARAGRAPH.LEFT, size=9.5, bold=True, after=3); p.paragraph_format.keep_with_next = True
    t = doc.add_table(rows=1, cols=len(header)); t.style = 'Table Grid'; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    tot = sum(widths); scale = 16.0 / tot if tot > 6.5 else 16.0 / 6.5 * (tot / tot)
    scale = min(16.0 / tot, 2.54)  # cm per unit
    def setrow(cells, vals, bold=False, fill=None):
        for c, v, w in zip(cells, vals, widths):
            c.width = Cm(w * scale); c.text = ''
            pp = c.paragraphs[0]; pp.paragraph_format.space_after = Pt(1); pp.paragraph_format.line_spacing = 1.0
            runs(pp, str(v), 8.5, bold)
            if fill: shade(c, fill)
    setrow(t.rows[0].cells, header, True, 'D9E2F3')
    tr = t.rows[0]._tr.get_or_add_trPr(); h = OxmlElement('w:tblHeader'); h.set(qn('w:val'), 'true'); tr.append(h)
    for r in rows: setrow(t.add_row().cells, r)
    for i, w in enumerate(widths):
        t.columns[i].width = Cm(w * scale)
    tblPr = t._tbl.tblPr; tw = OxmlElement('w:tblW'); tw.set(qn('w:w'), str(int(sum(widths) * scale / 2.54 * 1440))); tw.set(qn('w:type'), 'dxa')
    for e in tblPr.findall(qn('w:tblW')): tblPr.remove(e)
    tblPr.append(tw)
    lay = OxmlElement('w:tblLayout'); lay.set(qn('w:type'), 'fixed'); tblPr.append(lay)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)

def add_fig(fn, cap, width_in):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(FIG + fn, width=Inches(width_in))
    para(cap, align=WD_ALIGN_PARAGRAPH.CENTER, size=9.5, after=8)

def footer_pagenum():
    p = sec.footer.paragraphs[0]; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run()
    for t, txt in (('begin', None), (None, 'PAGE'), ('end', None)):
        if t:
            e = OxmlElement('w:fldChar'); e.set(qn('w:fldCharType'), t)
        else:
            e = OxmlElement('w:instrText'); e.set(qn('xml:space'), 'preserve'); e.text = txt
        r._r.append(e)
footer_pagenum()

# ---------- title block
TITLE = 'CrossLedger: Cross-Source Rényi Privacy Budget Tracking with Adaptive Allocation, Decay and Graceful Degradation for On-Device Telemetry, Keyboard and Health Data'
para(TITLE, WD_ALIGN_PARAGRAPH.CENTER, 17, True, after=8)
para('Kalpesh Popat and Divyakant Meva', WD_ALIGN_PARAGRAPH.CENTER, 12, True, after=0)
para('Faculty of Computer Applications, Marwadi University, Rajkot, Gujarat, India', WD_ALIGN_PARAGRAPH.CENTER, 10.5, after=0)
para('Corresponding author: kapopat@gmail.com', WD_ALIGN_PARAGRAPH.CENTER, 10.5, after=10)

for it in doc_items:
    k = it[0]
    if k == 'abstract':
        para('<b>Abstract.</b> ' + it[1])
    elif k == 'keywords':
        para('<b>Keywords:</b> ' + it[1], after=8)
    elif k == 'h1': doc.add_heading(it[1], 1)
    elif k == 'h2': doc.add_heading(it[1], 2)
    elif k == 'p': para(it[1])
    elif k == 'eq': para(it[1], WD_ALIGN_PARAGRAPH.CENTER)
    elif k == 'bul':
        for x in it[1]:
            p = doc.add_paragraph(style='List Bullet'); p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY; runs(p, x)
    elif k == 'code':
        for line in it[1].split('\n'):
            p = doc.add_paragraph(); p.paragraph_format.space_after = Pt(0); p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.left_indent = Cm(0.5)
            r = p.add_run(line); r.font.name = 'Courier New'; r.font.size = Pt(8.5)
            r._r.rPr.rFonts.set(qn('w:eastAsia'), 'Courier New')
        doc.add_paragraph().paragraph_format.space_after = Pt(2)
    elif k == 'table': add_table(it[1], it[2], it[3], it[4])
    elif k == 'fig': add_fig(it[1], it[2], it[3])

# ---------- references
doc.add_heading('References', 1)
def initials(name):
    if name == 'Luis Del Vasto-Terrientes': return 'L. Del Vasto-Terrientes'
    parts = name.replace('-', ' -').split()
    fam = parts[-1]; giv = parts[:-1]
    ini = ' '.join((g[0] + '.') if not g.startswith('-') else ('-' + g[1] + '.') for g in giv if g)
    return f'{ini} {fam}'.strip().replace('. -', '.-')
def auth_str(a):
    names = [initials(x) for x in a]
    if len(names) > 6: return names[0] + ' et al.'
    if len(names) <= 2: return ' and '.join(names)
    return ', '.join(names[:-1]) + ', and ' + names[-1]
def ref_line(r):
    s = f"{auth_str(r['authors'])}, “{r['title']},” <i>{r['venue']}</i>"
    if r.get('volume'): s += f", vol. {r['volume']}"
    if r.get('issue'): s += f", no. {r['issue']}"
    if r.get('pages'): s += f", {'art. no.' if '-' not in str(r['pages']) else 'pp.'} {r['pages']}"
    s += f", {r['year']}, doi: {r['doi']}."
    return s
for n in order:
    p = doc.add_paragraph(); p.paragraph_format.left_indent = Cm(1.0); p.paragraph_format.first_line_indent = Cm(-1.0)
    p.paragraph_format.space_after = Pt(3); p.paragraph_format.line_spacing = 1.0
    runs(p, f'[{num[n]}]\t' + ref_line(REFS[n]), 9.5)
para('The references are 2020–2026 publications plus fourteen earlier foundational works; all were verified for DOI and open-access status in OpenAlex; each venue was found in the Scimago listing of Scopus-covered sources (venue-level check); metadata were cross-checked against Crossref or publisher pages.', size=9, after=0)

out = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/paper/CrossLedger_manuscript.docx'
doc.save(out)
json.dump({str(n): num[n] for n in order}, open('/home/claude/paper/citation_map.json', 'w'))
print('saved', out, len(order), 'refs')
