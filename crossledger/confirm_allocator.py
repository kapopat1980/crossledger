"""Confirmatory run (pre-specified): does disabling the sensitivity-aware allocator
lower composite error? Fresh seeds 200-209 (never used in design seeds 100-102 or main seeds 0-9).
Hypothesis H1: composite error(sens_aware=False) < composite error(sens_aware=True), settings A and B, E=8, shock p=0.25.
Also reports static RDP for reference."""
import os, json, time, sys
import numpy as np
import data as D
from core import *
from run_experiments import make_shocks, run_method, build, ROOT, OUT
N, T = 250_000, 12
seeds = list(range(200, 210))
arr, labels, nwin = D.load_motionsense(os.path.join(ROOT, 'data', 'raw'))
VAR = {'crossledger_sens': ('crossledger', {}),
       'crossledger_equal': ('crossledger', dict(sens_aware=False)),
       'rdp_static': ('rdp_static', {})}
recs = []
t0 = time.time()
for seed in seeds:
    rng = np.random.default_rng([seed, 1])
    chsA, dA = D.gen_A(N, T, rng)
    chsB, dB = D.gen_B(N, T, np.random.default_rng([seed, 2]), arr, labels, nwin)
    for st, (chs, dat) in {'A': (chsA, dA), 'B': (chsB, dB)}.items():
        tr = D.truth(chs, dat)
        for lab, (m, kw) in VAR.items():
            shocks = make_shocks(T, len(chs), 0.25, np.random.default_rng([seed, 99]))
            mrng = np.random.default_rng([seed, 3, 5])
            meth = build(m, chs, T, 8.0, N, seed, st, **kw)
            r = run_method(meth, chs, dat, tr, shocks, mrng)
            recs.append(dict(seed=seed, setting=st, variant=lab, composite=r['composite'],
                             sup_extra=r['sup_extra'], eps_final=r['eps_final']))
    print('seed', seed, f'{time.time()-t0:.0f}s', flush=True)
    json.dump(recs, open(os.path.join(OUT, 'confirm_allocator.json'), 'w'))
