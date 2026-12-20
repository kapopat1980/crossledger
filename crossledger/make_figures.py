import json, os
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

ROOT = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(ROOT, 'results')
FIG = os.path.join(ROOT, 'figures')
os.makedirs(FIG, exist_ok=True)
S = json.load(open(os.path.join(RES, 'summary.json')))
TR = json.load(open(os.path.join(RES, 'trajectories.json')))

INK, SUB, GRID = '#191919', '#666666', '#e6e6e6'
SLOT = ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17', '#6a4ce2']
ORDER = ['crossledger', 'naive', 'equal_split', 'advanced', 'rdp_static', 'shuffle', 'rappor']
COL = dict(zip(ORDER, SLOT))
LAB = {'naive': 'Naive sequential', 'equal_split': 'Equal per-source split', 'advanced': 'Advanced composition',
       'rdp_static': 'RDP static', 'shuffle': 'Shuffle (trusted shuffler)', 'rappor': 'RAPPOR-style',
       'crossledger': 'CrossLedger (proposed)'}
plt.rcParams.update({'font.size': 9, 'axes.edgecolor': SUB, 'axes.labelcolor': INK, 'xtick.color': SUB, 'ytick.color': SUB,
                     'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True, 'grid.color': GRID,
                     'grid.linewidth': 0.6, 'axes.axisbelow': True, 'font.family': 'DejaVu Sans', 'figure.dpi': 120})


def save(fig, name):
    fig.savefig(os.path.join(FIG, name), dpi=200, bbox_inches='tight', facecolor='white')
    plt.close(fig)


def box(ax, x, y, w, h, text, fc='#f4f7fb', ec='#257de0', fs=8, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.02,rounding_size=0.08', fc=fc, ec=ec, lw=1.0))
    ax.text(x + w / 2, y + h / 2, text, ha='center', va='center', fontsize=fs, color=INK, weight='bold' if bold else 'normal', wrap=True)


def arrow(ax, p, q, **kw):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle='-|>', mutation_scale=9, lw=1.0, color=SUB, **kw))


# ------------------------------------------------ Fig 1 architecture
fig, ax = plt.subplots(figsize=(7.2, 3.9)); ax.axis('off'); ax.set_xlim(0, 12); ax.set_ylim(0, 6.5); ax.grid(False)
srcs = [('Background\ntelemetry', 4.9), ('Keyboard\ntext events', 3.4), ('Health sensors\n(HR, steps, sleep)', 1.9)]
for t, y in srcs:
    box(ax, 0.1, y, 2.0, 1.1, t, fc='#fff4ec', ec='#f47230')
    arrow(ax, (2.15, y + 0.55), (3.05, 3.55))
box(ax, 3.1, 1.6, 2.5, 4.3, '', fc='#f4f7fb', ec='#257de0')
ax.text(4.35, 5.6, 'CrossLedger (on device)', ha='center', fontsize=8.5, weight='bold', color=INK)
box(ax, 3.25, 4.4, 2.2, 0.8, 'Budget planner\npacing + reserve', fs=7.5)
box(ax, 3.25, 3.4, 2.2, 0.8, 'Allocator\nper-channel share', fs=7.5)
box(ax, 3.25, 2.4, 2.2, 0.8, 'Unified RDP ledger\n(all sources)', fs=7.5, bold=True)
box(ax, 3.25, 1.7, 2.2, 0.55, 'Degradation ladder', fs=7.5)
box(ax, 6.4, 3.9, 2.2, 1.1, 'Local randomiser\nGaussian / k-RR', fc='#eefaf5', ec='#00b894')
box(ax, 6.4, 2.2, 2.2, 1.1, 'Suppress or\ncoarsen when\nbudget is low', fc='#eefaf5', ec='#00b894')
arrow(ax, (5.65, 3.4), (6.35, 4.3)); arrow(ax, (5.65, 2.8), (6.35, 2.7))
box(ax, 9.6, 3.0, 2.2, 1.6, 'Untrusted\naggregator\n(debiased\nestimates)', fc='#f3f0fc', ec='#6a4ce2')
arrow(ax, (8.65, 4.4), (9.55, 3.9)); arrow(ax, (8.65, 2.8), (9.55, 3.5))
ax.text(6, 0.7, 'Only noisy reports leave the device. Ledger state: S channels x A Renyi orders.', ha='center', fontsize=8, color=SUB)
save(fig, 'fig1_architecture.png')

# ------------------------------------------------ Fig 2 algorithm flow
fig, ax = plt.subplots(figsize=(7.2, 4.4)); ax.axis('off'); ax.set_xlim(0, 12); ax.set_ylim(0, 7.4); ax.grid(False)
steps = [('Window t starts: release requests\n(regular + ad hoc)', 6.5),
         ('Read ledger: remaining budget rho_rem\n(largest rho with eps(ledger + alpha*rho) <= E)', 5.4),
         ('Pace: rho_win = (1-r_t) rho_rem * w_t / sum w\n(reserve r_t decays to 0)', 4.3),
         ('Allocate rho_c per channel\n(saturating relative-error water-filling)', 3.2),
         ('Calibrate mechanism to rho_c; charge exact\nRenyi curve to ledger; release', 2.1)]
for t, y in steps:
    box(ax, 0.3, y, 5.4, 0.85, t, fs=7.5)
for i in range(len(steps) - 1):
    arrow(ax, (3.0, steps[i][1]), (3.0, steps[i + 1][1] + 0.85))
box(ax, 6.8, 5.0, 4.8, 0.9, 'Ad hoc request?\nallowed = rho_rem - planned future spend', fc='#fff4ec', ec='#f47230', fs=7.5)
box(ax, 6.8, 3.6, 4.8, 0.9, 'Try levels 1.0, 0.5, 0.25 (coarser report);\nserve the first level that fits', fc='#eefaf5', ec='#00b894', fs=7.5)
box(ax, 6.8, 2.2, 4.8, 0.9, 'None fits: suppress\n(nothing leaves the device)', fc='#fdeeee', ec='#ec4647', fs=7.5)
arrow(ax, (5.75, 2.55), (6.8, 5.3), connectionstyle='arc3,rad=-0.25')
arrow(ax, (9.2, 5.0), (9.2, 4.5)); arrow(ax, (9.2, 3.6), (9.2, 3.1))
box(ax, 0.3, 0.5, 11.3, 1.0, 'Invariant: converted eps(ledger) <= E after every release;\nparameters depend only on public state, never on private values', fc='#f3f0fc', ec='#6a4ce2', fs=7.5)
save(fig, 'fig2_algorithm_flow.png')

# ------------------------------------------------ Fig 3 cumulative eps trajectories (setting A)
fig, ax = plt.subplots(figsize=(6.4, 3.6))
for m in ORDER:
    tr = np.array([r['traj'] for r in TR if r['setting'] == 'A' and r['method'] == m])
    mu = tr.mean(0); x = np.arange(1, tr.shape[1] + 1)
    ax.plot(x, mu, color=COL[m], lw=2.0 if m == 'crossledger' else 1.4, marker='o', ms=3.5 if m == 'crossledger' else 2.5, label=LAB[m])
ax.axhline(8, color=INK, lw=0.8, ls=(0, (4, 3))); ax.text(6.6, 8.25, 'budget E = 8 (delta = 1e-6)', fontsize=7.5, color=INK)
ax.text(0.55, 5.9, 'Naive sequential is drawn under the equal-split curve\n(identical linear trajectory); advanced composition\nis drawn under the shuffle curve (same trajectory).', fontsize=7, color=SUB)
ax.set_xlabel('Window index'); ax.set_ylabel('Cumulative epsilon (mean over seeds)'); ax.set_ylim(0, 9.2)
ax.legend(fontsize=7, frameon=False, loc='upper center', bbox_to_anchor=(0.5, -0.17), ncol=3)
save(fig, 'fig3_cumulative_epsilon.png')

# ------------------------------------------------ Fig 4 composite error vs E
fig, ax = plt.subplots(figsize=(6.4, 3.8))
Es = [1.0, 2.0, 4.0, 8.0, 16.0]
for m in ORDER:
    mu = np.array([S['sweeps']['E'][m][str(e)][0] for e in Es]); sd = np.array([S['sweeps']['E'][m][str(e)][1] for e in Es])
    ax.errorbar(Es, mu, yerr=sd, color=COL[m], lw=2.0 if m == 'crossledger' else 1.3, marker='o', ms=4, capsize=2, label=LAB[m])
ax.set_xscale('log', base=2); ax.set_yscale('log'); ax.set_xticks(Es); ax.set_xticklabels([str(int(e)) for e in Es])
ax.set_xlabel('Total budget E (epsilon, delta = 1e-6)'); ax.set_ylabel('Composite normalised error (lower is better)')
ax.legend(fontsize=7, frameon=False, ncol=3, loc='upper center', bbox_to_anchor=(0.5,-0.2))
save(fig, 'fig4_error_vs_budget.png')

# ------------------------------------------------ Fig 5 per-channel heatmaps
fig, axes = plt.subplots(1, 2, figsize=(10.2, 3.6))
for ax, st, ttl in zip(axes, ('A', 'B'), ('Setting A (synthetic)', 'Setting B (MotionSense-resampled)')):
    chn = [k[4:] for k in S['main'][st]['naive'] if k.startswith('err_')]
    M = np.array([[S['main'][st][m]['err_' + c][0] for c in chn] for m in ORDER])
    im = ax.imshow(np.log10(M), cmap='Blues', aspect='auto', vmin=-2.6, vmax=0.5)
    ax.set_xticks(range(len(chn))); ax.set_xticklabels([c.replace('_', '\n') for c in chn], fontsize=7)
    ax.set_yticks(range(len(ORDER))); ax.set_yticklabels([LAB[m] for m in ORDER] if ax is axes[0] else [], fontsize=7.5); ax.grid(False)
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            v = M[i, j]; ax.text(j, i, f'{v:.3f}', ha='center', va='center', fontsize=7, color='white' if np.log10(v) > -0.9 else INK)
    ax.set_title(ttl, fontsize=9)
fig.suptitle('Per-channel normalised error at E = 8 (mean of 10 seeds; darker = worse)', fontsize=9, y=1.02)
save(fig, 'fig5_per_channel_error.png')

# ------------------------------------------------ Fig 6 ad hoc requests vs shock probability
fig, axes = plt.subplots(1, 2, figsize=(8.0, 3.3))
ps = [0.1, 0.25, 0.5]
for m, c in (('rdp_static', COL['rdp_static']), ('crossledger', COL['crossledger'])):
    sup = [S['sweeps']['shock'][m][str(p)]['sup_extra'] for p in ps]
    deg = [S['sweeps']['shock'][m][str(p)]['deg_extra'] for p in ps]
    cmp_ = [S['sweeps']['shock'][m][str(p)]['composite'] for p in [0.0] + ps]
    axes[0].errorbar(ps, [s[0] for s in sup], yerr=[[min(a,b) for a,b in zip([s[0] for s in sup],[s[1] for s in sup])],[s[1] for s in sup]], color=c, marker='o', capsize=2, lw=1.6, label=LAB[m] + ': suppressed')
    if m == 'crossledger':
        axes[0].errorbar(ps, [d[0] for d in deg], yerr=[[min(a,b) for a,b in zip([d[0] for d in deg],[d[1] for d in deg])],[d[1] for d in deg]], color=c, marker='s', ls='--', capsize=2, lw=1.2, label=LAB[m] + ': served degraded')
    axes[1].errorbar([0.0] + ps, [s[0] for s in cmp_], yerr=[s[1] for s in cmp_], color=c, marker='o', capsize=2, lw=1.6, label=LAB[m])
axes[0].set_xlabel('Probability of an ad hoc request per window'); axes[0].set_ylabel('Fraction of ad hoc requests'); axes[0].set_ylim(-0.03, 1.08)
axes[0].legend(fontsize=6.8, frameon=False, loc='upper center', bbox_to_anchor=(0.5,-0.22), ncol=1)
axes[1].set_xlabel('Probability of an ad hoc request per window'); axes[1].set_ylabel('Composite error (regular releases)')
axes[1].legend(fontsize=7, frameon=False)
fig.tight_layout(); save(fig, 'fig6_adhoc_requests.png')

# ------------------------------------------------ Fig 7 ablation
fig, axes = plt.subplots(1, 2, figsize=(8.6, 3.3), sharey=True)
labs = list(S['ablation'].keys())
y = np.arange(len(labs))[::-1]
for ax, key, xl in ((axes[0], 'composite', 'Composite error'), (axes[1], 'sup_extra', 'Ad hoc requests suppressed')):
    mu = [S['ablation'][l][key][0] for l in labs]; sd = [S['ablation'][l][key][1] for l in labs]
    ax.barh(y, mu, xerr=[[min(a,b) for a,b in zip(mu,sd)],list(sd)], color=[COL['crossledger'] if i == 0 else '#9fc3ef' for i in range(len(labs))], height=0.6, error_kw=dict(lw=0.8, capsize=2, ecolor=INK))
    ax.set_xlabel(xl)
axes[0].set_yticks(y); axes[0].set_yticklabels(labs, fontsize=7.5)
fig.tight_layout(); save(fig, 'fig7_ablation.png')

# ------------------------------------------------ Fig 8 sensitivity (population, reserve)
fig, axes = plt.subplots(1, 2, figsize=(8.2, 3.3))
Ns = [25000, 100000, 250000]
for m in ('advanced', 'rdp_static', 'shuffle', 'crossledger'):
    mu = [S['sweeps']['N'][m][str(n)][0] for n in Ns]; sd = [S['sweeps']['N'][m][str(n)][1] for n in Ns]
    axes[0].errorbar(Ns, mu, yerr=sd, color=COL[m], marker='o', capsize=2, lw=1.6, label=LAB[m])
axes[0].set_xscale('log'); axes[0].set_yscale('log'); axes[0].set_xticks(Ns); axes[0].set_xticklabels([f'{int(n/1000)}k' for n in Ns]); axes[0].minorticks_off(); axes[0].set_xlabel('Population size N'); axes[0].set_ylabel('Composite error'); axes[0].legend(fontsize=7, frameon=False)
rs = [0.0, 0.05, 0.15, 0.30]
mu = [S['sweeps']['reserve'][str(r)]['composite'][0] for r in rs]; sup = [S['sweeps']['reserve'][str(r)]['sup_extra'][0] for r in rs]
a2 = axes[1]; a2.plot(rs, sup, color=COL['crossledger'], marker='o', lw=1.6)
a2.set_xlabel('Reserve fraction r'); a2.set_ylabel('Ad hoc requests suppressed', color=INK); a2.set_ylim(0, 1)
a2.text(0.01, 0.9, 'Composite error: ' + ', '.join(f'{m:.3f}' for m in mu), fontsize=7, color=SUB)
fig.tight_layout(); save(fig, 'fig8_sensitivity.png')

# ------------------------------------------------ Fig 9 accounting tightness
fig, ax = plt.subplots(figsize=(5.6, 3.2))
w = 0.25; x = np.arange(2)
for i, (k, lab, c) in enumerate((('basic', 'Basic composition', '#f47230'), ('advanced', 'Advanced composition', '#f2a600'), ('ledger', 'RDP ledger (CrossLedger)', COL['crossledger']))):
    mu = [S['accounting'][st][k][0] for st in 'AB']; sd = [S['accounting'][st][k][1] for st in 'AB']
    ax.bar(x + (i - 1) * w, mu, w, yerr=sd, color=c, label=lab, error_kw=dict(lw=0.8, capsize=2))
    for xi, m_ in zip(x + (i - 1) * w, mu):
        ax.text(xi, m_ + 1, f'{m_:.1f}', ha='center', fontsize=7.5, color=INK)
ax.set_xticks(x); ax.set_xticklabels(['Setting A', 'Setting B']); ax.set_ylabel('Epsilon charged for the same releases')
ax.legend(fontsize=7.5, frameon=False, loc='upper center', bbox_to_anchor=(0.5,-0.1), ncol=3)
save(fig, 'fig9_accounting_tightness.png')

# ------------------------------------------------ Fig 10 overhead
ov = S['overhead']
names = ['naive', 'equal_split', 'advanced', 'rdp_static', 'shuffle', 'crossledger']
fig, axes = plt.subplots(1, 2, figsize=(8.2, 3.1))
mu = [ov[m]['us_per_window'][0] for m in names]; sd = [ov[m]['us_per_window'][1] for m in names]
axes[0].barh(range(len(names))[::-1], mu, xerr=sd, color=[COL[m] for m in names], height=0.6, error_kw=dict(lw=0.8, capsize=2))
axes[0].set_xscale('log'); axes[0].set_yticks(range(len(names))[::-1]); axes[0].set_yticklabels([LAB[m] for m in names], fontsize=7.5)
axes[0].set_xlabel('Planning time per window (microseconds, log)')
axes[1].barh(range(len(names))[::-1], [ov[m]['state_bytes'] for m in names], color=[COL[m] for m in names], height=0.6)
axes[1].set_xscale('log'); axes[1].minorticks_off(); axes[0].minorticks_off(); axes[1].set_yticks([]); axes[1].set_xlabel('Per-device accounting state (bytes, log)')
fig.tight_layout(); save(fig, 'fig10_overhead.png')
print('figures ok')
