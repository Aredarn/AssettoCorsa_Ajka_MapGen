"""
seam_fill.py - merged map: closes the holes in the ground between a region and the ones built before it (v98).

Triangles that straddle the border were dropped whole on both sides, which left gaps of a few m2 beside the road - deep
enough for a car. After the heights are fitted (seam_fit.py) every cell of 0.5 m without any ground, closed in by ground
and near both regions, gets a patch: the heights of the rim carried inwards, reaching two cells under its neighbours.

  patch(records, kn5_paths, name, log) -> a record for the .kn5, or None
"""
import re

import numpy as np

import seam_fit as SF

G = 0.5               # m: cell
K = 1 << 22
C = 80                # cells: one coarse square (40 m)
MAX = 6000.0          # m2: a larger gap is a place that was never meant to be built (nothing is laid there)
GAP = 80              # cells (40 m): a gap with ground on both sides, at most this wide, is closed even if it runs out to
#                       the map's edge (the two regions' borders leave long open strips between them)
UNDER = 0.04          # m: the patch's overlap lies this far under the real ground


def _cells(P):
    return (np.floor(P[:, 0] / G).astype(np.int64) + K // 2) * K + np.floor(P[:, 1] / G).astype(np.int64) + K // 2


def _has(s, q):
    if isinstance(s, tuple):                                 # in any of several lists (only whether, not where)
        h = _has(s[0], q)[0]
        for k in s[1:]:
            h = h | _has(k, q)[0]
        return h, None
    if not len(s):
        return np.zeros(len(q), bool), np.zeros(len(q), np.int64)
    p = np.minimum(np.searchsorted(s, q), len(s) - 1)
    return s[p] == q, p


def _far(name, mat):
    return "FAR" in name and mat.startswith("terrain")


def _ground(name, mat):
    return "FAR" not in name and (mat.startswith("terrain") or re.match(r"^\d+(ROAD|GRASS)", name) is not None)


def _low(L):
    """lists of points -> sorted cells and the lowest height in each"""
    if not L:
        return np.zeros(0, np.int64), np.zeros(0)
    k, z = np.concatenate([a for a, _ in L]), np.concatenate([b for _, b in L])
    o = np.lexsort((z, k))
    k, z = k[o], z[o]
    f = np.r_[True, k[1:] != k[:-1]]
    return k[f], z[f]


def _raster(T):
    """every cell whose centre (or a point of a 0.25 m net) lies on a triangle; terrain triangles can be 60 m long"""
    L = []
    e = np.max([np.linalg.norm(T[:, a, :2] - T[:, b, :2], axis=1) for a, b in ((0, 1), (1, 2), (2, 0))], axis=0)
    n = np.maximum(np.ceil(e / 0.25), 1).astype(int)
    n = np.where(n > 16, (np.ceil(n / 16) * 16).astype(int), n)
    for k in np.unique(n):
        t = T[n == k]
        i, j = np.meshgrid(np.arange(k + 1), np.arange(k + 1))
        q = i + j <= k
        a, b = i[q] / k, j[q] / k
        c = 1 - a - b
        m = max(1, int(3000000 // len(a)))
        for s in range(0, len(t), m):
            u = t[s:s + m]
            P = (u[:, None, 0] * a[None, :, None] + u[:, None, 1] * b[None, :, None] + u[:, None, 2] * c[None, :, None]).reshape(-1, 3)
            L.append(_low([(_cells(P), P[:, 2])]))
    return _low(L)


def _box(T, sq):
    """triangles whose box meets one of the 40 m squares"""
    w = C * G
    lo, hi = np.floor(T[:, :, :2].min(1) / w).astype(np.int64), np.floor(T[:, :, :2].max(1) / w).astype(np.int64)
    out = np.zeros(len(T), bool)
    sh = K // 2 % C
    for a in range(-1, 2 + int((hi - lo).max() if len(T) else 0)):
        for b in range(-1, 2 + int((hi - lo).max() if len(T) else 0)):
            x, y = np.minimum(lo[:, 0] + a, hi[:, 0] + 1), np.minimum(lo[:, 1] + b, hi[:, 1] + 1)
            out |= _has(sq, (((x * C + K // 2 - sh) // C) * K + (y * C + K // 2 - sh) // C))[0]
    return out


def _sq(k):
    return np.unique((k // K // C) * K + (k % K) // C)


def _grow(s):
    return np.unique(np.concatenate([s + a * K + b for a in (-1, 0, 1) for b in (-1, 0, 1)]))


def _gaps(N, kk):
    """cells without ground that have ground on both sides, west and east or south and north, at most GAP cells apart"""
    out = []
    W = C + 2 * GAP
    for s in N.tolist():
        x0, y0 = s // K * C - GAP, s % K * C - GAP
        g = np.zeros((W, W), bool)
        xs = np.arange(W)
        q = ((x0 + xs)[:, None] * K + y0 + xs[None]).ravel()
        g = _has(kk, q)[0].reshape(W, W)
        if g[GAP:-GAP, GAP:-GAP].all():
            continue
        ok = np.zeros((W, W), bool)
        for h in (g, g.T):
            i = np.broadcast_to(np.arange(W), (W, W))
            lo = np.maximum.accumulate(np.where(h, i, -10 ** 6), 1)
            hi = np.minimum.accumulate(np.where(h, i, 10 ** 6)[:, ::-1], 1)[:, ::-1]
            c = hi - lo <= GAP
            ok |= c if h is g else c.T
        ok &= ~g
        a, b = np.nonzero(ok[GAP:-GAP, GAP:-GAP])
        out.append((x0 + GAP + a) * K + y0 + GAP + b)
    return np.concatenate(out) if out else np.zeros(0, np.int64)


def _holes(N, kk):
    """(cells, pieces, m2, pieces left): the cells of the squares N that nothing of kk covers, closed in or between two
    borders"""
    # the cells without ground there, in connected pieces (runs joined row by row would be faster; there are few)
    i, j = (a.ravel() for a in np.meshgrid(np.arange(C), np.arange(C), indexing="ij"))
    free = []
    for s in N:
        q = (s // K * C + i) * K + (s % K) * C + j
        free.append(q[~_has(kk, q)[0]])
    free = set(np.concatenate(free).tolist()) if free else set()
    inside = set(N.tolist())
    n_, area, big = 0, 0.0, 0
    hole = []
    while free:
        s = free.pop()
        st, c, open_ = [s], [s], False
        while st:
            u = st.pop()
            for v in (u + 1, u - 1, u + K, u - K):
                if v in free:
                    free.discard(v)
                    st.append(v)
                    c.append(v)
                elif not open_ and (v // K // C) * K + (v % K) // C not in inside:
                    open_ = True                              # it runs out of the zone: the map's edge
        if open_ or len(c) * G * G > MAX:
            big += 1
            continue
        if len(c) >= 2:
            n_ += 1
            area += len(c) * G * G
            hole += c
    strip = _gaps(N, kk)
    new = np.setdiff1d(strip, np.array(hole, np.int64)) if hole else strip
    area += len(new) * G * G
    hole += new.tolist()
    return hole, n_, area, big


def patch(records, paths, name, log=print):
    own = []
    for r in records:
        if not len(r["F"]):
            continue
        F, fm = SF._tri(r)
        ok = np.array([_ground(str(r["name"]), str(m)) for m in r["mats"]])
        F = F if fm is None and ok[0] else F[:0] if fm is None else F[ok[np.asarray(fm, int)]]
        if len(F):
            own.append(np.asarray(r["V"], float)[F])
    if not own:
        return None
    def corners(t):
        return _sq(np.unique(_cells(t.reshape(-1, 3)))) if len(t) else np.zeros(0, np.int64)

    sa = np.unique(np.concatenate([corners(t) for t in own]))
    sb = []
    for path in paths:
        for nm, mat, get, _ in SF.kn5_meshes(path):
            if _ground(nm, mat):
                V, f = get()
                sb.append(corners(V[f]))
    if not sb:
        return None
    N = np.intersect1d(_grow(sa), _grow(np.unique(np.concatenate(sb))))      # 40 m squares near both
    if not len(N):
        return None
    wide = _grow(N)
    T = []
    for path in paths:                                        # every triangle that reaches into them, however long
        for nm, mat, get, (bx, by, br) in SF.kn5_meshes(path):
            if _ground(nm, mat):
                V, f = get()
                t = V[f]
                T.append(t[_box(t, wide)])
    far = []
    for path in paths:
        for nm, mat, get, _ in SF.kn5_meshes(path):
            if _far(nm, mat):
                V, f = get()
                t = V[f]
                far.append(t[_box(t, wide)])
    for r in records:
        if len(r["F"]) and _far(str(r["name"]), str(r["mats"][0])):
            F, _ = SF._tri(r)
            t = np.asarray(r["V"], float)[F]
            far.append(t[_box(t, wide)])
    kf, zf = _raster(np.concatenate(far)) if sum(map(len, far)) else _low([])
    kb, zb = _raster(np.concatenate(T)) if sum(map(len, T)) else _low([])
    ka, za = _raster(np.concatenate([t[_box(t, wide)] for t in own]))
    del T, far, own                                          # (v103: Veszprem's border zone filled the memory)
    kk, zz = _low([(ka, za), (kb, zb)])
    del ka, za, kb, zb
    # holes in the near ground, and those where not even the distant hills' surface is left (v98: the sky showed
    # through beside the fields, where one region's ground ends at the other's backdrop)
    hole, n_, area, big = _holes(N, kk)
    h2, n2, _, _ = _holes(N, (kk, kf)) if len(kf) else ([], 0, 0, 0)
    new = set(h2) - set(hole)
    if new:
        log("seam fill: %.0f m2 more towards the distant hills" % (len(new) * G * G))
        hole += sorted(new)
    log("seam fill: %d holes in the ground along the seams, %.0f m2 (%d larger or open ones left)" % (n_, area, big))
    if not hole:
        return None
    # heights: the rim's, carried inwards ring by ring (mean of the known neighbours), then smoothed inside
    H = np.array(sorted(hole), np.int64)
    Z = {}
    cells = set(hole)
    rim = H
    for _ in range(2):
        rim = np.setdiff1d(_grow(rim), np.array(sorted(cells), np.int64))
        cells |= set(rim.tolist())
    allc = np.array(sorted(cells), np.int64)
    h, p = _has(kk, allc)
    z = np.where(h, zz[p] - UNDER, np.nan)
    if len(kf):
        hf, pf = _has(kf, allc)
        z = np.where(~h & hf, zf[pf] - UNDER, z)
    z[np.isin(allc, H)] = np.nan
    nb = [np.where(a, b, -1) for a, b in (_has(allc, allc + a_ * K + b_) for a_ in (-1, 0, 1) for b_ in (-1, 0, 1) if a_ or b_)]
    fixed = np.isfinite(z)
    for _ in range(400):
        miss = ~np.isfinite(z)
        if not miss.any():
            break
        Q = np.array([np.where(b >= 0, z[b], np.nan) for b in nb])
        ok = np.isfinite(Q)
        c = ok.sum(0)
        new = np.where(c > 0, np.where(ok, Q, 0.0).sum(0) / np.maximum(c, 1), np.nan)
        z = np.where(miss, new, z)
    for _ in range(150):
        Q = np.array([np.where(b >= 0, z[b], z) for b in nb])
        z = np.where(fixed, z, Q.mean(0))
    keep = np.isfinite(z)
    allc, z = allc[keep], z[keep]
    # one vertex per cell centre, a quad between four neighbouring cells
    V = np.c_[(allc // K - K // 2 + 0.5) * G, (allc % K - K // 2 + 0.5) * G, z]
    idx = np.arange(len(allc))
    a, (hb, b), (hc, cc), (hd, d) = idx, _has(allc, allc + K), _has(allc, allc + K + 1), _has(allc, allc + 1)
    q = hb & hc & hd
    F = np.concatenate([np.c_[a, b, cc][q], np.c_[a, cc, d][q]])
    if not len(F):
        return None
    uv = None
    for r in records:                                        # the grass's own texture scale: uv is linear in x, y
        if str(r["mats"][0]) == "terrain_grass" and len(r["mats"]) == 1 and "FAR" not in str(r["name"]) and len(r["V"]) > 200:
            W = np.asarray(r["V"], float)
            U = np.asarray(r["UV"], float)
            A = np.c_[W[:, :2], np.ones(len(W))]
            s_, res, _, _ = np.linalg.lstsq(A, U, rcond=None)
            if np.abs(A @ s_ - U).max() < 0.05:
                uv = np.c_[V[:, :2], np.ones(len(V))] @ s_
                break
    if uv is None:
        uv = V[:, :2] / 4.0
    return dict(name=name, mats=["terrain_grass"], V=V, UV=uv - np.floor(uv.min(0)), F=F)


def curtain(records, paths, name, log=print, deep=6.0):
    """a skirt under the border of the ground wherever two regions meet at different heights: one sees the void through
    the slit otherwise (a step of 0.3 m, 30 m long, shows as a white strip). Only drawn, no collision: name must not be
    a surface key"""
    own = []
    for r in records:
        if len(r["F"]):
            F, fm = SF._tri(r)
            ok = np.array([_ground(str(r["name"]), str(m)) and m != "tree_collision" for m in r["mats"]])
            F = F[ok[np.asarray(fm, int)]] if fm is not None else F if ok[0] else F[:0]
            if len(F):
                own.append(np.asarray(r["V"], float)[F])
    T = []
    for path in paths:
        for nm, mat, get, _ in SF.kn5_meshes(path):
            if _ground(nm, mat) and mat != "tree_collision":
                V, f = get()
                T.append(V[f])
    if not own or not T:
        return None
    A, B = np.concatenate(own), np.concatenate(T)
    sq = lambda t: np.unique(_cells(t.reshape(-1, 3)) // K // C * K + _cells(t.reshape(-1, 3)) % K // C)   # noqa: E731
    N = np.intersect1d(_grow(sq(A)), _grow(sq(B)))
    if not len(N):
        return None
    A, B = A[_box(A, N)], B[_box(B, N)]
    (ka, za), (kb, zb) = _raster(A), _raster(B)
    ga, gb = ka, kb
    for _ in range(3):
        ga, gb = _grow(ga), _grow(gb)
    meet = np.intersect1d(ga, gb)                              # within 1.5 m of both
    kl, zl = _low([(ka, za), (kb, zb)])
    Vs, Fs, n = [], [], 0
    for X in (A, B):
        X = X[_box(X, np.unique(_sq(meet)))]
        P = np.round(X * 100).astype(np.int64)
        e0 = np.concatenate([P[:, 0], P[:, 1], P[:, 2]])
        e1 = np.concatenate([P[:, 1], P[:, 2], P[:, 0]])
        co = np.concatenate([X[:, 0], X[:, 1], X[:, 2]]), np.concatenate([X[:, 1], X[:, 2], X[:, 0]])
        key = lambda a: (a[:, 0] + (1 << 30)) * (1 << 31) + a[:, 1] + (1 << 30)                              # noqa: E731
        a_, b_ = key(e0), key(e1)
        E = np.c_[np.minimum(a_, b_), np.maximum(a_, b_)]
        _, inv, cnt = np.unique(E, axis=0, return_inverse=True, return_counts=True)
        one = (cnt[inv.ravel()] == 1) & (a_ != b_)
        p, q = co[0][one], co[1][one]
        L = np.hypot(*(q - p)[:, :2].T)
        m = np.maximum(np.ceil(L / 1.0), 1).astype(int)       # 1 m pieces: only where the border is
        i = np.repeat(np.arange(len(p)), m)
        j = np.concatenate([np.arange(v) for v in m]) if len(m) else np.zeros(0, int)
        s0 = p[i] + (q - p)[i] * (j / m[i])[:, None]
        s1 = p[i] + (q - p)[i] * ((j + 1) / m[i])[:, None]
        mid = (s0 + s1) / 2
        k = _cells(mid)
        near = _has(meet, k)[0]
        s0, s1, mid, k = s0[near], s1[near], mid[near], k[near]
        low = np.full(len(k), np.inf)
        for dx in (-2, -1, 0, 1, 2):
            for dy in (-2, -1, 0, 1, 2):
                h, w = _has(kl, k + dx * K + dy)
                low = np.where(h, np.minimum(low, zl[w]), low)
        d = np.clip(mid[:, 2] - low, 0.0, deep)
        ok = np.isfinite(low) & (d > 0.03)
        s0, s1, d = s0[ok], s1[ok], d[ok] + 0.15
        g = len(s0)
        if not g:
            continue
        t0, t1 = s0.copy(), s1.copy()
        t0[:, 2] -= d
        t1[:, 2] -= d
        for a, b, c, e in ((s0, s1, t1, t0), (s1, s0, t0, t1)):                  # both sides
            Vs.append(np.stack([a, b, c, e], 1).reshape(-1, 3))
            o = n + 4 * np.arange(g)[:, None]
            Fs.append(np.concatenate([o + [0, 1, 2], o + [0, 2, 3]]))
            n += 4 * g
    if not Vs:
        return None
    V, F = np.concatenate(Vs), np.concatenate(Fs)
    log("seam fill: skirt under %d m of borders" % (len(V) // 8))
    uv = np.c_[(V[:, 0] + V[:, 1]) / 4.0, V[:, 2] / 4.0]
    return dict(name=name, mats=["terrain_grass"], V=V, UV=uv - np.floor(uv.min(0)), F=F)
