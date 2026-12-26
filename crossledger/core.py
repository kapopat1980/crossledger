"""CrossLedger core: RDP accounting, mechanisms, baselines and the CrossLedger planner.
All experiments are simulation-based. No real-device deployment."""
import math
import numpy as np
try:
    from scipy.stats import norm
except ImportError:  # e.g. Termux without scipy: same CDF via erf
    class norm:
        @staticmethod
        def cdf(x):
            return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

ALPHAS = np.array([1.25, 1.5, 1.75, 2, 2.5, 3, 4, 5, 6, 8, 10, 12, 16, 24, 32, 48, 64, 128.0])
DELTA = 1e-6
LOGD = math.log(1.0 / DELTA)


# ----------------------------------------------------------------- accounting
def eps_from_rdp(R):
    """Classical RDP -> (eps, delta) conversion minimised over the order grid."""
    return float(np.min(R + LOGD / (ALPHAS - 1.0)))


def max_rho(base, E):
    """Largest rho such that base + alpha*rho (zCDP envelope) still converts to eps <= E."""
    if eps_from_rdp(base) > E:
        return 0.0
    lo, hi = 0.0, 60.0
    for _ in range(48):
        mid = 0.5 * (lo + hi)
        if eps_from_rdp(base + ALPHAS * mid) <= E:
            lo = mid
        else:
            hi = mid
    return lo


def rdp_krr(eps0, k):
    """Exact Renyi curve of k-ary randomized response (worst-case neighbouring pair)."""
    a = ALPHAS
    lden = math.log(math.exp(eps0) + k - 1)
    lp, lq = eps0 - lden, -lden
    t1 = a * lp + (1 - a) * lq
    t2 = a * lq + (1 - a) * lp
    terms = [t1, t2]
    if k > 2:
        terms.append(np.full_like(a, math.log(k - 2) + lq))
    m = np.max(np.vstack(terms), axis=0)
    s = sum(np.exp(t - m) for t in terms)
    return (np.log(s) + m) / (a - 1.0)


def rdp_gauss(sigma, delta_range):
    return ALPHAS * (delta_range ** 2) / (2.0 * sigma ** 2)


def krr_eps_for_rho(k, rho):
    """Largest eps0 whose exact curve stays below the zCDP envelope alpha*rho."""
    lo, hi = 1e-6, 14.0
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        if np.all(rdp_krr(mid, k) <= ALPHAS * rho * (1 + 1e-12)):
            lo = mid
        else:
            hi = mid
    return lo


def gauss_eps_for_delta(sigma, rng_, delta_i):
    """Epsilon of the Gaussian mechanism at a given delta (exact analytic curve)."""
    d = rng_

    def dl(e):
        return norm.cdf(d / (2 * sigma) - e * sigma / d) - math.exp(e) * norm.cdf(-d / (2 * sigma) - e * sigma / d)
    if dl(0.0) <= delta_i:
        return 0.0
    lo, hi = 0.0, 200.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if dl(mid) > delta_i:
            lo = mid
        else:
            hi = mid
    return hi


def adv_comp_hetero(eps_list, delta_slack=DELTA):
    e = np.asarray(eps_list, float)
    if e.size == 0:
        return 0.0
    return float(math.sqrt(2 * math.log(1 / delta_slack) * np.sum(e ** 2)) + np.sum(e * (np.exp(e) - 1)))


def adv_comp_uniform(k, eps0, delta_slack=DELTA):
    return math.sqrt(2 * k * math.log(1 / delta_slack)) * eps0 + k * eps0 * (math.exp(eps0) - 1)


def shuffle_eps(eps0, n, delta):
    """Closed-form clone-style amplification bound for pure eps0-LDP randomizers (needs trusted shuffler)."""
    c = (math.exp(eps0) - 1) / (math.exp(eps0) + 1)
    inner = 8 * math.sqrt(math.exp(eps0) * math.log(4 / delta) / n) + 8 * math.exp(eps0) / n
    return math.log(1 + c * inner)


# ----------------------------------------------------------------- mechanisms
def clip(x, ch):
    return np.clip(x, ch['lo'], ch['hi'])


def krr_release(x, k, eps0, rng):
    e = math.exp(eps0)
    p = e / (e + k - 1)
    q = 1.0 / (e + k - 1)
    keep = rng.random(x.size) < p
    other = rng.integers(0, k - 1, x.size)
    other = other + (other >= x)
    y = np.where(keep, x, other)
    counts = np.bincount(y, minlength=k)
    return (counts / x.size - q) / (p - q)


def coarsen_est(x, k, eps0, rng, levels):
    """Report on a domain coarsened by 2**levels, expand estimate uniformly inside merged cells."""
    f = 2 ** levels
    kc = k // f
    xc = x // f
    est_c = krr_release(xc, kc, eps0, rng)
    return np.repeat(est_c / f, f)


def num_gauss(x, ch, sigma, rng):
    return float(np.mean(clip(x, ch) + rng.normal(0, sigma, x.size)))


def num_laplace(x, ch, eps, rng):
    b = (ch['hi'] - ch['lo']) / eps
    return float(np.mean(clip(x, ch) + rng.laplace(0, b, x.size)))


def mech_for_rho(ch, rho, levels=0):
    if ch['kind'] == 'num':
        return dict(kind='gauss', sigma=(ch['hi'] - ch['lo']) / math.sqrt(2 * rho))
    k = ch['k'] // (2 ** levels)
    return dict(kind='krr', k=k, eps0=krr_eps_for_rho(k, rho), levels=levels)


def mech_curve(ch, m):
    if m['kind'] == 'gauss':
        return rdp_gauss(m['sigma'], ch['hi'] - ch['lo'])
    return rdp_krr(m['eps0'], m['k'])


def execute(ch, m, x, rng):
    kind = m['kind']
    if kind == 'gauss':
        return num_gauss(x, ch, m['sigma'], rng)
    if kind == 'laplace':
        return num_laplace(x, ch, m['eps'], rng)
    if kind == 'krr':
        if m.get('levels', 0) == 0:
            return krr_release(x, ch['k'], m['eps0'], rng)
        return coarsen_est(x, ch['k'], m['eps0'], rng, m['levels'])
    raise ValueError(kind)


def alloc_weight(ch):
    """Relative-error cost coefficient C_c (public priors only) -> allocation weight (C^(1/3))."""
    if ch['kind'] == 'num':
        C = (ch['hi'] - ch['lo']) ** 2 / (2 * ch['sd'] ** 2)
    else:
        p0 = ch['p0']
        V = float(np.sum((p0 - 1.0 / ch['k']) ** 2))
        C = ch['k'] ** 3 / (2 * V)
    return C ** (1.0 / 3.0)


def cost_coeff(ch):
    """Public-prior cost coefficient C_c (normalised variance ~ C_c / (rho N))."""
    if ch['kind'] == 'num':
        return (ch['hi'] - ch['lo']) ** 2 / (2 * ch['sd'] ** 2)
    V = float(np.sum((ch['p0'] - 1.0 / ch['k']) ** 2))
    return ch['k'] ** 3 / (2 * V)


def water_alloc(b, rho_total):
    """Minimise sum_c sqrt(b_c/(rho_c+b_c)) (saturating relative error) subject to sum rho_c = rho_total.
    Stationarity: rho_c = (sqrt(b_c)/(2 lam))^(2/3) - b_c, clipped at a small floor; lam found by bisection."""
    b = np.asarray(b, float)
    floor = 0.5 * rho_total / b.size
    lo, hi = 1e-12, 1e6
    for _ in range(80):
        lam = math.sqrt(lo * hi)
        rho = np.maximum((np.sqrt(b) / (2 * lam)) ** (2 / 3) - b, floor)
        if rho.sum() > rho_total:
            lo = lam
        else:
            hi = lam
    rho = np.maximum((np.sqrt(b) / (2 * hi)) ** (2 / 3) - b, floor)
    return rho * (rho_total / rho.sum())


# ----------------------------------------------------------------- methods
class Method:
    name = 'base'
    serves_extra_cat = False

    def __init__(self, chs, T, E, N):
        self.chs, self.T, self.E, self.N = chs, T, E, N
        self.nch = len(chs)
        self.nrel = self.nch * T
        self.counters = dict(served=0, suppressed=0)

    def plan(self, t, extra):
        raise NotImplementedError

    def eps_now(self):
        raise NotImplementedError

    def release(self, a, x, rng):
        return execute(self.chs[a['ch']], a['mech'], x, rng)


class BasicSeq(Method):
    """Naive sequential composition. split='all' (equal over releases) or 'source' (equal over sources then releases)."""

    def __init__(self, chs, T, E, N, split='all', source_of=None):
        super().__init__(chs, T, E, N)
        self.name = 'Naive sequential' if split == 'all' else 'Equal per-source split'
        if split == 'all':
            self.eps_c = [E / self.nrel] * self.nch
        else:
            srcs = sorted(set(source_of))
            per_src = E / len(srcs)
            cnt = {s: source_of.count(s) for s in srcs}
            self.eps_c = [per_src / (cnt[source_of[c]] * T) for c in range(self.nch)]
        self.spent = 0.0

    def plan(self, t, extra):
        acts = []
        for c, ch in enumerate(self.chs):
            m = dict(kind='krr', k=ch['k'], eps0=self.eps_c[c], levels=0) if ch['kind'] == 'cat' else dict(kind='laplace', eps=self.eps_c[c])
            acts.append(dict(ch=c, type='reg', served=True, mech=m, level=1.0))
            self.spent += self.eps_c[c]
        if extra >= 0:
            acts.append(dict(ch=extra, type='extra', served=False, mech=None, level=0.0))
        return acts

    def eps_now(self):
        return self.spent

    def releases_eps(self):
        return [self.eps_c[c] for c in range(self.nch) for _ in range(self.T)]


class AdvancedComp(Method):
    name = 'Advanced composition'

    def __init__(self, chs, T, E, N):
        super().__init__(chs, T, E, N)
        lo, hi = 1e-6, 20.0
        for _ in range(60):
            mid = 0.5 * (lo + hi)
            if adv_comp_uniform(self.nrel, mid) <= E:
                lo = mid
            else:
                hi = mid
        self.eps0 = lo
        self.k_done = 0

    def plan(self, t, extra):
        acts = []
        for c, ch in enumerate(self.chs):
            m = dict(kind='krr', k=ch['k'], eps0=self.eps0, levels=0) if ch['kind'] == 'cat' else dict(kind='laplace', eps=self.eps0)
            acts.append(dict(ch=c, type='reg', served=True, mech=m, level=1.0))
            self.k_done += 1
        if extra >= 0:
            acts.append(dict(ch=extra, type='extra', served=False, mech=None, level=0.0))
        return acts

    def eps_now(self):
        return adv_comp_uniform(self.k_done, self.eps0) if self.k_done else 0.0


class RDPStatic(Method):
    name = 'RDP static allocation'

    def __init__(self, chs, T, E, N):
        super().__init__(chs, T, E, N)
        self.rho = max_rho(np.zeros(len(ALPHAS)), E) / self.nrel
        self.R = np.zeros(len(ALPHAS))
        self.mechs = [mech_for_rho(ch, self.rho) for ch in chs]

    def plan(self, t, extra):
        acts = []
        for c, ch in enumerate(self.chs):
            self.R += mech_curve(ch, self.mechs[c])
            acts.append(dict(ch=c, type='reg', served=True, mech=self.mechs[c], level=1.0))
        if extra >= 0:
            acts.append(dict(ch=extra, type='extra', served=False, mech=None, level=0.0))
        return acts

    def eps_now(self):
        return eps_from_rdp(self.R)


class ShuffleAmp(Method):
    name = 'Shuffle-model (trusted shuffler)'

    def __init__(self, chs, T, E, N):
        super().__init__(chs, T, E, N)
        k = self.nrel
        dc = DELTA / (2 * k)
        cap = math.log(N / (16 * math.log(2 / dc)))
        lo, hi = 1e-6, min(cap, 12.0)

        def total(e0):
            ec = shuffle_eps(e0, N, dc)
            return adv_comp_uniform(k, ec, DELTA / 2)
        for _ in range(60):
            mid = 0.5 * (lo + hi)
            if total(mid) <= E:
                lo = mid
            else:
                hi = mid
        self.eps0 = lo
        self.ec = shuffle_eps(lo, N, dc)
        self.k_done = 0

    def plan(self, t, extra):
        acts = []
        for c, ch in enumerate(self.chs):
            m = dict(kind='krr', k=ch['k'], eps0=self.eps0, levels=0) if ch['kind'] == 'cat' else dict(kind='laplace', eps=self.eps0)
            acts.append(dict(ch=c, type='reg', served=True, mech=m, level=1.0))
            self.k_done += 1
        if extra >= 0:
            acts.append(dict(ch=extra, type='extra', served=False, mech=None, level=0.0))
        return acts

    def eps_now(self):
        return adv_comp_uniform(self.k_done, self.ec, DELTA / 2) if self.k_done else 0.0


class RapporLite(Method):
    """RAPPOR-style memoised permanent + instantaneous randomisation for categorical channels
    (health channels fall back to equal-split Laplace). Device-level loss is accounted as
    (#distinct values reported) x eps_inf, planned for the worst case min(T, k) values."""
    name = 'RAPPOR-style (memoised)'
    serves_extra_cat = True

    def __init__(self, chs, T, E, N, rng):
        super().__init__(chs, T, E, N)
        ncat = sum(1 for c in chs if c['kind'] == 'cat')
        nnum = self.nch - ncat
        self.E_cat = E * ncat / self.nch
        self.E_num = E - self.E_cat
        self.p, self.q = 0.5, 0.75
        self.f, self.eps_inf, self.eps_num = {}, {}, {}
        for c, ch in enumerate(chs):
            if ch['kind'] == 'cat':
                e_inf = (self.E_cat / ncat) / min(T, ch['k'])
                self.eps_inf[c] = e_inf
                self.f[c] = 2.0 / (1.0 + math.exp(e_inf / 2.0))
            else:
                self.eps_num[c] = self.E_num / (nnum * T)
        self.perm = {c: np.zeros((N, ch['k'], ch['k']), dtype=np.uint8) for c, ch in enumerate(chs) if ch['kind'] == 'cat'}
        self.seen = {c: np.zeros((N, ch['k']), dtype=bool) for c, ch in enumerate(chs) if ch['kind'] == 'cat'}
        self.rng = rng
        self.num_spent = 0.0

    def plan(self, t, extra):
        acts = []
        for c, ch in enumerate(self.chs):
            if ch['kind'] == 'cat':
                acts.append(dict(ch=c, type='reg', served=True, mech=dict(kind='rappor'), level=1.0))
            else:
                acts.append(dict(ch=c, type='reg', served=True, mech=dict(kind='laplace', eps=self.eps_num[c]), level=1.0))
                self.num_spent += self.eps_num[c]
        if extra >= 0:
            if self.chs[extra]['kind'] == 'cat':
                acts.append(dict(ch=extra, type='extra', served=True, mech=dict(kind='rappor'), level=1.0))
            else:
                acts.append(dict(ch=extra, type='extra', served=False, mech=None, level=0.0))
        return acts

    def release(self, a, x, rng):
        if a['mech']['kind'] != 'rappor':
            return super().release(a, x, rng)
        c = a['ch']
        k = self.chs[c]['k']
        f, p, q = self.f[c], self.p, self.q
        N = x.size
        new = ~self.seen[c][np.arange(N), x]
        idx = np.nonzero(new)[0]
        if idx.size:
            vals = x[idx]
            bits = np.zeros((idx.size, k), dtype=np.uint8)
            bits[np.arange(idx.size), vals] = 1
            u = rng.random((idx.size, k))
            bits = np.where(u < f / 2, 1, np.where(u < f, 0, bits)).astype(np.uint8)
            self.perm[c][idx, vals, :] = bits
            self.seen[c][idx, vals] = True
        B = self.perm[c][np.arange(N), x, :]
        S = np.where(B == 1, rng.random((N, k)) < q, rng.random((N, k)) < p)
        cnt = S.sum(0).astype(float)
        nhat = (cnt - N * p - (q - p) * (f / 2) * N) / ((q - p) * (1 - f))
        return nhat / N

    def eps_now(self):
        d = 0.0
        for c in self.perm:
            d += self.seen[c].sum(1).mean() * self.eps_inf[c]
        return d + self.num_spent

    def eps_worst(self):
        d = 0.0
        for c in self.perm:
            d += self.seen[c].sum(1).max() * self.eps_inf[c]
        return d + self.num_spent


class CrossLedger(Method):
    name = 'CrossLedger (proposed)'

    def __init__(self, chs, T, E, N, reserve=0.15, gamma=1.0, sens_aware=False, degrade=True,
                 exact_ledger=True, name=None):
        super().__init__(chs, T, E, N)
        self.R = np.zeros((self.nch, len(ALPHAS)))
        self.reserve, self.gamma = reserve, gamma
        self.sens_aware, self.degrade, self.exact = sens_aware, degrade, exact_ledger
        self.b = np.array([cost_coeff(ch) for ch in chs]) / N
        self.share = np.ones(self.nch) / self.nch
        if name:
            self.name = name
        self.log = []  # (ch, mech) of every served release for alternative accounting

    def total(self):
        return self.R.sum(0)

    def plan(self, t, extra):
        T, E = self.T, self.E
        Wleft = T - t
        rho_rem = max_rho(self.total(), E)
        r_t = self.reserve * (Wleft - 1) / max(T - 1, 1)
        rho_plan = (1 - r_t) * rho_rem
        w = self.gamma ** np.arange(t, T)
        rho_win = rho_plan * w[0] / w.sum()
        future_plan = rho_plan * (w[1:].sum() / w.sum()) if Wleft > 1 else 0.0
        acts, alloc = [], {}
        rho_vec = water_alloc(self.b, rho_win) if self.sens_aware else rho_win * self.share
        for c, ch in enumerate(self.chs):
            rho_c = float(rho_vec[c])
            alloc[c] = rho_c
            m = mech_for_rho(ch, rho_c)
            cur = mech_curve(ch, m) if self.exact else ALPHAS * rho_c
            self.R[c] += cur
            self.log.append((c, m))
            acts.append(dict(ch=c, type='reg', served=True, mech=m, level=1.0))
        if extra >= 0:
            allowed = max_rho(self.total(), E) - future_plan
            ch = self.chs[extra]
            served = False
            levels = [(1.0, 0), (0.5, 1), (0.25, 2)] if self.degrade else [(1.0, 0)]
            for lv, coarse in levels:
                rho_e = alloc[extra] * lv
                if rho_e <= allowed:
                    lc = coarse if ch['kind'] == 'cat' and ch['k'] // (2 ** coarse) >= 2 else 0
                    m = mech_for_rho(ch, rho_e, lc)
                    cur = mech_curve(ch, m) if self.exact else ALPHAS * rho_e
                    self.R[extra] += cur
                    self.log.append((extra, m))
                    acts.append(dict(ch=extra, type='extra', served=True, mech=m, level=lv))
                    served = True
                    break
            if not served:
                acts.append(dict(ch=extra, type='extra', served=False, mech=None, level=0.0))
        return acts

    def eps_now(self):
        return eps_from_rdp(self.total())

    def alt_accounting(self):
        """Basic and advanced composition charged on the same realised release sequence."""
        eps_basic, d_i = [], DELTA / (2 * max(len(self.log), 1))
        for c, m in self.log:
            ch = self.chs[c]
            if m['kind'] == 'krr':
                eps_basic.append(m['eps0'])
            else:
                eps_basic.append(gauss_eps_for_delta(m['sigma'], ch['hi'] - ch['lo'], d_i))
        return float(sum(eps_basic)), adv_comp_hetero(eps_basic, DELTA / 2)
