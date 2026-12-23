"""
mainroads.py (v102) - main roads built like main roads. Used where trackcfg has main_roads=True (Veszprem).

  heights(S, zfun, ...)   one long, engineered height line per main road (the user, v101: a 9 m drop beside the viaduct by the theatre, a hump in the
                          road 8 / 77 junction). The LiDAR ground comes in 25 m squares: a street on a narrow bank over a side valley, or on a bridge's
                          approach, has the valley's bottom under it there. Such dips (deep and short, both sides steeper than a main road ever is) are
                          left out and bridged; the rest is smoothed over the WHOLE road, not piece by piece between two OSM nodes.
  sections(ways)          lanes: a two-way piece without a lane count is as wide as its neighbours of the same road
  flares(S)               where the number of lanes changes the wider cross-section keeps its full width and the narrower one opens over a proper
                          taper (1:20) - it was the wide one, pinched over 14 m
  extra_lanes(ways)       turning / merging lanes beside a dual carriageway: a lane of its own at the edge, 60 m ramps
"""
import math
import os

import numpy as np

import trackcfg as TC

MAIN = ("motorway", "trunk", "primary", "secondary", "tertiary")
RANK = {"motorway": 5, "trunk": 5, "primary": 4, "secondary": 3, "tertiary": 2}
CHORD = 140.0          # m: a dip shorter than this between two banks ...
SIDE = 0.06            # ... whose sides are steeper than this is no road
SMOOTH_M = {4: 45.0, 5: 45.0, 3: 30.0, 2: 24.0}
TAPER_PER_M = 20.0     # m of taper for every metre the carriageway's half gets wider


def on():
    return bool(TC.T.get("main_roads"))


def _arc(P):
    return np.r_[0.0, np.cumsum(np.hypot(*np.diff(np.asarray(P, float), axis=0).T))]


def chains(S, ok):
    """the ways n with ok(n) strung together where one runs on as the next: [[(way, reversed), ...], ...]"""
    ways = S["ways"]
    nb = {}
    for n1, e1, n2, e2 in S.get("cont", ()):
        if ok(n1) and ok(n2) and n1 != n2:
            a = ways[n1]["P"][1] - ways[n1]["P"][0] if e1 == 0 else ways[n1]["P"][-2] - ways[n1]["P"][-1]
            b = ways[n2]["P"][1] - ways[n2]["P"][0] if e2 == 0 else ways[n2]["P"][-2] - ways[n2]["P"][-1]
            c = -float(np.dot(a, b)) / max(np.hypot(*a) * np.hypot(*b), 1e-9)
            c += 0.5 * (ways[n1].get("ref") == ways[n2].get("ref") and bool(ways[n1].get("ref"))) + 0.25 * (ways[n1]["cls"] == ways[n2]["cls"])
            nb.setdefault((n1, e1), []).append((c, n2, e2))
    # over a deck of its own (bridges_auto cut it out of the way): from the piece before it to the piece behind it
    for d in S.get("decks") or ():
        D = np.asarray(d["P"], float)
        ends = []
        for p, u in ((D[0], D[0] - D[-1]), (D[-1], D[-1] - D[0])):
            u = u / max(float(np.hypot(*u)), 1e-9)
            best = None
            for n in range(len(ways)):
                if not ok(n):
                    continue
                for e in (0, 1):
                    q = ways[n]["P"][0 if e == 0 else -1]
                    if abs(q[0] - p[0]) + abs(q[1] - p[1]) > 4.0:
                        continue
                    v = (ways[n]["P"][1] if e == 0 else ways[n]["P"][-2]) - q
                    c = float(v @ u) / max(float(np.hypot(*v)), 1e-9)
                    if c > 0.6 and (best is None or c > best[0]):
                        best = (c, n, e)
            ends.append(best)
        if None not in ends and ends[0][1] != ends[1][1]:
            nb.setdefault((ends[0][1], ends[0][2]), []).append((3.0, ends[1][1], ends[1][2]))
    link, used = {}, set()
    for c, n1, e1, n2, e2 in sorted(((c, n1, e1, n2, e2) for (n1, e1), L in nb.items() for c, n2, e2 in L), reverse=True):
        if (n1, e1) in link or (n2, e2) in link:
            continue
        link[(n1, e1)], link[(n2, e2)] = (n2, e2), (n1, e1)
    out = []
    starts = [(n, e) for n in range(len(ways)) if ok(n) for e in (0, 1) if (n, e) not in link] + [(n, 0) for n in range(len(ways)) if ok(n)]
    for n, e in starts:
        if n in used:
            continue
        seq = []
        while n not in used:
            used.add(n)
            seq.append((n, e == 1))
            q = link.get((n, 1 - e))
            if q is None:
                break
            n, e = q
        out.append(seq)
    return out


def _dips(s, d, bad, keepout, SIDE=SIDE):
    """samples in a dip that no main road has: under the chord between two points of the line at most CHORD apart (bridged pieces do not
    count), with both sides steeper than SIDE. -> (mask, the chord's height)"""
    n = len(s)
    good = ~bad
    # the length without what is a bridge anyway
    ds = np.diff(s, prepend=s[0])
    t = np.cumsum(np.where(bad, 0.0, ds))
    top = np.full(n, -1e9)
    g = np.nonzero(good)[0]
    for i in g:
        j = g[(g > i + 1) & (t[g] - t[i] <= CHORD)]
        if not len(j):
            continue
        # per far end: the chord over everything between
        for q in j[:: max(1, len(j) // 25)]:
            k = np.arange(i, q + 1)
            c = d[i] + (d[q] - d[i]) * (s[k] - s[i]) / max(s[q] - s[i], 1e-6)
            top[k] = np.maximum(top[k], c)
    top = np.maximum(top, np.where(good, d, -1e9))
    dep = np.where(top > -1e8, top - d, 0.0)
    hit = np.zeros(n, bool)
    k = 0
    m = dep > 0.35
    while k < n:
        if not m[k]:
            k += 1
            continue
        e = k
        while e + 1 < n and m[e + 1]:
            e += 1
        q = k + int(np.argmax(dep[k:e + 1]))
        a, b = max(k - 1, 0), min(e + 1, n - 1)
        depth = float(dep[q])
        la, lb = max(s[q] - s[a], 3.0), max(s[b] - s[q], 3.0)
        if depth > 0.8 and depth / la > SIDE / 2 and depth / lb > SIDE / 2 and (depth / la > SIDE or depth / lb > SIDE) and not keepout[k:e + 1].any():
            hit[k:e + 1] = True
        k = e + 1
    return hit, np.where(top > -1e8, top, d)


def _twins(ways, off, z, fixed, log=print):
    """v103: the two directions of a street mapped as two one-way lines close together are ONE surface: they get one height (Balatonfured, road 71:
    half a metre of step down the middle of the asphalt). dual.py's corridors have theirs already"""
    N = [n for n, w in enumerate(ways) if w.get("oneway") and not w.get("ring") and not w.get("dual") and not w["cls"].endswith("_link") and w["cls"] in MAIN + ("unclassified", "residential") and len(w["P"]) > 2]
    if len(N) < 2:
        return z
    P = np.vstack([np.asarray(ways[n]["P"], float) for n in N])
    T = np.vstack([np.gradient(np.asarray(ways[n]["P"], float), axis=0) for n in N])
    T /= np.maximum(np.hypot(*T.T), 1e-9)[:, None]
    I = np.concatenate([np.arange(off[n], off[n + 1]) for n in N])
    W = np.concatenate([np.full(len(ways[n]["P"]), ways[n]["w"] / 2) for n in N])
    K = np.concatenate([np.full(len(ways[n]["P"]), k) for k, n in enumerate(N)])
    nm = [ways[n].get("ref") or ways[n].get("name") or "" for n in N]
    c = 20.0
    G = {}
    for k, (a, b) in enumerate(P):
        G.setdefault((int(a // c), int(b // c)), []).append(k)
    d = np.zeros(len(P))
    hit = np.zeros(len(P), bool)
    for k, (a, b) in enumerate(P):
        if not nm[K[k]]:
            continue
        q = np.array([j for u in (-1, 0, 1) for v in (-1, 0, 1) for j in G.get((int(a // c) + u, int(b // c) + v), ()) if K[j] != K[k] and nm[K[j]] == nm[K[k]]])
        if not len(q):
            continue
        q = q[(T[q] @ T[k]) < -0.8]
        e = P[q] - P[k]
        q = q[np.abs(e @ T[k]) < 3.0] if len(q) else q
        if not len(q):
            continue
        g = np.hypot(*(P[q] - P[k]).T)
        j = q[int(g.argmin())]
        if 1.0 < g.min() < W[k] + W[j] + 4.0:                # (their asphalt meets, or only a narrow strip lies between)
            d[k], hit[k] = 0.5 * (z[I[j]] - z[I[k]]), True
    if not hit.any():
        return z
    z = z.copy()
    big = 0.0
    for k, n in enumerate(N):
        m = K == k
        if not hit[m].any():
            continue
        s = _arc(ways[n]["P"])
        h, y = hit[m], d[m]
        w = np.exp(-0.5 * ((s[:, None] - s[None]) / 12.0) ** 2) if len(s) < 1500 else None
        if w is not None:                                    # past the end of the pair the difference fades out over some 30 m
            y = np.where(h, y, (w @ (y * h)) / np.maximum(w.sum(1), 1e-9))
        y = np.where(fixed[I[m]], 0.0, y)
        big = max(big, float(np.abs(y).max()))
        z[I[m]] += y
    log("main roads: twin one-way lines brought to one height on %.1f km, moved by up to %.2f m" % (hit.sum() * 3.0 / 1000, big))
    return z


def slips(S, pins, log=print, gap=5.0, most=3.0, gap_main=1.5, most_main=1.8):
    """v103: a slip lane passing close beside a roundabout lies at the ring's height there. Each was fitted by itself, and where their edges are drawn as one
    surface the ground stood 1.3 m askew between them (road 73 south of Veszprem, (31716,-2638)). The same where a slip road runs along the edge of a main road:
    8313 at road 8 had a hump of 1.2 m in the mouth (22853,1689). Called with the finished heights -> pins for one more solve, or None"""
    if not on():
        return None
    ways = S["ways"]
    off = np.cumsum([0] + [len(w["P"]) for w in ways])
    mask, z = np.array(pins[0], bool), np.array(pins[1], float)
    zc = np.concatenate([np.asarray(w["z"], float) for w in ways])
    A, B, AZ, BZ, HW, RG = [], [], [], [], [], []
    for n, w in enumerate(ways):
        rg = bool(w.get("ring"))
        if len(w["P"]) < 2 or not (rg or (w["cls"] in MAIN and not w.get("bridge"))):
            continue
        P, q = np.asarray(w["P"], float), zc[off[n]:off[n + 1]]
        A.append(P[:-1]); B.append(P[1:]); AZ.append(q[:-1]); BZ.append(q[1:])
        HW.append(np.full(len(P) - 1, w["w"] / 2)); RG.append(np.full(len(P) - 1, rg))
    if not A:
        return None
    A, B, AZ, BZ, HW, RG = np.vstack(A), np.vstack(B), np.concatenate(AZ), np.concatenate(BZ), np.concatenate(HW), np.concatenate(RG)
    D = B - A
    L2 = np.maximum((D ** 2).sum(1), 1e-9)
    cnt, big, at = [0, 0], [0.0, 0.0], [None, None]
    PA = np.vstack([np.asarray(w["P"], float) for w in ways])
    WI = np.repeat(np.arange(len(ways)), [len(w["P"]) for w in ways])
    zw = zc.copy()                                             # (heights as corrected so far)
    for n, w in enumerate(ways):
        if not w["cls"].endswith("_link") or w.get("ring") or w.get("bridge") or w.get("dual") or not w.get("oneway") or len(w["P"]) < 3:
            continue
        P = np.asarray(w["P"], float)
        near = ((np.maximum(A, B) > P.min(0) - 25) & (np.minimum(A, B) < P.max(0) + 25)).all(1)
        if not near.any():
            continue
        a, d, l2, az, bz, hw_, rg_ = A[near], D[near], L2[near], AZ[near], BZ[near], HW[near], RG[near]
        cor = np.full(len(P), np.nan)                          # metres to the height it should have, where known
        for k, p in enumerate(P):
            t = np.clip(((p - a) * d).sum(1) / l2, 0.0, 1.0)
            q = np.hypot(*(a + d * t[:, None] - p).T) - hw_ - w["w"] / 2
            q = np.where(rg_, q - gap, q - gap_main)           # (< 0: beside it)
            zz = az + (bz - az) * t
            ok = (q < 0.0) & (np.abs(zz - zc[off[n] + k]) < np.where(rg_, most, most_main))
            if not ok.any():
                continue
            j = int(np.where(ok, q - 100.0 * rg_, 1e9).argmin())
            g = int(not rg_[j])
            cor[k] = zz[j] - zc[off[n] + k]
            cnt[g] += 1
            if abs(cor[k]) > big[g]:
                big[g], at[g] = abs(cor[k]), p
        # a bridge's ramp lifts the slip roads that end on it by the same metres as itself, end to end: one that lay 1.2 m off before lies so after it, and its
        # far end hangs over a road that was not lifted
        own = slice(off[n], off[n + 1])
        for k in (0, len(P) - 1):
            if mask[off[n] + k] and np.isnan(cor[k]):
                e = np.hypot(*(PA - P[k]).T)
                e[own] = 1e9
                q = np.nonzero(e < 2.5)[0]
                q = q[np.argsort(e[q], kind="stable")]
                q = q[np.unique(WI[q], return_index=True)[1]]  # (the nearest sample of each other road there: two that run on as each other outvote one)
                if len(q):
                    v = float(np.median(np.r_[zw[q], zc[off[n] + k]] if len(q) == 2 else zw[q]))
                    if abs(v - zc[off[n] + k]) < most_main:
                        cor[k] = v - zc[off[n] + k]
        kn = np.nonzero(np.isfinite(cor))[0]
        if not len(kn):
            continue
        sl = _arc(P)
        hi = np.clip(np.searchsorted(kn, np.arange(len(P))), 0, len(kn) - 1)
        lo = np.clip(np.searchsorted(kn, np.arange(len(P)), "right") - 1, 0, len(kn) - 1)
        da, db = np.abs(sl - sl[kn[lo]]), np.abs(sl[kn[hi]] - sl)
        fa, fb = (np.clip(1.0 - d_ / 40.0, 0.0, 1.0) for d_ in (da, db))
        fa, fb = fa * fa * (3.0 - 2.0 * fa), fb * fb * (3.0 - 2.0 * fb)
        ca, cb = cor[kn[lo]], cor[kn[hi]]
        c_ = np.where(lo == hi, ca * fa, np.where(da + db < 80.0, (ca * db + cb * da) / np.maximum(da + db, 1e-9), ca * fa + cb * fb))
        c_ = np.where(np.isfinite(cor), cor, c_)
        put = np.isfinite(cor) | mask[own]                     # (what the ramp pinned follows, fading out over 40 m; the rest is free)
        z[own] = np.where(put, zc[own] + c_, z[own])
        mask[own] |= put
        zw[own] = np.where(put, z[own], zw[own])
    if not sum(cnt):
        return None
    for g, nm in enumerate(("beside roundabouts laid at the ring's height", "along main roads laid at their height")):
        if cnt[g]:
            log("main roads: slip lanes %s: %d samples, moved by up to %.2f m%s" % (nm, cnt[g], big[g], " at (%.0f, %.0f)" % tuple(at[g]) if at[g] is not None else ""))
    return mask, z


def heights(S, mask, z, zfun, near_loop, hw, planes=(), rail=None, log=print, blend=32.0):
    """pins (mask, z) for every sample of the main roads; existing pins and the loop road stay and are met"""
    import dual as DU
    import road_heights as RH
    import streets as ST
    if not on():
        return mask, z
    ST.tables(S)
    n_dz = 0.0
    ways = S["ways"]
    off = np.cumsum([0] + [len(w["P"]) for w in ways])
    mask, z = np.array(mask, bool), np.array(z, float)
    fixed0 = mask.copy()
    zc = np.concatenate([np.asarray(w["z"], float) for w in ways])
    ok = lambda n: ways[n]["cls"] in MAIN and not ways[n].get("ring") and not ways[n].get("dual") and not ways[n].get("touge") and len(ways[n]["P"]) >= 2      # noqa: E731
    # what runs over a road (a deck, a railway): there it may really dip
    over = [np.asarray(d["P"], float) for d in S.get("decks") or ()]
    for t in (rail or {}).get("tracks") or ():
        q = np.asarray(t["P"] if isinstance(t, dict) else t[0], float)
        if q.ndim == 2 and len(q):
            over.append(q[:, :2])
    decks = S.get("decks") or ()
    done_p, done_z, done_h = [], [], []
    for n, w in enumerate(ways):                              # (a dual carriageway has its line already: dual.pins)
        if w.get("dual") and mask[off[n]:off[n + 1]].all():
            done_p.append(np.asarray(w["P"], float)); done_z.append(z[off[n]:off[n + 1]]); done_h.append(np.full(len(w["P"]), w["w"] / 2))
    CH = chains(S, ok)
    CH.sort(key=lambda q: (-max(RANK[ways[n]["cls"]] for n, _ in q), -sum(len(ways[n]["P"]) for n, _ in q)))
    rep, n_s = [], 0
    for seq in CH:
        ix = np.concatenate([np.arange(off[n], off[n + 1])[::-1] if r else np.arange(off[n], off[n + 1]) for n, r in seq])
        P = np.vstack([ways[n]["P"][::-1] if r else ways[n]["P"] for n, r in seq])
        keep = np.r_[True, np.hypot(*np.diff(P, axis=0).T) > 0.05]
        s = _arc(P)
        if s[-1] < 40.0:
            continue
        rk = max(RANK[ways[n]["cls"]] for n, _ in seq)
        g = np.arange(0.0, s[-1] + 1.0, 3.0)
        G = np.c_[np.interp(g, s, P[:, 0]), np.interp(g, s, P[:, 1])]
        d = np.asarray(zfun(G), float)
        known = np.zeros(len(g), bool)
        if RH.on():                                           # v103: the real road over the 25 m ground model (photo heights)
            sg = np.interp(s, g, np.arange(len(g)))
            dz, a = np.zeros(len(g)), 0
            for n, _ in seq:
                b = a + len(ways[n]["P"])
                i0, i1 = max(int(sg[a]) - 1, 0), min(int(sg[b - 1]) + 2, len(g))
                v, k_ = RH.dz_way(ways[n].get("id"), G[i0:i1])
                m_ = k_ > 0
                dz[i0:i1][m_], known[i0:i1][m_] = v[m_], k_[m_] > 0.75
                a = b
            # (zfun is the loop road's own height at the loop, the ground's from `blend` m beside it: the loop has its photo heights in it already.
            # Counted twice there, road 82's other carriageway stood 2 m high as a heap of asphalt at the end of the loop's bridge, (32884,-151))
            tl = np.clip((np.asarray(near_loop(G)[1], float) - hw) / blend, 0.0, 1.0)
            dz = dz * tl * tl * (3.0 - 2.0 * tl)
            d = d + dz
            if np.abs(dz).max() > 0.5:
                n_dz += float((np.abs(dz) > 0.5).sum() * 3.0)
        br = np.interp(g, s, np.concatenate([np.full(len(ways[n]["P"]), float(bool(ways[n].get("bridge")))) for n, _ in seq])) > 0.01
        gap = np.r_[False, np.diff(s) > 12.0]                 # (a deck of its own lies between two pieces)
        for k in np.nonzero(gap)[0]:
            br |= (g > s[k - 1]) & (g < s[k])
        keepout = np.zeros(len(g), bool)
        for Q in over:
            if np.hypot(*(P - Q[0]).T).min() < 4.0 and np.hypot(*(P - Q[-1]).T).min() < 4.0:
                continue                                      # (this road's own deck: what lies under it is no reason to keep the valley)
            if ((Q.min(0) > G.max(0) + 60) | (Q.max(0) < G.min(0) - 60)).any():
                continue
            dq = np.array([np.hypot(*(Q - p).T).min() for p in G])
            keepout |= dq < 14.0
        keepout &= ~br
        # (a road under another: its dip is real, 45 m to either side)
        if keepout.any():
            kk = np.nonzero(keepout)[0]
            keepout |= np.abs(g[:, None] - g[kk][None]).min(1) < 45.0
        hit, top = _dips(g, d, br, keepout, {5: 0.045, 4: 0.045, 3: 0.06, 2: 0.10}[rk])      # (v103: what the photos measured is no dip of the model)
        hit &= ~known
        w = np.where(br | hit, 1e-4, 1.0)
        # fixed: pins there already, the loop road, a levelled roundabout, a bigger road's surface
        fx, fz = np.zeros(len(g), bool), np.zeros(len(g))
        mi = mask[ix]
        if mi.any():
            dn = np.abs(g[:, None] - s[mi][None])
            j = dn.argmin(1)
            f = dn.min(1) < 3.0
            fx |= f
            fz = np.where(f, z[ix][mi][j], fz)
        il, dl = near_loop(G)
        f = np.asarray(dl, float) < hw + 1.0
        fx |= f
        fz = np.where(f, d, fz)
        for (c, R, a, b, z0) in planes:
            f = np.hypot(G[:, 0] - c[0], G[:, 1] - c[1]) < R + 4.0
            fx |= f
            fz = np.where(f, a * (G[:, 0] - c[0]) + b * (G[:, 1] - c[1]) + z0, fz)
        if done_p:
            A, AZ, AH = np.vstack(done_p), np.concatenate(done_z), np.concatenate(done_h)
            near = ((A > G.min(0) - 15) & (A < G.max(0) + 15)).all(1)
            if near.any():
                A, AZ, AH = A[near], AZ[near], AH[near]
                for k, p in enumerate(G):
                    q = np.hypot(*(A - p).T)
                    j = int(q.argmin())
                    if q[j] < AH[j] and not fx[k]:
                        fx[k], fz[k] = True, AZ[j]
        y = np.where(fx, fz, np.where(hit | br, top, d))
        w = np.where(fx, 400.0, w)
        L = SMOOTH_M[rk]
        x = DU._smooth(y, w, L, ds=3.0)
        for _ in range(3):                                   # humps and hollows of the ground model that are left count less
            r = np.abs(y - x)
            x = DU._smooth(y, np.where(fx, 400.0, w / (1.0 + (r / 0.6) ** 2)), L, ds=3.0)
        if os.environ.get("MR_DUMP"):                        # (the inputs of every line, for tuning offline)
            import pickle
            with open(os.environ["MR_DUMP"], "ab") as f_:
                pickle.dump(dict(ids=[(ways[n]["id"], r) for n, r in seq], G=G, g=g, d=d, br=br, hit=hit, top=top, fx=fx, fz=fz, x=x, keepout=keepout), f_)
        zi = np.interp(s, g, x)
        put = ~mask[ix]
        z[ix[put]] = zi[put]
        mask[ix[put]] = True
        n_s += int(put.sum())
        done_p.append(P); done_z.append(zi)
        done_h.append(np.concatenate([np.full(len(ways[n]["P"]), ways[n]["w"] / 2) for n, _ in seq]))
        nm = next((ways[n].get("ref") or ways[n].get("name") for n, _ in seq if ways[n].get("ref") or ways[n].get("name")), "")
        k = 0
        while k < len(hit):
            if hit[k]:
                e = k
                while e + 1 < len(hit) and hit[e + 1]:
                    e += 1
                q = k + int(np.argmax((top - d)[k:e + 1]))
                rep.append((float((top - d)[q]), nm, G[q], float(g[e] - g[k]), float(x[q] - d[q])))
                k = e
            k += 1
        chg = np.abs(zi - zc[ix])
        if chg.max() > 1.5:
            q = int(chg.argmax())
            log("  main road %s: %.1f km, height line moved up to %.1f m at (%.0f, %.0f), steepest now %.1f %%" % (
                nm, s[-1] / 1000, chg[q], P[q, 0], P[q, 1], 100 * np.abs(np.gradient(x, 3.0)).max()))
    z = np.where(mask, _twins(ways, off, np.where(mask, z, zc), fixed0, log), z)
    log("main roads: %d height lines over whole roads, %d samples; %d dips of the ground model bridged; %.1f km moved by photo heights" % (
        len(CH), n_s, len(rep), n_dz / 1000))
    for q in sorted(rep, key=lambda q: -q[0])[:40]:
        log("  dip %.1f m deep, %.0f m long, %s at (%.0f, %.0f): the road %.1f m over the model" % (q[0], q[3], q[1], q[2][0], q[2][1], q[4]))
    return mask, z


# ------------------------------------------------------------------------------------------------ cross-sections
def sections(ways, log=print):
    """a two-way main road piece without a lane count, or one short piece between two alike, takes its neighbours' cross-section"""
    if not on():
        return
    end = {}
    for n, w in enumerate(ways):
        if w["cls"] in MAIN and not w.get("ring") and len(w["P"]) > 1:
            for e in (0, -1):
                p = w["P"][e]
                end.setdefault((round(float(p[0]) / 2.0), round(float(p[1]) / 2.0)), []).append(n)
    k = 0
    for n, w in enumerate(ways):
        if w["cls"] not in MAIN or w.get("ring") or w.get("oneway") or len(w["P"]) < 2:
            continue
        nb = []
        for e in (0, -1):
            p = w["P"][e]
            c = [ways[m] for dx in (-1, 0, 1) for dy in (-1, 0, 1) for m in end.get((round(float(p[0]) / 2.0) + dx, round(float(p[1]) / 2.0) + dy), ()) if m != n and
                 not ways[m].get("oneway") and (ways[m].get("ref") or ways[m].get("name")) == (w.get("ref") or w.get("name")) and
                 min(np.hypot(*(ways[m]["P"][f] - p)) for f in (0, -1)) < 1.5]
            nb.append(max(c, key=lambda v: len(v["P"])) if c else None)
        if not w.get("lanes"):
            c = [v for v in nb if v is not None and v.get("lanes")]
            if c:
                v = min(c, key=lambda v: v["lanes"])
                if v["lanes"] <= 2:
                    w["lanes"], w["w"] = v["lanes"], v["w"]
                    k += 1
        L = float(_arc(w["P"])[-1])
        if None not in nb and L < 120.0 and nb[0].get("lanes") == nb[1].get("lanes") and nb[0].get("lanes") and nb[0]["lanes"] > (w.get("lanes") or 0) and abs(nb[0]["w"] - nb[1]["w"]) < 0.3:
            w["lanes"], w["w"] = nb[0]["lanes"], nb[0]["w"]           # (a pinch between two wide pieces)
            k += 1
    if k:
        log("main roads: %d pieces take their neighbours' cross-section" % k)


def flares(S, narrow, log=print):
    """S["flare"][(way, end)] = (half width there, taper length): where one main road runs on as a wider one the narrower opens up over a long
    taper. The wider way's own pinch (narrow) goes. S["shw"] follows"""
    S["flare"] = {}
    if not on():
        return
    ways = S["ways"]
    for n1, e1, n2, e2 in S.get("cont", ()):
        a, b = ways[n1], ways[n2]
        if a["cls"] not in MAIN or b["cls"] not in MAIN or a.get("ring") or b.get("ring") or a.get("dual") or b.get("dual") or a.get("aux") or b.get("aux"):
            continue
        if bool(a.get("oneway")) != bool(b.get("oneway")):
            continue
        dw = b["w"] / 2 - a["w"] / 2
        if dw < 0.05:
            continue
        L = float(np.clip(dw * TAPER_PER_M, 25.0, 90.0))
        old = S["flare"].get((n1, e1))
        if old is None or old[0] < b["w"] / 2:
            S["flare"][(n1, e1)] = (b["w"] / 2, L)
        narrow.pop((n2, e2), None)
    off = np.cumsum([0] + [len(w["P"]) for w in ways])
    for n in {k[0] for k in S["flare"]}:
        S["shw"][off[n]:off[n + 1]] = half_along(S, n, _arc(ways[n]["P"]), narrow)
    if S["flare"]:
        log("main roads: %d tapers where the number of lanes changes, %.0f-%.0f m long" % (len(S["flare"]), min(v[1] for v in S["flare"].values()), max(v[1] for v in S["flare"].values())))


def half_along(S, n, s, narrow=None):
    """the carriageway's half width of way n at arc lengths s (tapers at both ends)"""
    import roadnet as NET
    w = S["ways"][n]
    half = w["w"] / 2
    s = np.asarray(s, float)
    Lw = float(_arc(w["P"])[-1])
    hv = np.full(len(s), half)
    narrow = (S.get("narrow") or {}) if narrow is None else narrow
    for e in (0, 1):
        q = s if e == 0 else Lw - s
        h = narrow.get((n, e))
        if h is not None:
            t = np.clip(q / NET.TAPER, 0.0, 1.0)
            hv = np.minimum(hv, h + (half - h) * t * t * (3 - 2 * t))
    for e in (0, 1):
        f = (S.get("flare") or {}).get((n, e))
        if f is not None:
            q = s if e == 0 else Lw - s
            L = min(f[1], max(0.95 * Lw, 10.0))
            t = np.clip(q / L, 0.0, 1.0)
            hv = np.maximum(hv, f[0] + (half - f[0]) * t * t * (3 - 2 * t))
    return hv


LANE = 3.7             # m, an extra lane at the edge of a dual carriageway
RAMP = 60.0


def extra_lanes(ways, lanes0, log=print):
    """ways: after dual.apply (every carriageway two lanes wide); lanes0[id]: the lane count the map gives. A third lane - turning off, joining, climbing -
    is a way of its own along the outer edge, slid in and out of the carriageway over RAMP m"""
    import dual as DU
    if not on():
        return []
    out, n_m = [], 0.0
    for c in DU.corridors():
        if not c.get("ring_road"):
            continue
        for sd in (-1.0, 1.0):
            iv = []
            tmpl = None
            for w in ways:
                if w.get("dual") and c["ways"].get(w["id"]) == sd and lanes0.get(w["id"], 0) >= 3:
                    s, _ = DU._near(c["P"], w["P"])
                    iv.append([float(s.min()), float(s.max())])
                    tmpl = w
            iv.sort()
            run = []
            for a, b in iv:
                if run and a - run[-1][1] < 130.0:              # (closer than that the ramps leave a notch: one lane right through)
                    run[-1][1] = max(run[-1][1], b)
                else:
                    run.append([a, b])
            for a, b in run:
                a0, b0 = max(a - RAMP * 0.6, 0.0), min(b + RAMP * 0.6, float(c["L"][-1]))
                if b0 - a0 < RAMP * 1.6:
                    continue
                s = np.arange(a0, b0 + 1.0, 3.0)
                sep = np.interp(s, c["L"], c["sep"])
                t = np.clip(np.minimum(s - a0, b0 - s) / RAMP, 0.0, 1.0)
                t = t * t * (3 - 2 * t)
                o = sep / 2 + DU.W / 2 - LANE / 2 - 0.2 + (LANE - 0.2) * t
                P = DU._pos(c, s, sd * o)
                if sd > 0:
                    P = P[::-1]
                w = dict(tmpl)
                w.update(P=P, w=LANE, lanes=1, cls="primary_link", prio=tmpl["prio"] - 0.5, id=int(9e8 + len(out)), dual=False, aux=True, oneway=True, name="", ref="",
                         bridge=False, deck=None, ring=False)
                w.pop("term", None)
                out.append(w)
                n_m += b0 - a0
    if out:
        log("main roads: %d extra lanes along the dual carriageway, %.1f km" % (len(out), n_m / 1000))
    return out
