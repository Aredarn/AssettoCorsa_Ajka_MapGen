s=open("dual.py",encoding="utf-8").read()
old='''        near &= np.array([B.sidx.edge_dist(float(p[0]), float(p[1])) > 0.5 for p in C]) if getattr(B, "sidx", None) else True
        nrm = _pos(c, s, np.ones(len(s))) - C
        z = np.interp(s, c["L"], c["z"]) - base
'''
new='''        nrm = _pos(c, s, np.ones(len(s))) - C
        z = np.interp(s, c["L"], c["z"]) - base
        if getattr(B, "sidx", None):
            # v101: where the middle is paved (the hatched noses where the two carriageways part, Street View 2026 at
            # road 8's start east of Ajka) a concrete barrier stands on the asphalt instead of the W-beam; not where a
            # street crosses or meets the median
            paved = np.array([B.sidx.edge_dist(float(p[0]), float(p[1])) <= 0.5 for p in C])
            tap = paved & near & (np.interp(s, c["L"], c["sep"]) - W > 0.5)
            if tap.any() and others is not None:
                tap &= np.array([np.hypot(*(others - p).T).min() > 15.0 if len(others) else True for p in C])
            n_j += _runs(tap, lambda q: _jersey(B, C[q], nrm[q], z[q]))
            near &= ~paved
'''
assert s.count(old)==1; s=s.replace(old,new)
old2='''    A = np.vstack(ways)
    base = float(B.c.get("base", 0.0))
    for c in cs:
'''
new2='''    A = np.vstack(ways)
    base = float(B.c.get("base", 0.0))
    O = [np.asarray(w["P"], float) for w in S["ways"] if not w.get("dual") and len(w["P"]) and
         w.get("cls") not in ("footway", "path", "cycleway", "track", "steps")]
    others = np.vstack(O) if O else np.zeros((0, 2))
    n_j = 0.0
    for c in cs:
'''
assert s.count(old2)==1; s=s.replace(old2,new2)
old3='''    def mine(p):
        return any(_near(c["P"], np.asarray(p)[None])[1][0] < 8.0 for c in cs)
    return n_m, mine
'''
new3='''    B.notes["median_concrete_barrier_m"] = int(n_j)

    def mine(p):
        return any(_near(c["P"], np.asarray(p)[None])[1][0] < 8.0 for c in cs)
    return n_m, mine


def _runs(mask, fn, step=4.0, min_len=16.0):
    """fn(slice) on each run of True at least min_len long -> the summed metres"""
    n, k = 0.0, 0
    while k < len(mask):
        if not mask[k]:
            k += 1
            continue
        j = k
        while j + 1 < len(mask) and mask[j + 1]:
            j += 1
        if (j - k) * step >= min_len:
            fn(slice(k, j + 1))
            n += (j - k) * step
        k = j + 1
    return n


JERSEY = ((-0.305, -0.10), (-0.305, 0.075), (-0.20, 0.33), (-0.075, 0.81), (0.075, 0.81), (0.20, 0.33),
          (0.305, 0.075), (0.305, -0.10))


def _jersey(B, P, nrm, z):
    """a concrete New Jersey barrier along P (its axis), z the road's height; collidable"""
    zs = np.convolve(np.r_[z[0], z, z[-1]], [.25, .5, .25], mode="valid")
    L = _arc(P)
    m = len(JERSEY)
    V, F, U = [], [], []
    for q in range(len(P)):
        u = 0.0
        for c, (o, h) in enumerate(JERSEY):
            p = P[q] + nrm[q] * o
            V.append((p[0], p[1], zs[q] + h))
            if c:
                u += math.hypot(o - JERSEY[c - 1][0], h - JERSEY[c - 1][1])
            U.append((L[q] / 2.0, u / 2.0))
    for q in range(len(P) - 1):
        for c in range(m - 1):
            a = q * m + c
            F += [(a, a + m, a + m + 1), (a, a + m + 1, a + 1)]
    for q in (0, len(P) - 1):                              # the two ends, both ways round
        a = q * m
        for c in range(1, m - 1):
            F += [(a, a + c, a + c + 1), (a, a + c + 1, a + c)]
    B.g.add("det_concrete", V, F, U, "phys")
    return float(L[-1])
'''
assert s.count(old3)==1; s=s.replace(old3,new3)
open("dual.py","w",encoding="utf-8").write(s); print("ok")
