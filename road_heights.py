"""
road_heights.py (v103) - how far the real road lies above (or below) the 25 m LiDAR ground model.

The model has one height per 25 m: where a main road crosses a side valley on a bank or a bridge, or runs in a narrow cutting, it shows the valley (or the hill), not
the road (the user, 2026-12-22: road 8 "goes up and down" at Varoslod: 9 false dips of 3-8 m between Kislod and Band). The GPS heights of the Mapillary photos
(CC BY-SA 4.0, cached in cache_*/mly_alt.json) are off by a slowly changing amount per sequence, but their SHAPE follows the road. Several sequences together give
the road over the model; their slow part is taken out, so the model keeps the long hills.

  python road_heights.py          offline, once: cache_shared/road_dz.json  {"ways": {way id: [[x, y, dz], ...]}, ...}   (local metres, all regions alike)
  dz_way(id, P)                   for samples P of an OSM way: metres to add to the ground model (0 where nothing is known), and how sure (0..1)
  dz_line(P)                      the same for a line without ids (the loop road), matched by place and direction
"""
import json
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(HERE, "cache_shared", "road_dz.json")
MAIN = ("motorway", "trunk", "primary", "secondary", "tertiary")
DS = 10.0              # m: grid along a road
_D = None


# ------------------------------------------------------------------------------------------------ in a build
def on():
    import trackcfg as TC
    return bool(TC.T.get("road_heights", TC.T.get("main_roads")))


def _load():
    global _D
    if _D is None:
        _D = {}
        if os.path.exists(FILE):
            _D = {int(k): np.asarray(v, float) for k, v in json.load(open(FILE, encoding="utf-8"))["ways"].items()}
    return _D


def _along(Q, P, reach):
    """height corrections of the poly-line Q (x, y, dz) at the points P within reach of it"""
    P = np.asarray(P, float).reshape(-1, 2)
    out, ok = np.zeros(len(P)), np.zeros(len(P))
    if len(Q) < 2 or not len(P):
        return out, ok
    if (Q[:, :2].min(0) > P.max(0) + reach).any() or (Q[:, :2].max(0) < P.min(0) - reach).any():
        return out, ok
    a, d = Q[:-1, :2], np.diff(Q[:, :2], axis=0)
    l2 = np.maximum((d ** 2).sum(1), 1e-9)
    for k, p in enumerate(P):
        t = np.clip(((p - a) * d).sum(1) / l2, 0, 1)
        e = np.hypot(*(a + d * t[:, None] - p).T)
        j = int(e.argmin())
        if e[j] < reach:
            out[k] = Q[j, 2] * (1 - t[j]) + Q[j + 1, 2] * t[j]
            ok[k] = 1.0 if min(Q[j, 3], Q[j + 1, 3]) > 0.5 else 0.5      # 1: photos measured it, 0.5: a known road, no photos here
    return out, ok


def dz_way(i, P, reach=12.0):
    Q = _load().get(int(i)) if i is not None else None
    if Q is None:
        n = len(np.asarray(P).reshape(-1, 2))
        return np.zeros(n), np.zeros(n)
    return _along(Q, P, reach)


_IX = None


def dz_line(P, reach=9.0, angle=25.0):
    """for a line without way ids: the nearest known road that runs the same way"""
    global _IX
    P = np.asarray(P, float).reshape(-1, 2)
    if _IX is None:
        A, U, Z = [], [], []
        for Q in _load().values():
            d = np.diff(Q[:, :2], axis=0)
            m = 0.5 * (Q[:-1] + Q[1:])
            A.append(m[:, :2]); Z.append(m[:, 2]); U.append(d / np.maximum(np.hypot(*d.T), 1e-9)[:, None])
        _IX = (np.vstack(A), np.vstack(U), np.concatenate(Z)) if A else (np.zeros((0, 2)), np.zeros((0, 2)), np.zeros(0))
    A, U, Z = _IX
    out, ok = np.zeros(len(P)), np.zeros(len(P))
    if not len(A) or len(P) < 2:
        return out, ok
    d = np.gradient(P, axis=0)
    d /= np.maximum(np.hypot(*d.T), 1e-9)[:, None]
    c = 40.0
    key = lambda q: (np.floor(q[:, 0] / c).astype(np.int64) + 50000) * 1000003 + np.floor(q[:, 1] / c).astype(np.int64) + 50000      # noqa: E731
    k = key(A)
    o = np.argsort(k)
    ks = k[o]
    cs = math.cos(math.radians(angle))
    for n, p in enumerate(P):
        w = []
        for a in (-c, 0, c):
            q = np.array([[p[0] + a, p[1] - c], [p[0] + a, p[1]], [p[0] + a, p[1] + c]])
            for kk in key(q):
                lo, hi = np.searchsorted(ks, kk), np.searchsorted(ks, kk, "right")
                if hi > lo:
                    w.append(o[lo:hi])
        if not w:
            continue
        w = np.concatenate(w)
        along = np.abs(((p - A[w]) * U[w]).sum(1))
        side = np.abs((p - A[w])[:, 0] * U[w][:, 1] - (p - A[w])[:, 1] * U[w][:, 0])
        g = (np.abs(U[w] @ d[n]) > cs) & (side < reach) & (along < 0.75 * DS)
        if g.any():
            e = side[g] + along[g]
            out[n] = float((Z[w][g] / (1.0 + e)).sum() / (1.0 / (1.0 + e)).sum())
            ok[n] = 1.0
    return out, ok


# ------------------------------------------------------------------------------------------------ offline
REG = ("ajka", "ajka_ext", "bakony2", "papa", "veszprem", "bal_west", "bal_mid", "bal_fured", "bal_almadi", "links", "south")


def _tables(log=print):
    """all main roads of our OSM copies and all photo heights, in local metres"""
    import sys
    sys.path[:0] = [os.path.join(HERE, "vendor")]
    from pyproj import Transformer
    T = Transformer.from_crs(4326, 32633, always_xy=True)
    W, S = {}, {}
    for k in REG:
        f = os.path.join(HERE, "cache_" + k, "osm_area.json")
        if os.path.exists(f):
            for e in json.load(open(f, encoding="utf-8"))["elements"]:
                t = e.get("tags") or {}
                if e.get("type") == "way" and t.get("highway") in MAIN and e["id"] not in W and e.get("geometry") and t.get("junction") != "roundabout" and t.get("area") != "yes":
                    g = [p for p in e["geometry"] if p]
                    if len(g) > 1:
                        x, y = T.transform([p["lon"] for p in g], [p["lat"] for p in g])
                        W[e["id"]] = (t, np.c_[np.array(x) - 689700.0, np.array(y) - 5220500.0])
        f = os.path.join(HERE, "cache_" + k, "mly_alt.json")
        if os.path.exists(f):
            for lo, la, alt, sq, tm in json.load(open(f, encoding="utf-8")):
                if alt and sq and "~" not in sq:
                    S[(sq, tm)] = (lo, la, alt)
    x, y = T.transform([v[0] for v in S.values()], [v[1] for v in S.values()])
    P = np.c_[np.array(x) - 689700.0, np.array(y) - 5220500.0]
    log("%d main road ways, %d photos" % (len(W), len(P)))
    return W, P, np.array([v[2] for v in S.values()], float), np.array([k[0] for k in S])


def _chains(W):
    """ways strung together through their common end nodes: [[(id, reversed)]]"""
    ends = {}
    for i, (t, P) in W.items():
        for e in (0, -1):
            ends.setdefault((round(P[e][0], 1), round(P[e][1], 1)), []).append((i, e))

    def nxt(i, e):
        t, P = W[i]
        p = P[e]
        u = P[e] - P[1 if e == 0 else -2]
        best = None
        for j, f in ends[(round(p[0], 1), round(p[1], 1))]:
            if j == i:
                continue
            tj, Q = W[j]
            v = Q[1 if f == 0 else -2] - Q[f]
            c = float(u @ v) / max(np.hypot(*u) * np.hypot(*v), 1e-9)
            same = (t.get("ref") and t.get("ref") == tj.get("ref")) or (not t.get("ref") and t.get("name") == tj.get("name"))
            if c > (0.3 if same else 0.8) and (best is None or c + same > best[0]):
                best = (c + bool(same), j, f)
        return best and best[1:]
    left, out = set(W), []
    for i0 in sorted(W, key=lambda i: -len(W[i][1])):
        if i0 not in left:
            continue
        left.discard(i0)
        seq = [(i0, False)]
        for fwd in (True, False):
            i, r = seq[-1] if fwd else seq[0]
            e = (-1 if not r else 0) if fwd else (0 if not r else -1)
            while True:
                n = nxt(i, e)
                if n is None or n[0] not in left:
                    break
                j, f = n
                b = nxt(j, f)                          # (both must take each other)
                if b is None or b[0] != i:
                    break
                left.discard(j)
                if fwd:
                    seq.append((j, f != 0)); i, e = j, (-1 if f == 0 else 0)
                else:
                    seq.insert(0, (j, f == 0)); i, e = j, (-1 if f == 0 else 0)
        out.append(seq)
    return out


def _runq(Y, h, q, least=8):
    """running quantile over +-h bins, nan where too little is known"""
    n = len(Y)
    out = np.full(n, np.nan)
    Yp = np.pad(Y, h, constant_values=np.nan)
    win = np.lib.stride_tricks.sliding_window_view(Yp, 2 * h + 1)
    ok = np.isfinite(win).sum(1) >= least
    if ok.any():
        out[ok] = np.nanquantile(win[ok], q, axis=1)
    return out


def _gauss(y, sig):
    r = int(3 * sig / DS) + 1
    w = np.exp(-0.5 * (np.arange(-r, r + 1) * DS / sig) ** 2)
    k = np.isfinite(y)
    a = np.convolve(np.where(k, y, 0.0), w, "same") if len(y) >= len(w) else np.where(k, y, 0.0)
    b = np.convolve(k.astype(float), w, "same") if len(y) >= len(w) else k.astype(float)
    return a / np.maximum(b, 1e-9)


def _smoother(ground, dz, a, b, n):
    """a real bank or cutting makes the road smoother than the ground model; a wandering receiver (woods) makes it rougher"""
    L = (b - a + 1) * DS
    big = float(np.abs(dz[a:b + 1]).max())
    if n < 3 and L < 120.0:                            # (Tihany, 71122: two photo drives, 90 m, +4 m on a hillside)
        return False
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


def solve(line, ground, P, A, Q, near=12.0):
    """road over ground along a line (points DS apart). -> dz, sure, number of sequences, spread"""
    import sys
    sys.path[:0] = [os.path.join(HERE, "bridges", "v103")]
    from nn import nearest
    n = len(line)
    m = ((P > line.min(0) - near) & (P < line.max(0) + near)).all(1)
    zero = np.zeros(n)
    if not m.any():
        return zero, zero.astype(bool), zero, zero
    P, A, Q = P[m], A[m], Q[m]
    d, i = nearest(line, P, near)
    k = np.isfinite(d)
    P, A, Q, i = P[k], A[k], Q[k], i[k]
    Y = []
    for sq in np.unique(Q):
        j = np.nonzero(Q == sq)[0]
        if len(j) < 10:
            continue
        r = A[j] - ground[i[j]]
        if np.ptp(A[j]) < 0.05 or i[j].max() - i[j].min() < 300 / DS:
            continue
        # one sequence may pass twice: apart, by the order of the photos it is not known here; the median per bin is good enough
        b = np.full(n, np.nan)
        for u in np.unique(i[j]):
            b[u] = np.median(r[i[j] == u])
        g = np.nonzero(np.isfinite(b))[0]
        for a_, b_ in zip(g[:-1], g[1:]):             # photos up to 50 m apart: straight between them
            if 1 < b_ - a_ <= 50 / DS:
                b[a_:b_ + 1] = np.interp(np.arange(a_, b_ + 1), [a_, b_], [b[a_], b[b_]])
        jump = np.nanmedian(np.abs(np.diff(b)))
        if not np.isfinite(jump) or jump > 1.2:       # a receiver that jumps about
            continue
        Y.append(b)
    if len(Y) < 2:
        return zero, zero.astype(bool), zero, zero
    Y = np.array(Y)
    h = int(600 / DS)
    B = np.array([_runq(y, h, 0.4) for y in Y])
    dz = np.zeros(n)
    for it in range(5):
        R = Y - B
        with np.errstate(all="ignore"):
            dz = np.nanmedian(R, axis=0)
        cnt = np.isfinite(R).sum(0)
        dz = np.where(cnt >= 2, dz, 0.0)
        dz0 = np.where(np.abs(dz) > 0.8, dz, 0.0)     # the ground model holds everywhere else: the drift is measured there
        B = np.array([_gauss(_runq(y - dz0, h // 2, 0.5), 120.0) for y in Y])
        B[~np.isfinite(Y)] = np.nan
    R = Y - B
    with np.errstate(all="ignore"):
        dz = np.nanmedian(R, axis=0)
        sp = 1.48 * np.nanmedian(np.abs(R - dz), axis=0)
    cnt = np.isfinite(R).sum(0)
    ok = (cnt >= 2) & (sp < 1.6 + 0.25 * np.abs(np.nan_to_num(dz)))
    dz = np.where(ok, dz, 0.0)
    # only what is clearly more than the noise, as whole humps
    s = _gauss(dz, 12.0)
    e = np.maximum(0.7, 1.3 * np.nan_to_num(sp) / np.sqrt(np.maximum(cnt, 1)))
    out, k = np.zeros(n), 0
    act = np.abs(s) > 0.35
    while k < n:
        if not act[k]:
            k += 1
            continue
        j = k
        while j + 1 < n and act[j + 1] and np.sign(s[j + 1]) == np.sign(s[k]):
            j += 1
        if (np.abs(s[k:j + 1]) > 1.6 * e[k:j + 1]).any() and _smoother(ground, s, k, j, int(np.median(cnt[k:j + 1]))):
            # few drives: not all of it (Tihany, 7117: +3.4 m by three drives, +1.5 m by Street View's altitude)
            out[k:j + 1] = s[k:j + 1] * {2: 0.7, 3: 0.85}.get(int(np.median(cnt[k:j + 1])), 1.0)
        k = j + 1
    return out, ok, cnt, np.nan_to_num(sp)


def main():
    import sys
    sys.path[:0] = [os.path.join(HERE, "bridges", "v102"), os.path.join(HERE, "bridges"), os.path.join(HERE, "vendor")]
    from lidprof import lidar
    W, P, A, Q = _tables()
    A = A - 144.95
    CH = _chains(W)
    CH.sort(key=lambda q: -sum(np.hypot(*np.diff(W[i][1], axis=0).T).sum() for i, r in q))
    ways, rep, km, kmk, kmd = {}, [], 0.0, 0.0, 0.0
    for seq in CH:
        L = np.vstack([W[i][1][::-1] if r else W[i][1] for i, r in seq])
        keep = np.r_[True, np.hypot(*np.diff(L, axis=0).T) > 0.05]
        L = L[keep]
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(L, axis=0).T))]
        if s[-1] < 300:
            continue
        g = np.arange(0, s[-1], DS)
        G = np.c_[np.interp(g, s, L[:, 0]), np.interp(g, s, L[:, 1])]
        try:
            z = lidar(G)
        except IndexError:                             # (outside the county's model)
            continue
        bad = z < -90.0                                # (no data: outside the county; the build uses the radar ground there)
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
        km += s[-1] / 1000; kmk += ok.sum() * DS / 1000; kmd += (np.abs(dz) > 0.5).sum() * DS / 1000
        if not (ok & ~bad).any():
            continue
        known = np.convolve((ok & ~bad).astype(float), np.ones(5) / 5, "same") > 0.5 if len(ok) > 5 else ok & ~bad
        nm = lambda i: W[i][0].get("ref") or W[i][0].get("name") or W[i][0]["highway"]      # noqa: E731
        k = 0
        while k < len(dz):
            if abs(dz[k]) > 0.5:
                j = k
                while j + 1 < len(dz) and abs(dz[j + 1]) > 0.5 and np.sign(dz[j + 1]) == np.sign(dz[k]):
                    j += 1
                q = k + int(np.abs(dz[k:j + 1]).argmax())
                rep.append((float(dz[q]), nm(seq[0][0]), G[q], (j - k + 1) * DS, int(cnt[q]), float(sp[q])))
                k = j
            k += 1
        for i, r in seq:
            R = W[i][1]
            t = np.r_[0, np.cumsum(np.hypot(*np.diff(R, axis=0).T))]
            u = np.linspace(0, t[-1], max(2, int(t[-1] / DS) + 1))
            U = np.c_[np.interp(u, t, R[:, 0]), np.interp(u, t, R[:, 1])]
            # the chain's correction by arc length: nearest grid point of the chain
            j = np.array([int(((G - p) ** 2).sum(1).argmin()) for p in U])
            v = dz[j]
            if np.abs(v).max() > 0.02 or known[j].any():
                ways[i] = np.c_[U, v, known[j]].round(2).tolist()
    with open(FILE + ".tmp", "w") as o_:
        json.dump(dict(ways=ways, src="Mapillary photo GPS heights (c) Mapillary contributors, CC BY-SA 4.0; road_heights.py"), o_)
    os.replace(FILE + ".tmp", FILE)
    print("%.0f km of main roads, %.0f km with 2+ good sequences, %.1f km corrected by > 0.5 m, %d places, %d ways" % (km, kmk, kmd, len(rep), len(ways)))
    rep.sort(key=lambda r: -abs(r[0]))
    with open(os.path.join(HERE, "bridges", "v103", "road_dz.txt"), "w", encoding="utf-8") as f:
        for r in rep:
            f.write("%+5.1f m  %4.0f m long  %-22s (%.0f, %.0f)  %d sequences, spread %.1f\n" % (r[0], r[3], r[1], r[2][0], r[2][1], r[4], r[5]))


if __name__ == "__main__":
    main()
