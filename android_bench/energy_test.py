"""Energy proxy test for Termux on Android (phone UNPLUGGED, screen off).
Needs: pkg install termux-api  + the 'Termux:API' app (F-Droid).  Phases alternate idle / load.
Usage: python energy_test.py [phase_seconds=300] [sample_seconds=10]"""
import json, os, subprocess, sys, threading, time
import core
from core import CrossLedger, RDPStatic, BasicSeq
import data as D

PH = int(sys.argv[1]) if len(sys.argv) > 1 else 300
SAMP = int(sys.argv[2]) if len(sys.argv) > 2 else 10
chs = D.channels_A(); N, T, E = 250_000, 12, 8.0
shocks = [-1, -1, 2, -1, -1, -1, 4, -1, -1, 0, -1, -1]
makers = {'crossledger': lambda: CrossLedger(chs, T, E, N), 'rdp_static': lambda: RDPStatic(chs, T, E, N), 'naive': lambda: BasicSeq(chs, T, E, N, 'all')}
phase = ['start']; samples = []; stop = [False]

def battery():
    try:
        r = subprocess.run(['termux-battery-status'], capture_output=True, text=True, timeout=15)
        return json.loads(r.stdout)
    except Exception as e:
        return {'error': str(e)}
def sampler():
    while not stop[0]:
        b = battery(); b['phase'] = phase[0]; b['t'] = time.time(); samples.append(b); time.sleep(SAMP)

def idle(sec): time.sleep(sec)
def load(name, sec):
    n = 0; end = time.time() + sec
    while time.time() < end:
        m = makers[name]()
        for t in range(T): m.plan(t, shocks[t])
        n += T
    return n

b0 = battery(); print('battery at start:', b0, flush=True)
if 'current' not in b0: print('WARNING: no "current" reading; energy cannot be computed, only battery %.')
threading.Thread(target=sampler, daemon=True).start()
windows = {}
seq = [('idle', None), ('crossledger', 'crossledger'), ('idle', None), ('rdp_static', 'rdp_static'), ('idle', None), ('naive', 'naive'), ('idle', None)]
for i, (label, name) in enumerate(seq):
    phase[0] = f'{label}#{i}'; t0 = time.time(); print('phase', phase[0], flush=True)
    windows[phase[0]] = idle(PH) if name is None else load(name, PH)
    windows[phase[0] + '_secs'] = time.time() - t0
stop[0] = True; time.sleep(1)
json.dump(dict(samples=samples, windows=windows, phase_seconds=PH), open(os.path.expanduser('~/energy_results.json'), 'w'), indent=1)

def mean_cur(prefix):
    v = [abs(s['current']) for s in samples if s.get('phase', '').startswith(prefix) and isinstance(s.get('current'), (int, float))]
    return (sum(v) / len(v)) if v else None
idle_cur = [mean_cur(f'idle#{i}') for i in (0, 2, 4, 6)]
print('mean |current| (uA) in the four idle phases:', idle_cur)
summ = {}
base = [c for c in idle_cur if c is not None]
if base:
    ib = sum(base) / len(base)
    for i, name in ((1, 'crossledger'), (3, 'rdp_static'), (5, 'naive')):
        c = mean_cur(f'{name}#{i}'); w = windows[f'{name}#{i}']
        if c is None or not w: continue
        dI_mA = (c - ib) / 1000.0
        V = 3.85
        summ[name] = dict(extra_mA=dI_mA, windows=w, windows_per_s=w / windows[f'{name}#{i}_secs'],
                          mJ_per_window=(dI_mA / 1000.0) * V * windows[f'{name}#{i}_secs'] * 1000.0 / w)
print(json.dumps(summ, indent=1)); json.dump(summ, open(os.path.expanduser('~/energy_summary.json'), 'w'), indent=1)
print('Saved ~/energy_results.json and ~/energy_summary.json')
