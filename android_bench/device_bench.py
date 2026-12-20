"""On-device micro-benchmarks for CrossLedger (run in Termux on Android).
Measures: planning time per window, calibration/ledger costs, per-report randomisation cost, memory.
Usage: python device_bench.py            (about 2-4 minutes)"""
import json, math, os, platform, random, resource, statistics, subprocess, sys, time
import numpy as np
import core
from core import CrossLedger, RDPStatic, BasicSeq, ALPHAS, max_rho, eps_from_rdp, krr_eps_for_rho, water_alloc, cost_coeff, mech_for_rho, mech_curve
import data as D

def prop(k):
    try:
        return subprocess.run(['getprop', k], capture_output=True, text=True, timeout=5).stdout.strip()
    except Exception:
        return None

def ts(fn, reps, warm=20):
    for _ in range(warm): fn()
    t = []
    for _ in range(reps):
        a = time.perf_counter_ns(); fn(); t.append((time.perf_counter_ns() - a) / 1000.0)
    t.sort()
    return dict(median_us=statistics.median(t), mean_us=statistics.fmean(t), p95_us=t[int(0.95 * len(t)) - 1], n=len(t))

chs = D.channels_A(); N, T, E = 250_000, 12, 8.0
src = [c['source'] for c in chs]
shocks = [-1, -1, 2, -1, -1, -1, 4, -1, -1, 0, -1, -1]

def run_windows(make):
    m = make(); times = []
    for t in range(T):
        a = time.perf_counter_ns(); m.plan(t, shocks[t]); times.append((time.perf_counter_ns() - a) / 1000.0)
    return times

def plan_stats(make, runs):
    for _ in range(3): run_windows(make)
    allt = []
    for _ in range(runs): allt += run_windows(make)
    allt.sort()
    return dict(median_us=statistics.median(allt), mean_us=statistics.fmean(allt), p95_us=allt[int(0.95 * len(allt)) - 1], n=len(allt))

res = dict(device=dict(model=prop('ro.product.model'), android=prop('ro.build.version.release'), soc=prop('ro.board.platform'),
                        python=platform.python_version(), numpy=np.__version__, machine=platform.machine(), cpus=os.cpu_count()))
print('device:', res['device'], flush=True)
rss0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss

# --- components
cl = CrossLedger(chs, T, E, N)
for t in range(4): cl.plan(t, -1)
tot = cl.total()
res['components'] = {
    'ledger_check_eps_from_rdp': ts(lambda: eps_from_rdp(tot), 5000),
    'max_rho_bisection': ts(lambda: max_rho(tot, E), 1000),
    'krr_calibration_k16': ts(lambda: krr_eps_for_rho(16, 0.05), 500),
    'krr_calibration_k8': ts(lambda: krr_eps_for_rho(8, 0.05), 500),
    'water_filling': ts(lambda: water_alloc(cl.b, 0.07), 2000),
}
print('components done', flush=True)
# --- planners
res['planning_per_window'] = {
    'crossledger': plan_stats(lambda: CrossLedger(chs, T, E, N), 60),
    'rdp_static': plan_stats(lambda: RDPStatic(chs, T, E, N), 60),
    'naive': plan_stats(lambda: BasicSeq(chs, T, E, N, 'all'), 60),
}
print('planners done', flush=True)

# --- single-device randomisers (what a phone really executes per report)
rnd = random.Random(1)
def krr_one(x, k, eps0):
    p = math.exp(eps0) / (math.exp(eps0) + k - 1)
    if rnd.random() < p: return x
    y = rnd.randrange(k - 1); return y + (y >= x)
def gauss_one(x, sigma): return x + rnd.gauss(0.0, sigma)
res['per_report_randomisation'] = {
    'krr_one_report': ts(lambda: krr_one(3, 16, 1.0), 20000),
    'gaussian_one_report': ts(lambda: gauss_one(72.0, 40.0), 20000),
}
def window_total():
    m = CrossLedger(chs, T, E, N)
    def f():
        acts = m.plan(5, -1)
        for a in acts:
            mm = a['mech']
            if mm['kind'] == 'krr': krr_one(1, mm['k'], mm['eps0'])
            else: gauss_one(70.0, mm['sigma'])
    return f
res['one_window_plan_plus_all_reports_us'] = ts(lambda: (lambda g: g())(window_total()), 200, 5)
# --- memory
cl2 = CrossLedger(chs, T, E, N)
res['memory'] = dict(ledger_matrix_bytes=int(cl2.R.nbytes), peak_rss_kb_before=rss0, peak_rss_kb_after=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
out = os.path.expanduser('~/device_results.json')
json.dump(res, open(out, 'w'), indent=1)
print(json.dumps(res, indent=1)); print('\nSaved to', out)
