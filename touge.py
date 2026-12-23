"""
touge.py - the winding forest road of a map as a driver's road (trackcfg "touge"): Ajka's Parkerdo, the Csinger valley
road and its climb to the mining museum. Its real line (OSM) smoothed into flowing bends, an even profile, banked
bends; guardrails where the ground falls away, chevrons, delineators, lines; woods right to the verge with undergrowth;
no kerbs, lamps or footpaths; a start layout of its own with its own AI line.
  mark()    after streets.prepare: flags the ways, smooths their line, sets their width
  bank()    after the last height solve: cross-slope in the bends
  forest()  which ground is wood along it, and where the trees and the undergrowth stand
  dress()   detail pass: rails, boards, posts
  route()   the path of the touge layout
"""
import math

import numpy as np


def cfg():
    import trackcfg as TC
    return TC.T.get("touge") or {}


def _arc(P):
    return np.r_[0.0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]


def mark(S, log=print):
    c = cfg()
    ids = set(c.get("ways") or ())
    if not ids or not S or not S.get("ways"):
        return
    off = np.cumsum([0] + [len(w["P"]) for w in S["ways"]])
    n_m = 0.0
    tw = [n for n, w in enumerate(S["ways"]) if w["id"] in ids and len(w["P"]) >= 2]
    P0 = {n: S["ways"][n]["P"].copy() for n in tw}
    # ends where one way of the road runs on as the next (a bridge is a way of its own): smoothed as one line
    join = {}
    for i, n in enumerate(tw):
        for m in tw[i + 1:]:
            for e in (0, -1):
                for f in (0, -1):
                    if np.hypot(*(P0[n][e] - P0[m][f])) < 1.5:
                        u, v = P0[n][e] - P0[n][1 if e == 0 else -2], P0[m][f] - P0[m][1 if f == 0 else -2]
                        if u @ v < -0.3 * np.hypot(*u) * np.hypot(*v):
                            join[(n, e)] = (m, f)
                            join[(m, f)] = (n, e)
    P = {n: q.copy() for n, q in P0.items()}
    route_ids = set(c.get("route") or ())
    for _ in range(30):                                    # flowing bends (the mapped line is a polyline of short chords)
        Q = {}
        for n in tw:
            q, p = P[n].copy(), P[n]
            q[1:-1] = 0.5 * p[1:-1] + 0.25 * (p[:-2] + p[2:])
            for e in (0, -1):
                if (n, e) in join:
                    m, f = join[(n, e)]
                    q[e] = 0.25 * (p[e] + P[m][f]) + 0.25 * (p[1 if e == 0 else -2] + P[m][1 if f == 0 else -2])
            d = q - P0[n]
            L = np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)
            Q[n] = P0[n] + d * np.minimum(1.0, (0.9 if S["ways"][n]["id"] in route_ids else 2.4) / L)[:, None]
        P = Q
    # bends made bigger on the driver's word (cfg "bends": (x, y, reach m, gain)): the road's swing off the straight
    # line between the points `reach` m before and after the bend grows by `gain`, fading out towards both ends
    for bx, by, R, gain in c.get("bends") or ():
        cc = np.array([bx, by], float)
        pts = [(n, j) for n in tw for j in range(len(P[n])) if np.hypot(*(P[n][j] - cc)) < R]
        if len(pts) < 4:
            continue
        ring = [(n, j) for n, j in pts if np.hypot(*(P[n][j] - cc)) > R - 8.0]
        if len(ring) < 2:
            continue
        RP = np.array([P[n][j] for n, j in ring])
        dd = np.hypot(*(RP[:, None] - RP[None]).transpose(2, 0, 1))
        a, b = np.unravel_index(np.argmax(dd), dd.shape)
        e1, e2 = RP[a], RP[b]
        u = (e2 - e1) / max(np.linalg.norm(e2 - e1), 1e-9)
        nrm = np.array([-u[1], u[0]])
        mx = 0.0
        for n, j in pts:
            p = P[n][j]
            o = float((p - e1) @ nrm)
            t = np.clip(1.0 - np.hypot(*(p - cc)) / R, 0.0, 1.0)
            w = t * t * (3 - 2 * t)
            P[n][j] = p + nrm * o * (gain - 1.0) * w
            mx = max(mx, abs(o * (gain - 1.0) * w))
        log("touge: bend at (%.0f, %.0f) made bigger (x%.1f, moved up to %.1f m)" % (bx, by, gain, mx))
    import trackcfg as TCd0_
    for n in tw:
        w = S["ways"][n]
        w["touge"] = True
        w["town"] = False
        w["w"] = max(w["w"], float((c.get("widths") or {}).get(w["id"], c.get("width", 5.8))) *
                     float(TCd0_.T.get("width_scale", 1.0)))
        w["P"] = P[n]
        S["sx"][off[n]:off[n + 1]], S["sy"][off[n]:off[n + 1]] = P[n][:, 0], P[n][:, 1]
        S["shw"][off[n]:off[n + 1]] = w["w"] / 2
        n_m += float(_arc(P[n])[-1])
    log("touge: %.1f km of forest road (%s)" % (n_m / 1000, c.get("name", "")))


def curvature(P, win=9.0):
    """signed curvature (1/m, + = turning left) along the polyline, over ~win m"""
    L = _arc(P)
    s = np.arange(0.0, L[-1] + 0.5, 1.0)
    C = np.c_[np.interp(s, L, P[:, 0]), np.interp(s, L, P[:, 1])]
    h = np.unwrap(np.arctan2(*np.gradient(C, axis=0).T[::-1]))
    k = np.gradient(h)
    m = int(win)
    ker = np.hanning(2 * m + 1)
    ker /= ker.sum()
    k = np.convolve(np.r_[np.full(m, k[0]), k, np.full(m, k[-1])], ker, mode="valid")
    return np.interp(L, s, k)


def bank(S, log=print):
    """bends banked up to 6 %, eased out at the ends and at other streets"""
    import streets as ST
    if not any(w.get("touge") for w in S["ways"]):
        return
    ST.tables(S)
    off = np.cumsum([0] + [len(w["P"]) for w in S["ways"]])
    sig = np.asarray(S.get("ssig") if S.get("ssig") is not None else np.zeros(len(S["sx"])), float).copy()
    mx = 0.0
    for n, w in enumerate(S["ways"]):
        if not w.get("touge"):
            continue
        P = w["P"]
        L = _arc(P)
        b = -np.clip(curvature(P) * 1.9, -0.06, 0.06)          # height per metre to the left: a left bend falls to the left
        touch = ST._edge_other(S, P, n) < 1.0
        d = np.minimum(L, L[-1] - L)
        if touch.any():
            d = np.minimum(d, np.abs(L[:, None] - L[touch][None]).min(1))
        t = np.clip((d - 6.0) / 16.0, 0.0, 1.0)
        b *= t * t * (3 - 2 * t)
        sig[off[n]:off[n + 1]] = b
        mx = max(mx, float(np.abs(b).max()))
    S["ssig"] = sig
    log("touge: bends banked up to %.1f %%" % (100 * mx))


def _pava(y, w, increasing=True):
    """weighted isotonic regression (pool adjacent violators)"""
    y = np.asarray(y, float)
    if not increasing:
        return -_pava(-y, w, True)
    v, ww, n = [], [], []
    for a, b in zip(y, w):
        v.append(float(a))
        ww.append(float(b))
        n.append(1)
        while len(v) > 1 and v[-2] > v[-1]:
            t = ww[-2] + ww[-1]
            v[-2] = (v[-2] * ww[-2] + v[-1] * ww[-1]) / t
            ww[-2] = t
            n[-2] += n[-1]
            v.pop()
            ww.pop()
            n.pop()
    return np.repeat(v, n)


def _even(s, z, w, up, g):
    """an even profile through (s, z): never turning back (up: rising), smoothed, no stretch steeper than g; points of
    large weight w (where other streets join) kept"""
    o = np.argsort(s, kind="stable")
    s, z, w = s[o], z[o], w[o]
    f = _pava(z, w, up)
    t = np.arange(s[0], s[-1] + 1.0, 1.0)
    F = np.interp(t, s, f)
    k = np.exp(-0.5 * (np.arange(-45, 46) / 15.0) ** 2)
    k /= k.sum()
    Fs = np.convolve(np.r_[np.full(45, F[0]), F, np.full(45, F[-1])], k, mode="valid")
    for _ in range(2):                                     # no steeper than g (along the way up or down)
        for i in range(1, len(Fs)):
            Fs[i] = min(Fs[i], Fs[i - 1] + g) if up else max(Fs[i], Fs[i - 1] - g)
        for i in range(len(Fs) - 2, -1, -1):
            Fs[i] = max(Fs[i], Fs[i + 1] - g) if up else min(Fs[i], Fs[i + 1] + g)
    out = np.empty(len(s))
    out[o] = np.interp(s, t, Fs)
    return out


def grade_pins(S, g=0.10, log=print):
    """heights of the touge's samples: the road climbs (or falls) evenly, as the photos' GPS heights show it does - the
    30 m elevation data, measuring the forest's crowns, made it rise and fall by up to 9 m (Sarcsi-kut: 57 m of
    descents on a road that only climbs) - with no stretch steeper than g; where other streets join, their heights
    stay. The route (cfg "route") as one: rising to its highest point, falling after it. -> (mask, z) for
    streets.solve_heights"""
    import streets as ST
    n = len(S["sx"])
    mask, z = np.zeros(n, bool), np.zeros(n)
    off = np.cumsum([0] + [len(w["P"]) for w in S["ways"]])
    tw = [k for k, w in enumerate(S["ways"]) if w.get("touge") and len(w["P"]) >= 4]
    if not tw:
        return mask, z
    info = {}
    from mathutils import kdtree
    ka = kdtree.KDTree(n)
    for j in range(n):
        ka.insert((float(S["sx"][j]), float(S["sy"][j]), 0.0), j)
    ka.balance()
    route_ids_ = set(cfg().get("route") or ())

    def touch_of(k):
        """samples where a street of another profile joins (the route's own pieces run on as one)"""
        own = {k} | ({j for j in tw if S["ways"][j]["id"] in route_ids_} if S["ways"][k]["id"] in route_ids_ else set())
        P = S["ways"][k]["P"]
        out = np.zeros(len(P), bool)
        for i, p in enumerate(P):
            for _, j, d in ka.find_range((float(p[0]), float(p[1]), 0.0), 9.0):
                if int(S["swid"][j]) not in own and d - float(S["shw"][j]) < 1.5 and not S["scyc"][j]:
                    out[i] = True
                    break
        return out
    for k in tw:
        w = S["ways"][k]
        L = _arc(w["P"])
        touch = touch_of(k)
        info[k] = dict(L=L, z0=np.asarray(w["z"], float), touch=touch)
    worst = 0.0
    R = route(S)
    route_ids = set(cfg().get("route") or ())
    done = set()
    if R is not None:
        from mathutils import kdtree
        Lr = _arc(R)
        kr = kdtree.KDTree(len(R))
        for i, p in enumerate(R):
            kr.insert((float(p[0]), float(p[1]), 0.0), i)
        kr.balance()
        ks = [k for k in tw if S["ways"][k]["id"] in route_ids]
        S_, Z_, W_, idx = [], [], [], []
        for k in ks:
            P = S["ways"][k]["P"]
            sr = np.array([Lr[kr.find((float(a), float(b), 0.0))[1]] for a, b in P])
            S_.append(sr)
            Z_.append(info[k]["z0"])
            W_.append(np.where(info[k]["touch"], 50.0, 1.0))
            idx.append((k, len(sr)))
        if ks:
            S_, Z_, W_ = np.concatenate(S_), np.concatenate(Z_), np.concatenate(W_)
            o = np.argsort(S_)
            zs = np.convolve(np.r_[np.full(25, Z_[o][0]), Z_[o], np.full(25, Z_[o][-1])], np.ones(51) / 51, mode="valid")
            top = S_[o][int(np.argmax(zs))]
            out = np.empty(len(S_))
            up = S_ <= top
            if up.sum() > 3:
                out[up] = _even(S_[up], Z_[up], W_[up], True, g)
            if (~up).sum() > 3:
                out[~up] = _even(S_[~up], Z_[~up], W_[~up], False, g)
            elif (~up).any():
                out[~up] = Z_[~up]
            c0 = 0
            for k, m in idx:
                info[k]["zz"] = out[c0:c0 + m]
                c0 += m
                done.add(k)
            log("touge: route profile even - rising for %.1f km to %.0f m, then falling" % (top / 1000, float(out.max())))
    for k in tw:
        if k in done:
            continue
        L, z0, touch = info[k]["L"], info[k]["z0"], info[k]["touch"]
        up = z0[-5:].mean() >= z0[:5].mean()
        info[k]["zz"] = _even(L, z0, np.where(touch, 50.0, 1.0), up, g) if abs(z0[-1] - z0[0]) > 1.0 else             np.convolve(np.r_[np.full(10, z0[0]), z0, np.full(10, z0[-1])], np.ones(21) / 21, mode="valid")
    for k in tw:
        L, z0, touch, zz = info[k]["L"], info[k]["z0"], info[k]["touch"], info[k]["zz"]
        for q in np.nonzero(touch)[0]:                 # where another street joins, its height is given
            d = np.abs(L - L[q])
            d = d - 0.6 * 9.0 * (1.0 - np.exp(-d / 9.0))
            zz = np.clip(zz, z0[q] - g * d, z0[q] + g * d)
        zz = np.where(touch, z0, zz)
        worst = max(worst, float(np.abs(zz - z0).max()))
        i = np.arange(off[k], off[k + 1])
        keep = ~touch
        mask[i[keep]] = True
        z[i[keep]] = zz[keep]
    if mask.any():
        log("touge: even profiles, gradient up to %.0f %% (moved up to %.1f m from the elevation data)" % (100 * g, worst))
    return mask, z


def level_zones(S, mask, z, log=print):
    """the junctions that are level with straight roads leaving them (cfg "level": (x, y, reach m)): every street
    there runs straight - one even grade - from the junction's height to its own height reach m out (measured along
    it, on through the ways that continue it), then eases into its profile over 60 m. The foot of the touge: Bartok
    Bela utca, Jokai ut and the Csinger road meet on the flat, and the 30 m elevation data made two big humps there
    (Jokai ut climbed 4 m in the first 60 m and stood level after it; Bartok Bela utca rose 1 m and fell 9 m).
    -> (mask, z) for streets.solve_heights, with these samples pinned"""
    zones = cfg().get("level") or ()
    if not zones:
        return mask, z
    ways = S["ways"]
    off = np.cumsum([0] + [len(w["P"]) for w in ways])
    zb = np.where(mask, z, np.concatenate([np.asarray(w["z"], float) for w in ways]))
    mask, z = mask.copy(), z.copy()
    skip = ("cycleway", "footway", "path", "pedestrian", "steps", "service")
    ok = np.array([len(w["P"]) >= 2 and w["cls"] not in skip for w in ways], bool)
    E0 = np.array([w["P"][0] for w in ways], float)
    E1 = np.array([w["P"][-1] for w in ways], float)
    BL = 60.0
    for cx, cy, R in zones:
        c = np.array([cx, cy], float)
        near = [k for k in np.nonzero(ok)[0] if np.hypot(*(ways[k]["P"] - c).T).min() < 12.0]
        if not near:
            continue
        js = []
        for k in near:
            js += list(off[k] + np.nonzero(np.hypot(*(ways[k]["P"] - c).T) < 8.0)[0])
        zj = float(np.mean(zb[js])) if js else float(np.mean([zb[off[k] + int(np.argmin(np.hypot(*(ways[k]["P"] - c).T)))] for k in near]))
        legs = []
        for k in near:
            P = np.asarray(ways[k]["P"], float)
            L = _arc(P)
            j0 = int(np.argmin(np.hypot(*(P - c).T)))
            for sg in (1, -1):
                idx = np.arange(j0, len(P)) if sg > 0 else np.arange(j0, -1, -1)
                if len(idx) < 2:
                    continue
                d = np.abs(L[idx] - L[j0])
                leg_i, leg_d = list(off[k] + idx), list(d)
                used = set(near)
                end, dir_, dd = P[idx[-1]], P[idx[-1]] - P[idx[-2]], float(d[-1])
                for _ in range(6):                               # on through the ways that continue the street
                    if dd >= R + BL:
                        break
                    dir_ = dir_ / max(np.linalg.norm(dir_), 1e-9)
                    best, bs = None, 0.7
                    for m in np.nonzero(ok & ((np.hypot(*(E0 - end).T) < 2.5) | (np.hypot(*(E1 - end).T) < 2.5)))[0]:
                        if m in used:
                            continue
                        Pm = np.asarray(ways[m]["P"], float)
                        rev = np.hypot(*(Pm[-1] - end)) < np.hypot(*(Pm[0] - end))
                        Q = Pm[::-1] if rev else Pm
                        dm = Q[min(2, len(Q) - 1)] - Q[0]
                        dm = dm / max(np.linalg.norm(dm), 1e-9)
                        if dm @ dir_ > bs:
                            best, bs, bm, brev = Q, float(dm @ dir_), m, rev
                    if best is None:
                        break
                    used.add(bm)
                    Lm = _arc(best)
                    ii = np.arange(len(best))[::-1] if brev else np.arange(len(best))
                    leg_i += list(off[bm] + ii)
                    leg_d += list(dd + Lm)
                    end, dir_, dd = best[-1], best[-1] - best[-2], dd + float(Lm[-1])
                legs.append((np.array(leg_i), np.array(leg_d)))
        n = 0
        for li, ld in legs:
            if ld.max() < 30.0:
                continue
            Rl = min(R, float(ld.max()))
            band = np.abs(ld - Rl) < 15.0
            ze = float(np.mean(zb[li[band]])) if band.any() else float(zb[li[np.argmax(ld)]])
            line = zj + (ze - zj) * ld / Rl
            t = np.clip((ld - Rl) / BL, 0, 1)
            t = t * t * (3 - 2 * t)
            zz = line * (1 - t) + zb[li] * t
            sel = ld <= Rl + BL
            mask[li[sel]] = True
            z[li[sel]] = zz[sel]
            n += 1
            log("touge: level zone (%.0f, %.0f): a street leg straight from %.1f m to %.1f m over %.0f m (%.1f %%)" % (
                cx, cy, zj, ze, Rl, 100 * (ze - zj) / Rl))
    return mask, z


def samples(S):
    P = [w["P"] for w in S["ways"] if w.get("touge")]
    h = [np.full(len(w["P"]), w["w"] / 2) for w in S["ways"] if w.get("touge")]
    return (np.vstack(P), np.concatenate(h)) if P else (np.zeros((0, 2)), np.zeros(0))


def kd(S):
    if "_touge_kd" in S:
        return S["_touge_kd"]
    from mathutils import kdtree
    P, h = samples(S)
    if not len(P):
        S["_touge_kd"] = (None, None)
        return S["_touge_kd"]
    t = kdtree.KDTree(len(P))
    for i, p in enumerate(P):
        t.insert((float(p[0]), float(p[1]), 0.0), i)
    t.balance()
    S["_touge_kd"] = (t, h)
    return S["_touge_kd"]


def edge_dist(S, Q, far=400.0):
    """distance of points from the touge road's edge (far where there is none)"""
    t, h = kd(S)
    Q = np.asarray(Q, float).reshape(-1, 2)
    if t is None or not len(Q):
        return np.full(len(Q), far)
    P, _ = samples(S)
    lo, hi = P.min(0) - far, P.max(0) + far
    out = np.full(len(Q), far)
    for q in np.nonzero(((Q > lo) & (Q < hi)).all(1))[0]:
        _, i, d = t.find((float(Q[q, 0]), float(Q[q, 1]), 0.0))
        out[q] = min(far, d - h[i])
    return out


# (from, to) m from the road's edge, tree spacing, band index in build_track.TREE_BANDS (0 = collidable trunk)
BANDS = ((2.2, 7.5, 3.6, 0), (7.5, 34.0, 5.0, 1), (34.0, 120.0, 9.5, 1), (120.0, 210.0, 17.0, 2))


def clearings():
    return [tuple(c) for c in (cfg().get("clearings") or ())]


def in_clearing(Q, margin=0.0):
    Q = np.asarray(Q, float).reshape(-1, 2)
    m = np.zeros(len(Q), bool)
    for x, y, r in clearings():
        m |= np.hypot(Q[:, 0] - x, Q[:, 1] - y) < r + margin
    return m


def wood(S, Q, tcd, fmin=1.1):
    """which of the points Q along the touge are wood: where the 10 m tree cover says so (or right beside the road, where
    the road's own gap in the canopy hides it), off every street"""
    import roadnet as NET
    d = edge_dist(S, Q)
    m = (d > 1.1) & (d < 215.0)
    k = np.nonzero(m)[0]
    if not len(k):
        return m
    f = NET.field_at(S, Q[k])
    cover = np.asarray(tcd(Q[k]), float)
    # a pixel beside the road is half road: the cover 15 m further out counts as well
    m[k] = (f > fmin) & ((cover >= 25.0) | (d[k] < 14.0)) & ~in_clearing(Q[k])
    far = k[(cover < 25.0) & (d[k] < 14.0)]
    if len(far):
        t, _ = kd(S)
        P, _ = samples(S)
        near_i = np.array([t.find((float(a), float(b), 0.0))[1] for a, b in Q[far]])
        v = Q[far] - P[near_i]
        v /= np.maximum(np.hypot(v[:, 0], v[:, 1]), 1e-6)[:, None]
        m[far] &= np.maximum(tcd(Q[far] + v * 12.0), tcd(Q[far] + v * 22.0)) >= 25.0
    return m


def tree_candidates(S, rng):
    """candidate tree positions along the touge (x, y, band index)"""
    P, _ = samples(S)
    if not len(P):
        return np.zeros((0, 2)), np.zeros(0, int)
    Xs, Bs = [], []
    for d0, d1, cell, b in BANDS:
        r = d1 + 4.0
        lo, hi = P.min(0) - r, P.max(0) + r
        gx, gy = np.meshgrid(np.arange(lo[0], hi[0], cell), np.arange(lo[1], hi[1], cell))
        Q = np.c_[gx.ravel(), gy.ravel()] + rng.uniform(-0.5, 0.5, (gx.size, 2)) * cell * 0.9
        # coarse prefilter: cells near the road
        key = set(map(tuple, np.unique(np.floor(P / 40.0).astype(int), axis=0).tolist()))
        m = int(math.ceil(r / 40.0))
        near = {(a + i, c + j) for a, c in key for i in range(-m, m + 1) for j in range(-m, m + 1)}
        kq = np.floor(Q / 40.0).astype(int)
        Q = Q[np.fromiter(((a, c) in near for a, c in kq.tolist()), bool, len(kq))]
        d = edge_dist(S, Q)
        ok = (d >= d0) & (d < d1) & ~in_clearing(Q, 4.0)
        Xs.append(Q[ok])
        Bs.append(np.full(int(ok.sum()), b))
    return np.vstack(Xs), np.concatenate(Bs)


def undergrowth(S, tcd, rng, sprites=None):
    """(x, y, scale, sprite) ferns, nettles, shrubs and tall grass along the verge and between the first trees, young
    trees under the old ones; nothing reaches over the road's edge"""
    P, _ = samples(S)
    if not len(P):
        return []
    out = []

    def plant(q, dist, choice, probs, h0, h1):
        """a plant h0-h1 times its own size (shrubs and young trees: h0-h1 m tall), made smaller where it would lean out"""
        k_ = str(rng.choice(choice, p=probs))
        sp = (sprites or {}).get(k_)
        if sp is None:
            return
        tall = float(sp["height"]) + float(sp["zmin"])
        sc = rng.uniform(h0, h1) / (tall if tall > 5.0 else 1.0)
        half = 0.5 * float(sp["width"]) * (0.85 if k_.startswith("shrub") else 0.5 if tall > 5.0 else 0.9)
        room = dist - 0.25
        if half * sc > room:
            sc2 = room / half
            if sc2 < 0.45 * sc:
                return
            sc = sc2
        out.append((float(q[0]), float(q[1]), float(sc), k_))

    for reach, cell, kind in ((22.0, 1.9, "floor"), (42.0, 8.0, "young")):
        lo, hi = P.min(0) - reach, P.max(0) + reach
        gx, gy = np.meshgrid(np.arange(lo[0], hi[0], cell), np.arange(lo[1], hi[1], cell))
        Q = np.c_[gx.ravel(), gy.ravel()] + rng.uniform(-0.5, 0.5, (gx.size, 2)) * cell
        key = set(map(tuple, np.unique(np.floor(P / 20.0).astype(int), axis=0).tolist()))
        m = int(math.ceil(reach / 20.0))
        near = {(a + i, c + j) for a, c in key for i in range(-m, m + 1) for j in range(-m, m + 1)}
        kq = np.floor(Q / 20.0).astype(int)
        Q = Q[np.fromiter(((a, c) in near for a, c in kq.tolist()), bool, len(kq))]
        d = edge_dist(S, Q)
        if kind == "floor":
            p = np.where(d < 1.2, 0.0, np.where(d < 4.0, 0.45, np.where(d < 10.0, 0.22, np.where(d < 18.0, 0.08, 0.0))))
        else:
            p = np.where((d > 5.0) & (d < 40.0), 0.55, 0.0)
        k = np.nonzero(rng.random(len(Q)) < p)[0]
        k = k[wood(S, Q[k], tcd)]
        for q in k:
            if d[q] < 4.0 and rng.random() < 0.35 and kind == "floor":           # bushes right at the verge (Mapillary 2019)
                plant(Q[q], d[q], ["bush_a", "shrub_c", "bush_b"], [.5, .3, .2], 1.2, 2.4)
                continue
            if kind == "young":                            # young hornbeams and beeches, 3-8 m
                plant(Q[q], d[q], ["bkhorn_a", "bkhorn_a2", "bkbeech_a"], [.45, .35, .20], 2.8, 7.5)
            elif d[q] < 2.6:
                plant(Q[q], d[q], ["tallgrass_a", "fern_a", "nettle_a"], [.46, .30, .24], 0.5, 0.85)
            elif d[q] < 4.5:
                plant(Q[q], d[q], ["tallgrass_a", "fern_a", "nettle_a", "bush_a"], [.25, .40, .25, .10], 0.6, 1.0)
            elif rng.random() < 0.45:
                plant(Q[q], d[q], ["shrub_a", "shrub_b", "shrub_c"], [.34, .33, .33], 1.3, 3.0)
            else:
                plant(Q[q], d[q], ["fern_a", "nettle_a", "bush_a", "bush_b"], [.45, .25, .15, .15], 0.7, 1.15)
    return out


def low_crown(sprite_dir, sprites, z=4.8, log=print):
    """{sprite: (heights, half widths)} of the crowns read from the sprites' alpha: how far out from the trunk the leaves
    reach below each height (m at scale 1, before any squeeze)"""
    import os
    from PIL import Image
    out = {}
    for k, m in sprites.items():
        p = os.path.join(sprite_dir, k + ".png")
        if not os.path.exists(p):
            continue
        A = np.asarray(Image.open(p).convert("RGBA"))[..., 3] > 127
        H, W = A.shape
        v = int(m.get("views", 3))
        vw = W // v
        c = np.abs((np.arange(vw) + 0.5) / vw - 0.5) * float(m["width"])
        zs = np.arange(0.5, float(m["height"]) + 0.5, 0.5)
        hw = np.zeros(len(zs))
        for i, zz in enumerate(zs):
            r1 = int(np.clip(H - (zz - 0.5 - m["zmin"]) / m["height"] * H, 0, H))
            r0 = int(np.clip(H - (zz - m["zmin"]) / m["height"] * H, 0, H))
            if r1 <= r0:
                continue
            for q in range(v):
                col = A[r0:r1, q * vw:(q + 1) * vw].mean(0) > 0.04
                if col.any():
                    hw[i] = max(hw[i], float(c[col].max()))
        out[k] = (zs - max(0.0, bottom_gap(A, m) - 0.1), np.maximum.accumulate(hw))      # (planted on its trunk's foot)
    return out


def bottom_gap(A, m):
    """empty part under the sprite's trunk (m at scale 1): the tree has to be planted that much lower or it floats"""
    rows = np.nonzero(A.any(1))[0]
    return float((A.shape[0] - 1 - rows.max()) / A.shape[0] * float(m["height"])) if len(rows) else 0.0


def gaps(sprite_dir, sprites):
    import os
    from PIL import Image
    out = {}
    for k, m in sprites.items():
        p = os.path.join(sprite_dir, k + ".png")
        if os.path.exists(p) and float(m["height"]) > 5.0:
            out[k] = bottom_gap(np.asarray(Image.open(p).convert("RGBA"))[..., 3] > 127, m)
    return out


def low_half(profile, sc, z=4.8):
    """half width of the crown below z m over the ground, at tree scale sc (no squeeze)"""
    zs, hw = profile
    return float(np.interp(z / max(sc, 1e-6), zs, hw)) * sc


def route(S, log=print):
    """centre line of the touge layout (n, 2): the ways of cfg()["route"] one after the other, cut where one leaves the
    other, the corner between them rounded"""
    c = cfg()
    by = {w["id"]: w["P"] for w in S["ways"]}
    P = None
    for wid in c.get("route") or ():
        Q = by.get(wid)
        if Q is None:
            return None
        if P is None:
            P = Q if np.hypot(*(Q[0] - np.asarray(c["start"]))) < np.hypot(*(Q[-1] - np.asarray(c["start"]))) else Q[::-1]
            continue
        e0, e1 = [int(np.argmin(np.hypot(*(P - q).T))) for q in (Q[0], Q[-1])]
        d0, d1 = np.hypot(*(P[e0] - Q[0])), np.hypot(*(P[e1] - Q[-1]))
        if d0 <= d1:
            P = np.vstack([P[:max(e0, 2)], Q[1:]])
        else:
            P = np.vstack([P[:max(e1, 2)], Q[::-1][1:]])
    if P is None:
        return None
    L = _arc(P)
    s = np.arange(0.0, L[-1], 1.0)
    C = np.c_[np.interp(s, L, P[:, 0]), np.interp(s, L, P[:, 1])]
    ker = np.hanning(17)
    ker /= ker.sum()
    for a in (0, 1):
        C[:, a] = np.convolve(np.r_[np.full(8, C[0, a]), C[:, a], np.full(8, C[-1, a])], ker, mode="valid")
    return C


def dress(B, S):
    """guardrails where the ground falls away, chevrons and warning boards at the bends, delineators"""
    import streets as ST
    import roadnet as NET
    g = B.g
    n_rail = n_chev = n_del = 0
    import trackcfg as TCd_
    dr_ = TCd_.T.get("touge", {}).get("dress", {}) or {}
    for n, w in enumerate(S["ways"]):
        if not w.get("touge") or len(w["P"]) < 6:
            continue
        gravel_ = bool(w.get("gravel"))
        P = w["P"]
        L = _arc(P)
        s = np.arange(0.0, L[-1], 2.0)
        C = np.c_[np.interp(s, L, P[:, 0]), np.interp(s, L, P[:, 1])]
        _, nrm = ST._frame(C)
        tg = np.c_[nrm[:, 1], -nrm[:, 0]]
        k = np.interp(s, L, curvature(P))
        half = w["w"] / 2
        zc = NET.height(B, S, C)
        for sd in (1.0, -1.0):
            free = np.array([NET.field_at(S, (C + nrm * sd * (half + o)).reshape(-1, 2)) for o in (0.7, 1.6)]).min(0) > 0.45
            zg = np.array([[B.ground(*(q + m * sd * (half + o))) for o in (1.2, 4.0, 7.0)] for q, m in zip(C, nrm)])
            drop = np.maximum((zg[:, 0] - zg[:, 1]), (zg[:, 0] - zg[:, 2]) * 0.8)
            outer = (k * sd < -1 / 90.0)                           # outside of a bend (left bend: the right side)
            want = free & ((drop > 1.5) | (outer & (drop > 0.5) & (np.abs(k) > 1 / 45.0)))
            # runs: gaps under 10 m closed, pieces under 14 m dropped, 4 m longer at either end
            want = np.convolve(want, np.ones(5), mode="same") > 0
            want = ~(np.convolve(~want, np.ones(5), mode="same") > 0) | want
            want &= free
            i = 0
            rail = np.zeros(len(s), bool)
            while i < len(s):
                if not want[i]:
                    i += 1
                    continue
                j = i
                while j + 1 < len(s) and want[j + 1]:
                    j += 1
                if (j - i) * 2.0 >= 14.0:
                    rail[i:j + 1] = True
                    n_rail += _rail(B, S, C[i:j + 1] + nrm[i:j + 1] * sd * (half + 0.75), nrm[i:j + 1] * sd)
                i = j + 1
            # delineators every 24 m where there is no rail (the real forest roads have none: the driver's survey
            # v82 - only the asphalt touge roads, and not at all when trackcfg touge.dress.delineators is False)
            for q in range(6, len(s) - 4, 12):
                if rail[q] or not free[q] or gravel_ or not dr_.get("delineators", True):
                    continue
                p = C[q] + nrm[q] * sd * (half + 0.9)
                if hasattr(B, "over_road") and B.over_road(float(p[0]), float(p[1])):
                    continue
                g.box("det_delineator", (p[0], p[1], B.ground(*p) - 0.1), (0.06, 0.12, 1.1), yaw=math.atan2(tg[q, 1], tg[q, 0]), uv_full=True)
                n_del += 1
        # chevrons along the outside of every bend tighter than 48 m (not on the gravel forest roads: the survey v82)
        i = 0
        while i < len(s):
            if gravel_ or not dr_.get("chevrons", True) or abs(k[i]) < 1 / 48.0:
                i += 1
                continue
            j = i
            while j + 1 < len(s) and abs(k[j + 1]) >= 1 / 60.0 and np.sign(k[j + 1]) == np.sign(k[i]):
                j += 1
            if (j - i) * 2.0 >= 8.0:
                turn = float(np.sign(k[i]))
                for q in np.unique(np.linspace(i, j, max(3, int((j - i) * 2.0 / 8.0) + 1)).astype(int)):
                    p = C[q] - nrm[q] * turn * (half + 1.35)
                    if NET.field_at(S, p[None])[0] < 0.5:
                        continue
                    _board(B, p, tg[q], "det_chevron_l" if turn > 0 else "det_chevron_r", "det_chevron_r" if turn > 0 else "det_chevron_l", 0.62, 0.55)
                    n_chev += 1
                for q, dr in ((i - 35, 1), (j + 35, -1)):              # warning sign before the bend, both directions
                    if 0 <= q < len(s):
                        rs = C[q] - nrm[q] * dr * (half + 1.5)
                        if NET.field_at(S, rs[None])[0] > 0.5:
                            left = (turn > 0) == (dr > 0)
                            _board(B, rs, tg[q] * dr, "det_warn_curve_%s" % ("l" if left else "r"), "det_signback", 0.75, 1.7)
            i = j + 1
    B.notes["touge_guardrail_m"] = int(n_rail)
    B.notes["touge_chevrons"] = n_chev
    B.notes["touge_delineators"] = n_del


def _rail(B, S, P, out, z=None):
    """W-beam along P, the road on the side opposite to `out`; collidable"""
    g = B.g
    import mainroads as MR_
    if MR_.on() and S is not None and S.get("net") is not None and len(P) > 1:
        # v102: open where another street's asphalt joins (its end stood 1-8 m into the lane of a side or slip road)
        import roadnet as NET_
        P, out = np.asarray(P, float), np.asarray(out, float)
        bad = np.asarray(NET_.field_at(S, P)) < 0.12
        if bad.any():
            bad |= np.r_[bad[1:], False] | np.r_[False, bad[:-1]]
            n_, k_ = 0.0, 0
            while k_ < len(P):
                if bad[k_]:
                    k_ += 1
                    continue
                j_ = k_
                while j_ + 1 < len(P) and not bad[j_ + 1]:
                    j_ += 1
                if j_ - k_ >= 3:
                    n_ += _rail_run(B, P[k_:j_ + 1], out[k_:j_ + 1], None if z is None else np.asarray(z)[k_:j_ + 1])
                k_ = j_ + 1
            B.notes["rails_opened_at_side_roads"] = B.notes.get("rails_opened_at_side_roads", 0) + 1
            return n_
    return _rail_run(B, P, out, z)


def _rail_run(B, P, out, z=None):
    g = B.g
    if getattr(B, "rails_put", None) is not None:          # (rails.py: nothing twice at one place)
        B.rails_put.append(np.asarray(P, float))
    if z is None:                                          # (z: the road's own heights)
        z = np.array([max(B.ground(*p), B.ground(*(p - o * 0.4))) for p, o in zip(P, out)])
    ker = np.array([.25, .5, .25])
    zs = np.convolve(np.r_[z[0], z, z[-1]], ker, mode="valid")
    prof = ((0.00, 0.45), (-0.07, 0.53), (0.0, 0.60), (-0.07, 0.68), (0.0, 0.76))
    V, F, U = [], [], []
    L = _arc(P)
    m = len(prof)
    for q in range(len(P)):
        for o, h in prof:
            p = P[q] + out[q] * o
            V.append((p[0], p[1], zs[q] + h))
            U.append((L[q] / 1.0, (h - 0.45) / 0.31))
    for q in range(len(P) - 1):
        for c in range(m - 1):
            a = q * m + c
            f = (a, a + m, a + m + 1, a + 1)
            F += [(f[0], f[1], f[2]), (f[0], f[2], f[3]), (f[0], f[2], f[1]), (f[0], f[3], f[2])]
    g.add("det_metal", V, F, U, "phys")
    for q in range(0, len(P), 1):
        g.box("det_metal", (P[q][0] + out[q][0] * 0.10, P[q][1] + out[q][1] * 0.10, zs[q] - 0.3), (0.06, 0.10, 1.03),
              yaw=math.atan2(out[q][1], out[q][0]), uv_full=True)
    return float(L[-1])


def _board(B, p, t, front, back, size, z0):
    """a board square to the road at p, seen by drivers coming along +t (front) and from the other side (back)"""
    g = B.g
    n = np.array([-t[1], t[0]])
    zg = B.ground(*p)
    a, b = p - n * size / 2, p + n * size / 2
    o = t * 0.012
    z1, z2 = zg + z0, zg + z0 + size
    # facing a driver who comes along +t: his right is -n
    g.quad(front, (b[0] - o[0], b[1] - o[1], z1), (a[0] - o[0], a[1] - o[1], z1), (a[0] - o[0], a[1] - o[1], z2), (b[0] - o[0], b[1] - o[1], z2))
    g.quad(back, (a[0] + o[0], a[1] + o[1], z1), (b[0] + o[0], b[1] + o[1], z1), (b[0] + o[0], b[1] + o[1], z2), (a[0] + o[0], a[1] + o[1], z2))
    g.box("det_metal", (p[0], p[1], zg - 0.2), (0.06, 0.06, z0 + size * 0.5 + 0.2), uv_full=True)
