"""Synthetic stream generators (Setting A) and MotionSense-resampled streams (Setting B)."""
import os
import glob
import numpy as np

T_DEFAULT = 12


def zipf(k, s):
    p = 1.0 / np.arange(1, k + 1) ** s
    return p / p.sum()


def channels_A():
    return [
        dict(name='telemetry', kind='cat', k=8, p0=zipf(8, 1.0), source='telemetry'),
        dict(name='keyboard', kind='cat', k=16, p0=zipf(16, 1.0), source='keyboard'),
        dict(name='heart_rate', kind='num', lo=50.0, hi=120.0, mu=75.0, sd=12.0, source='health'),
        dict(name='steps', kind='num', lo=0.0, hi=1500.0, mu=450.0, sd=400.0, source='health'),
        dict(name='sleep_min', kind='num', lo=0.0, hi=120.0, mu=45.0, sd=50.0, source='health'),
    ]


def _cat_stream(N, T, p0, conc, phase_scale, rng):
    k = p0.size
    pref = rng.gamma(shape=conc * p0, size=(N, k)).astype(np.float32)
    out = np.empty((T, N), dtype=np.int16)
    for t in range(T):
        w = np.exp(0.6 * np.sin(2 * np.pi * t / T + phase_scale * 2 * np.pi * np.arange(k) / k)).astype(np.float32)
        cs = np.cumsum(pref * w, axis=1)
        u = rng.random(N, dtype=np.float32) * cs[:, -1]
        out[t] = (u[:, None] > cs).sum(1)
    return np.minimum(out, k - 1)


def gen_A(N, T, rng):
    chs = channels_A()
    data = {}
    data[0] = _cat_stream(N, T, chs[0]['p0'], 20.0, 1.0, rng)
    data[1] = _cat_stream(N, T, chs[1]['p0'], 20.0, 0.5, rng)
    base = rng.normal(72, 8, N).astype(np.float32)
    lvl = rng.lognormal(0, 0.4, N).astype(np.float32)
    p_sleep = np.array([0.9, 0.95, 0.9, 0.5, 0.1, 0, 0, 0, 0, 0.02, 0.2, 0.6])
    hr = np.empty((T, N), np.float32)
    st = np.empty((T, N), np.float32)
    sl = np.empty((T, N), np.float32)
    for t in range(T):
        hr[t] = base + 10 * np.sin(2 * np.pi * (t + 1) / T) + rng.normal(0, 5, N)
        prof = 400 * max(0.0, np.sin(np.pi * (t - 1) / 10.0))
        st[t] = rng.gamma(2.0, (prof * lvl + 20.0) / 2.0)
        asleep = rng.random(N) < p_sleep[t % 12]
        sl[t] = np.where(asleep, rng.uniform(60, 120, N), rng.uniform(0, 8, N) * (rng.random(N) < 0.2))
    data[2], data[3], data[4] = hr, st, sl
    return chs, data


# --------------------------------------------------------------- MotionSense (Setting B)
ACT = {'dws': 0, 'ups': 1, 'wlk': 2, 'jog': 3, 'sit': 4, 'std': 5}


def load_motionsense(root, win=50):
    series, labels = [], []
    for d in sorted(glob.glob(os.path.join(root, 'A_DeviceMotion_data', '*_*'))):
        act = ACT[os.path.basename(d).split('_')[0]]
        for f in sorted(glob.glob(os.path.join(d, 'sub_*.csv'))):
            a = np.genfromtxt(f, delimiter=',', skip_header=1)[:, 1:]
            acc = np.sqrt((a[:, 10:13] ** 2).sum(1))
            rot = np.sqrt((a[:, 7:10] ** 2).sum(1))
            pitch = a[:, 1]
            n = (len(a) // win) * win
            if n < win * T_DEFAULT:
                continue
            W = np.stack([x[:n].reshape(-1, win).mean(1) for x in (acc, rot, pitch)], axis=1)
            series.append(W)
            labels.append(act)
    L = max(len(s) for s in series)
    arr = np.full((len(series), L, 3), np.nan, np.float32)
    nwin = np.zeros(len(series), int)
    for i, s in enumerate(series):
        arr[i, :len(s)] = s
        nwin[i] = len(s)
    return arr, np.array(labels), nwin


def channels_B(arr, labels):
    flat = arr.reshape(-1, 3)
    flat = flat[~np.isnan(flat).any(1)]
    names = ['accel_intensity', 'rotation_rate', 'pitch']
    chs = [dict(name='activity_class', kind='cat', k=6, p0=np.bincount(labels, minlength=6) / len(labels) * 0 + zipf(6, 0.5), source='telemetry'),
           dict(name='keyboard', kind='cat', k=16, p0=zipf(16, 1.0), source='keyboard')]
    for j, nm in enumerate(names):
        lo, hi = np.percentile(flat[:, j], [0.5, 99.5])
        chs.append(dict(name=nm, kind='num', lo=float(lo), hi=float(hi), mu=float(flat[:, j].mean()), sd=float(flat[:, j].std()), source='health'))
    return chs


def gen_B(N, T, rng, arr, labels, nwin):
    chs = channels_B(arr, labels)
    s_idx = rng.integers(0, arr.shape[0], N)
    start = (rng.random(N) * (nwin[s_idx] - T + 1)).astype(int)
    win_idx = start[:, None] + np.arange(T)[None, :]
    vals = arr[s_idx[:, None], win_idx, :]
    data = {0: np.tile(labels[s_idx], (T, 1)).astype(np.int16),
            1: _cat_stream(N, T, chs[1]['p0'], 20.0, 0.5, rng)}
    for j in range(3):
        data[2 + j] = np.ascontiguousarray(vals[:, :, j].T)
    return chs, data


def truth(chs, data):
    tr = {}
    for c, ch in enumerate(chs):
        x = data[c]
        if ch['kind'] == 'cat':
            h = np.stack([np.bincount(x[t], minlength=ch['k']) / x.shape[1] for t in range(x.shape[0])])
            tr[c] = dict(win=h, epoch=h.mean(0))
        else:
            tr[c] = dict(win=np.clip(x, ch['lo'], ch['hi']).mean(1))
    return tr
