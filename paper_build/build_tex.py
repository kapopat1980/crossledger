import json, re, os, shutil
import c1, c2, c3
S = json.load(open('/home/claude/crossledger/results/summary.json'))
REFS = {r['n']: r for r in json.load(open('/home/claude/refs_full.json'))}
items = c1.build(S, None) + c2.build(S, None) + c3.build(S, None)

order = []
def scan(t):
    for m in re.finditer(r'\[@([\d,\s]+)\]', t):
        for n in [int(x) for x in m.group(1).split(',')]:
            if n not in order: order.append(n)
for it in items:
    k = it[0]
    if k in ('p', 'eq', 'abstract'): scan(it[1])
    elif k == 'bul': [scan(x) for x in it[1]]
    elif k == 'table': [scan(c) for row in it[3] for c in row]
assert set(order) == set(REFS)

SYM = {'ε': r'\varepsilon', 'δ': r'\delta', 'α': r'\alpha', 'ρ': r'\rho', 'σ': r'\sigma', 'γ': r'\gamma', 'λ': r'\lambda', 'Δ': r'\Delta',
       'Σ': r'\sum', '∑': r'\sum', 'µ': r'\mu', 'μ': r'\mu', 'τ': r'\tau', '≤': r'\le', '≥': r'\ge', '≈': r'\approx', '×': r'\times', '∈': r'\in',
       '∞': r'\infty', '√': r'\surd', 'ℝ': r'\mathbb{R}', '−': '-', '·': r'\cdot', '≠': r'\ne', '→': r'\to', '½': r'\frac{1}{2}', '¼': r'\frac{1}{4}',
       '✓': r'\checkmark', '◐': r'\circ', '‖': r'\|', 'ℓ': r'\ell', '⁻': '^{-}', '²': '^{2}', '³': '^{3}', '₀': '_{0}', '⁶': '^{6}', '∎': r'\blacksquare', '′': "^{\\prime}", '₁': '_{1}', '₂': '_{2}', '₃': '_{3}', 'ν': r'\nu', 'θ': r'\theta', '∪': r'\cup', '∩': r'\cap', '≪': r'\ll', '⊂': r'\subset', '∀': r'\forall', '∃': r'\exists', 'Π': r'\prod', '∫': r'\int', '≡': r'\equiv', '≃': r'\simeq', 'π': r'\pi', 'β': r'\beta', 'η': r'\eta', 'κ': r'\kappa', 'φ': r'\phi', 'ω': r'\omega', 'Ω': r'\Omega', '∂': r'\partial', '∇': r'\nabla', '↦': r'\mapsto', '⇒': r'\Rightarrow', '≥': r'\ge'}
store = []
def hold(s):
    store.append(s); return f'\x00{len(store)-1}\x00'
def sym(c): return SYM[c]
def conv(t):
    store.clear()
    t = re.sub(r'\[@([\d,\s]+)\]', lambda m: hold('\\cite{' + ','.join('r' + x.strip() for x in m.group(1).split(',')) + '}'), t)
    t = re.sub(r'https?://[^\s,;)]+', lambda m: hold('\\url{' + m.group(0).rstrip('.') + '}') + ('.' if m.group(0).endswith('.') else ''), t)
    t = re.sub(r'\b[A-Za-z0-9_]+\.(?:py|json|zip)\b|results/summary\.json', lambda m: hold('\\texttt{' + m.group(0).replace('_', '\\_') + '}'), t)
    t = t.replace('<b>', hold('\\textbf{')).replace('</b>', hold('}')).replace('<i>', hold('\\textit{')).replace('</i>', hold('}'))
    # superscript/subscript unicode combos
    t = t.replace('10⁻⁶', '10^{-6}').replace('⁻⁶', '^{-6}')
    t = re.sub(r'(\w)\^\{([^}]*)\}', lambda m: m.group(1) + hold('\\ensuremath{^{' + re.sub('.', lambda c: SYM.get(c.group(0), c.group(0)) + ' ' if c.group(0) in SYM else c.group(0), m.group(2)) + '}}'), t)
    t = re.sub(r'\^([A-Za-z0-9])', lambda m: hold('\\ensuremath{^{' + m.group(1) + '}}'), t)
    t = re.sub(r'\^(ε|δ)', lambda m: hold('\\ensuremath{^{' + sym(m.group(1)) + '}}'), t)
    # subscripts
    def sub_core(m):
        base, s = m.group(1), m.group(2)
        s = re.sub('.', lambda c: sym(c.group(0)) + ' ' if c.group(0) in SYM else c.group(0), s)
        b = sym(base) if base in SYM else base
        return hold('\\ensuremath{' + b + '_{' + s.replace('_', '\\_') + '}}')
    t = re.sub(r'([A-Za-zα-ωΑ-ΩΣℝ0])_\{([^}]*)\}', sub_core, t)
    t = re.sub(r'([A-Za-zα-ωΑ-ΩΣℝ0])_([A-Za-z0-9αδεΣ]+)', sub_core, t)
    t = re.sub(r'([A-Za-zα-ωΑ-ΩΣ])₀', lambda m: hold('\\ensuremath{' + (sym(m.group(1)) if m.group(1) in SYM else m.group(1)) + '_{0}}'), t)
    for c in ('⁻', '²', '³', '⁶'):
        t = t.replace(c, hold('\\ensuremath{' + SYM[c] + '}'))
    for c in SYM:
        if c in t: t = t.replace(c, hold('\\ensuremath{' + SYM[c] + '}'))
    t = t.replace('…', hold('\\ldots{}')).replace('“', '``').replace('”', "''").replace('‘', '`').replace('’', "'").replace('—', '---').replace('–', '--')
    t = t.replace('\\', '\\textbackslash{}')
    for a, b in (('&', '\\&'), ('%', '\\%'), ('#', '\\#'), ('$', '\\$'), ('_', '\\_'), ('{', '\\{'), ('}', '\\}'), ('~', '\\textasciitilde{}'), ('^', '\\textasciicircum{}'), ('|', '\\textbar{}'), ('<', '\\textless{}'), ('>', '\\textgreater{}')):
        t = t.replace(a, b)
    for _ in range(3):
        t = re.sub(r'\x00(\d+)\x00', lambda m: store[int(m.group(1))], t)
    return t

out = []
w = out.append
w(r'''\documentclass[10pt,journal,compsoc]{IEEEtran}
\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage{amsmath,amssymb,graphicx,url,array,booktabs,cite}
\usepackage[hidelinks]{hyperref}
\renewcommand\thesection{\arabic{section}}
\renewcommand\thesubsection{\thesection.\arabic{subsection}}
\hyphenation{Cross-Ledger}
\begin{document}
\title{CrossLedger: Cross-Source R\'enyi Privacy Budget Tracking with Adaptive Allocation, Decay and Graceful Degradation for On-Device Telemetry, Keyboard and Health Data}
\author{Kalpesh~Popat and Divyakant~Meva%
\IEEEcompsocitemizethanks{\IEEEcompsocthanksitem K. Popat and D. Meva are with the Faculty of Computer Applications, Marwadi University, Rajkot, Gujarat, India.\protect\\ E-mail: kapopat@gmail.com (corresponding author)}}
\markboth{IEEE Transactions on Dependable and Secure Computing (submitted manuscript)}{Popat and Meva: CrossLedger}
\IEEEtitleabstractindextext{''')
ab = [it for it in items if it[0] == 'abstract'][0][1]; kw = [it for it in items if it[0] == 'keywords'][0][1]
w('\\begin{abstract}\n' + conv(ab) + '\n\\end{abstract}\n\\begin{IEEEkeywords}\n' + conv(kw) + '\n\\end{IEEEkeywords}}\n\\maketitle\n\\IEEEdisplaynontitleabstractindextext\n\\IEEEpeerreviewmaketitle\n')

WIDE_FIG = {'fig2_algorithm_flow.png', 'fig5_per_channel_error.png', 'fig6_adhoc_requests.png', 'fig7_ablation.png', 'fig8_sensitivity.png', 'fig10_overhead.png', 'fig1_architecture.png'}
fig_n = 0
for it in items:
    k = it[0]
    if k in ('abstract', 'keywords'): continue
    if k == 'h1':
        h = re.sub(r'^\d+\.\s*', '', it[1])
        w(('\\section*{' if h in ('Declarations',) else '\\section{') + conv(h) + '}')
    elif k == 'h2': w('\\subsection{' + conv(re.sub(r'^\d+\.\d+\s*', '', it[1])) + '}')
    elif k == 'p': w(conv(it[1]) + '\n')
    elif k == 'eq':
        w('\\begin{equation}\n\\varepsilon(R,\\delta)=\\min_{\\alpha\\in A}\\Big[R(\\alpha)+\\frac{\\ln(1/\\delta)}{\\alpha-1}\\Big]\n\\end{equation}\n')
    elif k == 'bul':
        w('\\begin{itemize}')
        for x in it[1]: w('\\item ' + conv(x))
        w('\\end{itemize}\n')
    elif k == 'code':
        w('\\begin{figure*}[!t]\n\\hrule\\vspace{2pt}\n{\\footnotesize\n\\begin{verbatim}\n' + it[1] + '\n\\end{verbatim}}\n\\vspace{-4pt}\\hrule\n\\end{figure*}\n')
    elif k == 'fig':
        fn, cap = it[1], re.sub(r'^Figure \d+\.\s*', '', it[2])
        env = 'figure*' if fn in WIDE_FIG else 'figure'
        wd = ('0.55\\textwidth' if fn.startswith('fig2') else '0.9\\textwidth') if fn in WIDE_FIG else '\\columnwidth'
        w(f'\\begin{{{env}}}[!t]\n\\centering\n\\includegraphics[width={wd}]{{figures/{fn}}}\n\\caption{{{conv(cap)}}}\n\\end{{{env}}}\n')
    elif k == 'table':
        cap = re.sub(r'^Table \d+\.\s*', '', it[1]); hdr, rows, ws = it[2], it[3], it[4]
        wide = len(hdr) >= 5
        env = 'table*' if wide else 'table'
        tot = sum(ws); width = 0.97 if wide else 0.97
        spec = ''.join('>{\\raggedright\\arraybackslash}p{%.3f\\linewidth}' % (width * x / tot - 0.012 * 1) for x in ws)
        w(f'\\begin{{{env}}}[!t]\n\\centering\\scriptsize\n\\caption{{{conv(cap)}}}\n\\begin{{tabular}}{{{spec}}}\n\\toprule')
        w(' & '.join('\\textbf{' + conv(h) + '}' for h in hdr) + ' \\\\ \\midrule')
        for r in rows: w(' & '.join(conv(str(c)) for c in r) + ' \\\\')
        w('\\bottomrule\n\\end{tabular}\n\\end{' + env + '}\n')

# references
def ini(name):
    if name == 'Luis Del Vasto-Terrientes': return 'L. Del Vasto-Terrientes'
    if name == 'Ahmed El Ouadrhiri': return 'A. El Ouadrhiri'
    parts = name.replace('-', ' -').split(); fam = parts[-1]
    s = ' '.join((g[0] + '.') if not g.startswith('-') else ('-' + g[1] + '.') for g in parts[:-1])
    return (s + ' ' + fam).replace('. -', '.-')
def au(a):
    n = [ini(x) for x in a]
    if len(n) > 6: return n[0] + ' et al.'
    return ' and '.join(n) if len(n) <= 2 else ', '.join(n[:-1]) + ', and ' + n[-1]
w('\\begin{thebibliography}{99}\n\\small')
for n in order:
    r = REFS[n]
    s = f"{conv(au(r['authors']))}, ``{conv(r['title'])},'' \\textit{{{conv(r['venue'])}}}"
    if r.get('volume'): s += f", vol. {r['volume']}"
    if r.get('issue'): s += f", no. {r['issue']}"
    if r.get('pages'):
        p = str(r['pages']); s += (', art. no. ' if '-' not in p else ', pp. ') + conv(p).replace('--', '--')
    s += f", {r['year']}, doi: \\url{{{r['doi']}}}."
    w(f'\\bibitem{{r{n}}} {s}')
w('\\end{thebibliography}\n\\end{document}')
os.makedirs('tex', exist_ok=True)
open('tex/CrossLedger_TDSC.tex', 'w').write('\n'.join(out))
if not os.path.exists('tex/figures'): shutil.copytree('/home/claude/crossledger/figures', 'tex/figures')
else:
    for f in os.listdir('/home/claude/crossledger/figures'): shutil.copy('/home/claude/crossledger/figures/' + f, 'tex/figures/' + f)
print('tex written', len(order))
