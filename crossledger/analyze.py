import json, os, time
import numpy as np
from scipy.stats import wilcoxon
from core import *
import data as D
import run_experiments as R

OUT = R.OUT
rec = json.load(open(os.path.join(OUT, 'raw_records.json')))
alts = json.load(open(os.path.join(OUT, 'alt_accounting.json')))


def sel(**kw):
    return [r for r in rec if all(r[k] == v for k, v in kw.items())]


def ms(vals):
    v = np.array([x for x in vals if x is not None], float)
    return (float(v.mean()), float(v.std(ddof=1))) if v.size > 1 else (float(v.mean()) if v.size else None, 0.0)


def by_seed(rows, key):
    return {r['seed']: (r[key] if not isinstance(r[key], dict) else None) for r in rows}


out = {}
# ---------------- main table
main = {}
for st in ('A', 'B'):
    main[st] = {}
    for m in R.METHODS:
        rows = sel(exp='main', setting=st, method=m)
        d = dict(n_seeds=len(rows))
        d['composite'] = ms([r['composite'] for r in rows])
        for ch in rows[0]['errs']:
            d['err_' + ch] = ms([r['errs'][ch] for r in rows])
        for k in rows[0]['extra']:
            d[k] = ms([r['extra'][k] for r in rows])
        d['eps_final'] = ms([r['eps_final'] for r in rows])
        d['sup_all'] = ms([r['sup_all'] for r in rows])
        d['sup_extra'] = ms([r['sup_extra'] for r in rows])
        d['deg_extra'] = ms([r['deg_extra'] for r in rows])
        d['n_extra'] = ms([r['n_extra'] for r in rows])
        if m == 'rappor':
            d['eps_worst'] = ms([r['eps_worst'] for r in rows])
        main[st][m] = d
out['main'] = main

# ---------------- paired tests (composite error, CrossLedger vs each baseline)
rng = np.random.default_rng(0)
tests = {}
for st in ('A', 'B'):
    cl = by_seed(sel(exp='main', setting=st, method='crossledger'), 'composite')
    seeds = sorted(cl)
    pv, names = [], []
    rows = {}
    for m in R.METHODS[:-1]:
        b = by_seed(sel(exp='main', setting=st, method=m), 'composite')
        diff = np.array([cl[s] - b[s] for s in seeds])  # negative = CrossLedger better
        try:
            p = float(wilcoxon(diff, alternative='two-sided').pvalue)
        except ValueError:
            p = 1.0
        boots = [rng.choice(diff, diff.size).mean() for _ in range(5000)]
        dz = float(diff.mean() / diff.std(ddof=1)) if diff.std(ddof=1) > 0 else float('nan')
        rows[m] = dict(mean_diff=float(diff.mean()), ci=[float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))], p=p, dz=dz,
                       wins=int((diff < 0).sum()), n=len(seeds))
        pv.append(p); names.append(m)
    order = np.argsort(pv)
    adj = np.empty(len(pv))
    run = 0.0
    for rank, i in enumerate(order):
        run = max(run, (len(pv) - rank) * pv[i])
        adj[i] = min(1.0, run)
    for i, m in enumerate(names):
        rows[m]['p_holm'] = float(adj[i])
    tests[st] = rows
out['tests'] = tests

# ---------------- ablation
abl = {}
for lab in R.ABL:
    rows = sel(exp='ablation', label=lab)
    abl[lab] = dict(composite=ms([r['composite'] for r in rows]), sup_extra=ms([r['sup_extra'] for r in rows]),
                    deg_extra=ms([r['deg_extra'] for r in rows]), sup_all=ms([r['sup_all'] for r in rows]),
                    eps=ms([r['eps_final'] for r in rows]))
full = by_seed(sel(exp='ablation', label='Full CrossLedger'), 'composite')
for lab in R.ABL:
    if lab == 'Full CrossLedger':
        continue
    v = by_seed(sel(exp='ablation', label=lab), 'composite')
    diff = np.array([v[s] - full[s] for s in sorted(full)])
    try:
        abl[lab]['p_vs_full'] = float(wilcoxon(diff).pvalue)
    except ValueError:
        abl[lab]['p_vs_full'] = 1.0
out['ablation'] = abl

# ---------------- sweeps
sw = {}
sw['E'] = {}
for m in R.METHODS:
    sw['E'][m] = {}
    for E in (1.0, 2.0, 4.0, 8.0, 16.0):
        rows = sel(exp='sweep_E', method=m, E=E) if E != 8.0 else sel(exp='main', setting='A', method=m)
        sw['E'][m][str(E)] = ms([r['composite'] for r in rows])
sw['shock'] = {}
for m in ('rdp_static', 'crossledger'):
    sw['shock'][m] = {}
    for p in (0.0, 0.1, 0.25, 0.5):
        rows = sel(exp='sweep_shock', method=m, p=p)
        sw['shock'][m][str(p)] = dict(composite=ms([r['composite'] for r in rows]), sup_extra=ms([r['sup_extra'] for r in rows]),
                                      deg_extra=ms([r['deg_extra'] for r in rows]), sup_all=ms([r['sup_all'] for r in rows]))
sw['N'] = {}
for m in ('advanced', 'rdp_static', 'shuffle', 'crossledger'):
    sw['N'][m] = {}
    for n in (25000, 100000, 250000):
        rows = sel(exp='sweep_N', method=m, N=n) if n != 250000 else sel(exp='main', setting='A', method=m)
        sw['N'][m][str(n)] = ms([r['composite'] for r in rows])
sw['reserve'] = {}
for r_ in (0.0, 0.05, 0.15, 0.30):
    rows = sel(exp='sweep_reserve', param=str(r_)) if r_ != 0.15 else sel(exp='main', setting='A', method='crossledger')
    sw['reserve'][str(r_)] = dict(composite=ms([r['composite'] for r in rows]), sup_extra=ms([r['sup_extra'] for r in rows]),
                                  deg_extra=ms([r['deg_extra'] for r in rows]))
sw['gamma'] = {}
for g in (0.9, 0.95, 1.0):
    rows = sel(exp='sweep_gamma', param=str(g)) if g != 1.0 else sel(exp='main', setting='A', method='crossledger')
    sw['gamma'][str(g)] = ms([r['composite'] for r in rows])
out['sweeps'] = sw

# ---------------- accounting tightness
at = {}
for st in ('A', 'B'):
    rows = [a for a in alts if a['setting'] == st]
    at[st] = dict(basic=ms([a['basic'] for a in rows]), advanced=ms([a['advanced'] for a in rows]), ledger=ms([a['ledger'] for a in rows]))
out['accounting'] = at

# ---------------- overhead micro-benchmark (planning only; no data)
chs = D.channels_A()
T, E, N = 12, 8.0, 1000
ov = {}
for m in ('naive', 'equal_split', 'advanced', 'rdp_static', 'shuffle', 'crossledger'):
    times = []
    for rep in range(30):
        meth = R.build(m, chs, T, E, N, 0, 'A')
        sh = R.make_shocks(T, 5, 0.25, np.random.default_rng(rep))
        t0 = time.perf_counter()
        for t in range(T):
            meth.plan(t, int(sh[t]))
        times.append((time.perf_counter() - t0) / T * 1e6)
    state = 0
    for attr in ('R', 'b', 'share'):
        if hasattr(meth, attr):
            state += getattr(meth, attr).nbytes
    ov[m] = dict(us_per_window=ms(times), state_bytes=int(state) + 8 * 3)
meth = R.build('rappor', chs, T, E, 2000, 0, 'A')
ov['rappor'] = dict(us_per_window=None, state_bytes_per_device=int(sum(p[0].nbytes for p in meth.perm.values()) + sum(s[0].nbytes for s in meth.seen.values())))
# per-release ledger update cost
cl = R.build('crossledger', chs, T, E, N, 0, 'A')
ch = chs[1]
m_ = mech_for_rho(ch, 0.01)
t0 = time.perf_counter()
for _ in range(2000):
    c_ = mech_curve(ch, m_)
    eps_from_rdp(cl.total() + c_)
ov['ledger_check_us'] = (time.perf_counter() - t0) / 2000 * 1e6
t0 = time.perf_counter()
for _ in range(300):
    mech_for_rho(ch, 0.01)
ov['mech_calibration_us'] = (time.perf_counter() - t0) / 300 * 1e6
ov['ledger_bytes_formula'] = 'S x |A| x 8 bytes with S=5 channels, |A|=%d orders' % len(ALPHAS)
out['overhead'] = ov
out['rho_total_E8'] = max_rho(np.zeros(len(ALPHAS)), 8.0)
json.dump(out, open(os.path.join(OUT, 'summary.json'), 'w'), indent=1)
print('ok')
