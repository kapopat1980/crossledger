import os, sys, json, time, math
import numpy as np
from core import *
import data as D

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results')
os.makedirs(OUT, exist_ok=True)
ROOT = os.path.dirname(os.path.abspath(__file__))


def project(v):
    v = np.clip(v, 0, None)
    s = v.sum()
    return v / s if s > 0 else np.ones_like(v) / v.size


def evaluate(chs, est, tr):
    """est[c] = list over windows of estimate or None. Returns per-channel normalised errors."""
    errs, extra = {}, {}
    for c, ch in enumerate(chs):
        e = est[c]
        if ch['kind'] == 'cat':
            valid = [v for v in e if v is not None]
            ep = project(np.mean(valid, axis=0)) if valid else np.ones(ch['k']) / ch['k']
            t = tr[c]['epoch']
            l1 = np.abs(ep - t).sum()
            l1u = np.abs(np.ones(ch['k']) / ch['k'] - t).sum()
            errs[ch['name']] = float(l1 / l1u)
            top = lambda v: set(np.argsort(-v)[:3])
            extra[ch['name'] + '_top3'] = len(top(ep) & top(t)) / 3.0
        else:
            tw = tr[c]['win']
            ev = np.array([ch['mu'] if v is None else v for v in e])
            errs[ch['name']] = float(np.sqrt(np.mean((ev - tw) ** 2)) / ch['sd'])
    comp = float(np.mean(list(errs.values())))
    return comp, errs, extra


def make_shocks(T, nch, p, rng):
    s = -np.ones(T, int)
    hit = rng.random(T) < p
    s[hit] = rng.integers(0, nch, hit.sum())
    return s


def run_method(m, chs, data, tr, shocks, rng, traj=False):
    T = m.T
    est = {c: [] for c in range(len(chs))}
    req = dict(reg=0, extra=0)
    sup = dict(reg=0, extra=0)
    deg = dict(extra=0)
    tr_eps = []
    for t in range(T):
        acts = m.plan(t, int(shocks[t]))
        for a in acts:
            req[a['type']] += 1
            if not a['served']:
                sup[a['type']] += 1
                if a['type'] == 'reg':
                    est[a['ch']].append(None)
                continue
            if a['type'] == 'extra' and a['level'] < 1.0:
                deg['extra'] += 1
            r = m.release(a, data[a['ch']][t], rng)
            if a['type'] == 'reg':
                est[a['ch']].append(r)
        if traj:
            tr_eps.append(m.eps_now())
    comp, errs, extra = evaluate(chs, est, tr)
    res = dict(composite=comp, errs=errs, extra=extra, eps_final=m.eps_now(),
               sup_all=(sup['reg'] + sup['extra']) / max(req['reg'] + req['extra'], 1),
               sup_extra=(sup['extra'] / req['extra']) if req['extra'] else None,
               deg_extra=(deg['extra'] / req['extra']) if req['extra'] else None,
               n_extra=req['extra'])
    if traj:
        res['traj'] = tr_eps
    return res


def build(name, chs, T, E, N, seed, setting, **kw):
    src = [c['source'] for c in chs]
    rng = np.random.default_rng([seed, 7])
    if name == 'naive':
        return BasicSeq(chs, T, E, N, 'all')
    if name == 'equal_split':
        return BasicSeq(chs, T, E, N, 'source', src)
    if name == 'advanced':
        return AdvancedComp(chs, T, E, N)
    if name == 'rdp_static':
        return RDPStatic(chs, T, E, N)
    if name == 'shuffle':
        return ShuffleAmp(chs, T, E, N)
    if name == 'rappor':
        return RapporLite(chs, T, E, N, rng)
    if name == 'crossledger':
        return CrossLedger(chs, T, E, N, **kw)
    raise ValueError(name)


METHODS = ['naive', 'equal_split', 'advanced', 'rdp_static', 'shuffle', 'rappor', 'crossledger']
LABEL = {'naive': 'Naive sequential', 'equal_split': 'Equal per-source split', 'advanced': 'Advanced composition',
         'rdp_static': 'RDP static allocation', 'shuffle': 'Shuffle-model (trusted shuffler)',
         'rappor': 'RAPPOR-style (memoised)', 'crossledger': 'CrossLedger (proposed)'}
ABL = {
    'Full CrossLedger': {},
    '- sensitivity-aware allocation': dict(sens_aware=False),
    '- reserve': dict(reserve=0.0),
    '- graceful degradation': dict(degrade=False),
    '- exact RDP curves (envelope charge)': dict(exact_ledger=False),
    '- reserve and degradation': dict(reserve=0.0, degrade=False),
}


def subsample(data, n):
    return {c: v[:, :n] for c, v in data.items()}


def main(seeds, N=250_000, T=12, quick=False):
    arr, labels, nwin = D.load_motionsense(os.path.join(ROOT, 'data', 'raw'))
    recs, trajs, alts = [], [], []
    t0 = time.time()
    for seed in seeds:
        rng = np.random.default_rng([seed, 1])
        shock_rng = lambda: np.random.default_rng([seed, 99])
        setting_data = {}
        chsA, dA = D.gen_A(N, T, rng)
        chsB, dB = D.gen_B(N, T, np.random.default_rng([seed, 2]), arr, labels, nwin)
        setting_data['A'] = (chsA, dA, D.truth(chsA, dA))
        setting_data['B'] = (chsB, dB, D.truth(chsB, dB))
        jobs = []
        # main comparison, both settings
        for st in ('A', 'B'):
            for m in METHODS:
                jobs.append(dict(exp='main', st=st, m=m, E=8.0, p=0.25, n=N, kw={}, param='default'))
        # ablation (A)
        for lab, kw in ABL.items():
            jobs.append(dict(exp='ablation', st='A', m='crossledger', E=8.0, p=0.25, n=N, kw=kw, param=lab))
        # E sweep (A, with shocks)
        for E in (1.0, 2.0, 4.0, 16.0):
            for m in METHODS:
                jobs.append(dict(exp='sweep_E', st='A', m=m, E=E, p=0.25, n=N, kw={}, param=E))
        # shock sweep
        for p in (0.0, 0.1, 0.5):
            for m in ('rdp_static', 'crossledger'):
                jobs.append(dict(exp='sweep_shock', st='A', m=m, E=8.0, p=p, n=N, kw={}, param=p))
        jobs.append(dict(exp='sweep_shock', st='A', m='rdp_static', E=8.0, p=0.25, n=N, kw={}, param=0.25))
        jobs.append(dict(exp='sweep_shock', st='A', m='crossledger', E=8.0, p=0.25, n=N, kw={}, param=0.25))
        # population sweep
        for n in (25_000, 100_000):
            for m in ('advanced', 'rdp_static', 'shuffle', 'crossledger'):
                jobs.append(dict(exp='sweep_N', st='A', m=m, E=8.0, p=0.25, n=n, kw={}, param=n))
        # reserve and gamma sweeps
        for r in (0.0, 0.05, 0.30):
            jobs.append(dict(exp='sweep_reserve', st='A', m='crossledger', E=8.0, p=0.25, n=N, kw=dict(reserve=r), param=r))
        for g in (0.9, 0.95):
            jobs.append(dict(exp='sweep_gamma', st='A', m='crossledger', E=8.0, p=0.25, n=N, kw=dict(gamma=g), param=g))
        for jb in jobs:
            chs, dat, tr = setting_data[jb['st']]
            n = min(jb['n'], N)
            if n != N:
                dat = subsample(dat, n)
                tr = D.truth(chs, dat)
            mrng = np.random.default_rng([seed, METHODS.index(jb['m']), 5])
            shocks = make_shocks(T, len(chs), jb['p'], shock_rng())
            meth = build(jb['m'], chs, T, jb['E'], n, seed, jb['st'], **jb['kw'])
            traj = (jb['exp'] == 'main')
            res = run_method(meth, chs, dat, tr, shocks, mrng, traj=traj)
            rec = dict(seed=seed, exp=jb['exp'], setting=jb['st'], method=jb['m'], label=(jb['param'] if jb['exp'] == 'ablation' else LABEL[jb['m']]),
                       param=str(jb['param']), E=jb['E'], p=jb['p'], N=n, **{k: v for k, v in res.items() if k != 'traj'})
            if jb['m'] == 'rappor':
                rec['eps_worst'] = meth.eps_worst()
            if jb['m'] == 'crossledger' and jb['exp'] == 'main':
                b, a = meth.alt_accounting()
                alts.append(dict(seed=seed, setting=jb['st'], basic=b, advanced=a, ledger=meth.eps_now()))
            if traj:
                trajs.append(dict(seed=seed, setting=jb['st'], method=jb['m'], traj=res['traj']))
            recs.append(rec)
        print(f'seed {seed} done, {time.time() - t0:.0f}s', flush=True)
        with open(os.path.join(OUT, 'raw_records.json'), 'w') as f:
            json.dump(recs, f)
        with open(os.path.join(OUT, 'trajectories.json'), 'w') as f:
            json.dump(trajs, f)
        with open(os.path.join(OUT, 'alt_accounting.json'), 'w') as f:
            json.dump(alts, f)


if __name__ == '__main__':
    quick = len(sys.argv) > 1 and sys.argv[1] == 'quick'
    if quick:
        main([0], N=20_000)
    else:
        main(list(range(10)))
