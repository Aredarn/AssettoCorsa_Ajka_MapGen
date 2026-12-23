f="road_heights.py"; s=open(f,encoding="utf-8").read()
def rep(a,b,n=1):
    global s; assert s.count(a)==n,(s.count(a),a[:70]); s=s.replace(a,b)
rep('''        if (np.abs(s[k:j + 1]) > 1.6 * e[k:j + 1]).any():
            out[k:j + 1] = s[k:j + 1]
        k = j + 1
''','''        if (np.abs(s[k:j + 1]) > 1.6 * e[k:j + 1]).any() and _smoother(ground, s, k, j, int(np.median(cnt[k:j + 1]))):
            out[k:j + 1] = s[k:j + 1]
        k = j + 1
''')
rep('''def solve(line, ground, P, A, Q, near=12.0):''','''def _smoother(ground, dz, a, b, n):
    """a real bank or cutting makes the road smoother than the ground model; a wandering receiver (woods) makes it rougher"""
    L = (b - a + 1) * DS
    big = float(np.abs(dz[a:b + 1]).max())
    if L > 700.0 and n < 6 or (big > 9.0 and n < 3) or (dz[a:b + 1].min() < -3.0 and n < 4):
        return False
    lo, hi = max(a - 12, 0), min(b + 13, len(ground))
    z0 = np.asarray(ground[lo:hi], float)
    z1 = z0 + np.where((np.arange(lo, hi) >= a) & (np.arange(lo, hi) <= b), dz[lo:hi], 0.0)
    if len(z0) < 12:
        return False
    q = 4                                              # bends of the height line on a 40 m scale
    r = lambda z: np.abs(z[2 * q:] - 2 * z[q:-q] + z[:-2 * q]).sum()      # noqa: E731
    t = lambda z: np.abs(np.diff(z)).sum() - abs(z[-1] - z[0])            # noqa: E731    (up and down for nothing)
    return r(z1) < 0.8 * r(z0) and t(z1) <= t(z0) + 0.3


def solve(line, ground, P, A, Q, near=12.0):''')
rep('''        dz, ok, cnt, sp = solve(G, z, P, A, Q)
''','''        bad = z < -90.0                                # (no data: outside the county; the build uses the radar ground there)
        if bad.any():
            bad = np.convolve(bad.astype(float), np.ones(61), "same")[:len(bad)] > 0 if len(bad) > 61 else np.ones(len(bad), bool)
        if bad.all():
            continue
        z = np.where(bad, np.nan, z)
        g_ = np.nonzero(~bad)[0]
        z = np.interp(np.arange(len(z)), g_, z[g_])
        use = ~np.isin(np.arange(len(G)), np.nonzero(bad)[0])
        dz, ok, cnt, sp = solve(np.where(use[:, None], G, 1e7), z, P, A, Q) if bad.any() else solve(G, z, P, A, Q)
        dz = np.where(bad, 0.0, dz)
''')
open(f,"w",encoding="utf-8").write(s)
