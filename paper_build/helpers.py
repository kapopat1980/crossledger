def fnum(x, d=3):
    return f"{x:.{d}f}"
def fp(p):
    return f"{p:.4f}"
def fpct(x):
    return f"{100*x:.0f}%" if x >= 0.1 else f"{100*x:.1f}%"
def pm(S, st, m, key, d=3):
    mu, sd = S['main'][st][m][key]
    return f"{mu:.{d}f} ± {sd:.{d}f}"
