"""
bridges_auto.py - grade separations from OSM, for every map: road bridges over roads / railways / valleys become real
decks, their approaches ramps, the road below keeps its own level.

The street network (roadnet.py) is ONE heightfield: two ways crossing at different levels melt into one. So:
  specs()          which OSM ways are decks (no hand list): highway + bridge crossing a drivable street or a track
                   without a shared node, or a long one (>= LONG m) over water
  split()          end of streets.prepare: those ways leave the network (S["decks"]), neighbours chained into one deck
  pins()           after the first height solve: one smooth profile through approach + deck + approach: follows the
                   ground, stands CLEAR m over what it crosses, eased over +-REACH m. Roads under a railway bridge sink
  clamp_terrain()  no ground through a deck
  build()          deck, kerbs, guardrails (collide), railings, girders, piers, abutments; railway bridges
  with_decks()     the network with the decks back in, for the traffic lanes
"""
import math
import os

import numpy as np

LONG = 40.0            # m: a bridge this long over water only is a deck too (a viaduct)
CLEAR_ROAD = 5.0       # m free under the girders over a road ...
CLEAR_RAIL = 6.1       # ... over an electrified line
CLEAR_RAIL0 = 5.2      # ... over a line without wires
THICK = 1.15           # m, asphalt to the girders' underside
RING_GRADE = 0.05      # from a deck down to a roundabout right behind it
SINK = 2.5             # m a lane under a bridge may dip
REACH = 270.0          # m of approach on either side that may be lifted
LAM = 8.0e4            # stiffness of the profile (4-5 % ramps for a 5 m lift)
RAIL_OVER = 4.9        # m from a road to the rail top of a railway bridge over it
EDGE = 0.85            # m, the kerb strip outside the carriageway


def _segx(P, Q, eps=1e-4):
    """proper crossings of polylines P, Q: [(i, t, j, u)]"""
    out = []
    b0, db = Q[:-1], np.diff(Q, axis=0)
    for i in range(len(P) - 1):
        a0, da = P[i], P[i + 1] - P[i]
        den = da[0] * db[:, 1] - da[1] * db[:, 0]
        den = np.where(np.abs(den) < 1e-9, np.inf, den)
        w = b0 - a0
        t = (w[:, 0] * db[:, 1] - w[:, 1] * db[:, 0]) / den
        u = (w[:, 0] * da[1] - w[:, 1] * da[0]) / den
        for j in np.nonzero((t > eps) & (t < 1 - eps) & (u > eps) & (u < 1 - eps))[0]:
            out.append((i, float(t[j]), int(j), float(u[j])))
    return out


def _arc(P):
    return np.r_[0.0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]


def _layer(t):
    try:
        return int(t.get("layer", 0 if t.get("bridge") in (None, "no") else 1))
    except ValueError:
        return 0


def specs(elements, log=print):
    """{way id: dict(...)} of the bridges to build as decks"""
    import streets as ST
    up, low = [], []
    seen = set()
    for e in elements:
        t = e.get("tags", {})
        if e.get("type") != "way" or e["id"] in seen:
            continue
        g = [p for p in (e.get("geometry") or []) if p]
        if len(g) < 2:
            continue
        seen.add(e["id"])
        hw, rw, wa = t.get("highway"), t.get("railway"), t.get("waterway")
        drive = hw in ST.CLASS and not (hw == "service" and t.get("service") in ST.SERVICE_NO) and t.get("area") != "yes"
        cyc = hw == "cycleway" or (hw == "path" and t.get("bicycle") == "designated")   # (v101: the network's cycle paths)
        if not (drive or cyc or rw in ("rail", "disused") or wa in ("river", "stream", "canal")):
            continue
        P = np.array([(p["lon"] * 75600.0, p["lat"] * 111200.0) for p in g])
        it = (e["id"], t, P, P.min(0), P.max(0))
        if drive and t.get("bridge") not in (None, "no") and hw not in ("service", "pedestrian"):
            up.append(it)
        if t.get("tunnel") in (None, "no"):
            low.append(it)
    out = {}
    if not low:
        return out
    lo0, lo1 = np.array([q[3] for q in low]), np.array([q[4] for q in low])
    for wid, t, P, p0, p1 in up:
        L = _arc(P)[-1]
        if L < 8.0:
            continue
        kinds = set()
        for k in np.nonzero(((lo0 < p1 + 1) & (lo1 > p0 - 1)).all(1))[0]:
            id2, t2, Q, _, _ = low[k]
            if id2 == wid or _layer(t2) >= _layer(t):
                continue
            if _segx(P, Q):
                kinds.add(("path" if t2.get("highway") in ("cycleway", "path") else "road") if t2.get("highway") else
                          "rail" if t2.get("railway") else "water")
        # (v101: over a cycle path too - Veszprem's ring, road 8 over the Sed and the cycle path beside it)
        if kinds & {"road", "rail", "path"} or ("water" in kinds and L >= LONG):
            out[int(wid)] = dict(auto=True, over=sorted(kinds))
    return out


def split(ways, log=print):
    """ways flagged "deck" out of the network, bridge pieces that run on as each other joined into one deck.
    A deck whose ends do not meet a street stays an ordinary street. -> (ways, decks)"""
    keep = [w for w in ways if not w.get("deck")]
    dk = [w for w in ways if w.get("deck")]
    chains = []
    while dk:
        c = [dk.pop(0)]
        P = c[0]["P"]
        go = True
        while go:
            go = False
            for q in list(dk):
                Q = q["P"]
                for A, B in ((P, Q), (P, Q[::-1]), (P[::-1], Q), (P[::-1], Q[::-1])):
                    va, vb = A[-1] - A[-2], B[1] - B[0]
                    if np.hypot(*(A[-1] - B[0])) < 1.5 and va @ vb > 0.6 * np.hypot(*va) * np.hypot(*vb):
                        P = np.vstack([A, B[1:]])
                        c.append(q)
                        dk = [d for d in dk if d is not q]
                        go = True
                        break
                if go:
                    break
        chains.append((c, P))
    decks = []
    changed = True
    while changed:
        changed = False
        ends = np.array([p for w in keep if w["cls"] != "cycleway" for p in (w["P"][0], w["P"][-1])])
        for ch in list(chains):
            c, P = ch
            met = [len(ends) and float(np.hypot(*(ends - P[k]).T).min()) < 2.0 for k in (0, -1)]
            if not all(met):
                chains.remove(ch)
                keep += [dict(w, deck=None) for w in c]
                log("bridge %s: no street at both its ends, left in the street network" % [w["id"] for w in c])
                changed = True
    chains = [(c, _longer(P, max(q["w"] for q in c), keep, log)) for c, P in chains]
    for c, P in chains:
        w = max(c, key=lambda q: len(q["P"]))
        sp = dict(w["deck"])
        sp.update(P=P, w=max(q["w"] for q in c), id=w["id"], ids=[q["id"] for q in c], cls=w["cls"], prio=w["prio"],
                  oneway=w["oneway"], lanes=w["lanes"], name=w["name"], way=dict(w, P=P))
        decks.append(sp)
    return keep, decks


def _longer(P, w, keep, log=print):
    """where the road below runs close by a deck's end, the two would touch: the deck takes over a piece of the approach
    (its samples move from the street to the deck)"""
    low = [q for q in keep if len(q["P"]) >= 2 and _segx(P, np.asarray(q["P"], float), -1e-6)
           and min(np.hypot(*(q["P"][k] - P[e])) for k in (0, -1) for e in (0, -1)) > 2.0]
    for end in (0, -1):
        for _ in range(7):
            p = P[end]
            d = 1e9
            for q in low:
                Q = np.asarray(q["P"], float)
                a, u = Q[:-1], np.diff(Q, axis=0)
                t = np.clip(((p - a) * u).sum(1) / np.maximum((u * u).sum(1), 1e-9), 0, 1)
                d = min(d, float(np.hypot(*(a + u * t[:, None] - p).T).min()) - q["w"] / 2)
            if d > w / 2 + 5.0:
                break
            v = P[end] - P[1 if end == 0 else -2]
            best = None
            for q in keep:
                if any(q is l_ for l_ in low) or q["cls"] == "cycleway" or len(q["P"]) < 5 or q.get("ring"):
                    continue
                for k in (0, -1):
                    u = q["P"][1 if k == 0 else -2] - q["P"][k]
                    if np.hypot(*(q["P"][k] - p)) < 2.0 and u @ v > 0.6 * np.hypot(*u) * np.hypot(*v):
                        best = (q, k)
            if best is None:
                break
            q, k = best
            new = q["P"][1 if k == 0 else -2]
            P = np.vstack([new, P]) if end == 0 else np.vstack([P, new])
            q["P"] = q["P"][1:] if k == 0 else q["P"][:-1]
    return P


def cuts(S):
    """(end point, direction into the deck) of every deck end: a street's asphalt stops square there"""
    out = []
    for d in S.get("decks") or ():
        P = np.asarray(d["P"], float)
        for p, q in ((P[0], P[1]), (P[-1], P[-2])):
            out.append((p, (q - p) / max(float(np.hypot(*(q - p))), 1e-9)))
    return out


def ends(S):
    """every deck end as (end point, direction into the deck, half width of the asphalt there, height)"""
    out = []
    for d in S.get("decks") or ():
        if d.get("z") is None:
            continue
        P = np.asarray(d["P"], float)
        for p, q, z in ((P[0], P[1], d["z"][0]), (P[-1], P[-2], d["z"][-1])):
            r = np.hypot(S["sx"] - p[0], S["sy"] - p[1])
            j = int(np.argmin(r))
            h = max(d["w"] / 2, float(S["shw"][j]) if r[j] < 3.0 else 0.0)
            out.append((p, (q - p) / max(float(np.hypot(*(q - p))), 1e-9), h, float(z)))
    return out


def past_end(S, Q, zf):
    """v101: which of the points Q lie on a deck or beside its end, at the deck's own height (zf(points) = the height of what
    would be drawn there). The pavement band and the kerb run round a street's outline, and at a deck the outline is
    the street's square end: they lay right across the carriageway (road 8 and road 73 on Veszprem's ring)"""
    Q = np.asarray(Q, float).reshape(-1, 2)
    e, zd, _ = deck_dist(S, Q)
    hit, z = e < EDGE + 0.2, np.where(e < EDGE + 0.2, zd, 0.0)
    for p, u, h, ze in ends(S):
        v = Q - p
        a, o = v @ u, np.abs(v[:, 0] * -u[1] + v[:, 1] * u[0])
        k = (a > -0.2) & (a < h + 6.0) & (o < h + 3.2) & ~hit
        hit |= k
        z[k] = ze
    i = np.nonzero(hit)[0]
    if len(i):
        hit[i] = np.abs(np.asarray(zf(Q[i])) - z[i]) < 2.5          # (not what belongs to the road under the deck)
    return hit


# --------------------------------------------------------------------------------------------- heights
def _links(S):
    """pieces ("w", n) / ("d", k) with their polylines, and their ends"""
    pcs = [("w", n, np.asarray(w["P"], float)) for n, w in enumerate(S["ways"])
           if len(w["P"]) >= 2 and not w.get("ring") and w["cls"] != "cycleway"]
    pcs += [("d", k, np.asarray(d["P"], float)) for k, d in enumerate(S.get("decks") or ())]
    E = np.array([p for q in pcs for p in (q[2][0], q[2][-1])])
    return pcs, E


def _next(pcs, E, i, end, used):
    """the piece a street runs on as beyond its end: (cosine, piece index, reversed)"""
    P = pcs[i][2]
    p, v = (P[0], P[0] - P[1]) if end == 0 else (P[-1], P[-1] - P[-2])
    v = v / max(float(np.hypot(*v)), 1e-9)
    best = None
    for q in np.nonzero(np.hypot(*(E - p).T) < 2.0)[0]:
        j, e = int(q) // 2, int(q) % 2
        if j == i or j in used:
            continue
        Q = pcs[j][2]
        u = (Q[1] - Q[0]) if e == 0 else (Q[-2] - Q[-1])
        c = float(v @ u) / max(float(np.hypot(*u)), 1e-9)
        if c > 0.5 and (best is None or c > best[0]):
            best = (c, j, e == 1)
    return best


def _line(pcs, E, i0, reach):
    """the street through piece i0, on both sides until `reach` m past the last deck: [(piece, reversed)]"""
    seq = [(i0, False)]
    used = {i0}
    for side in (1, 0):
        i, end, run = i0, side, 0.0
        while run < reach:
            nx = _next(pcs, E, i, end, used)
            if nx is None:
                break
            _, j, rv = nx
            if side == 1:
                seq.append((j, rv))
            else:
                seq.insert(0, (j, not rv))
            used.add(j)
            run = 0.0 if pcs[j][0] == "d" else run + _arc(pcs[j][2])[-1]
            i, end = j, 0 if rv else 1
    return seq


def _profile(s, z0, w, req, ds=3.0):
    """smooth profile on a uniform grid: near z0 (weights w), >= / <= the req [(s0, s1, z, sign)]"""
    m = max(8, int(round(s[-1] / ds)) + 1)
    g = np.linspace(0, s[-1], m)
    t = np.interp(g, s, z0)
    wt = np.interp(g, s, w)
    D = np.zeros((m - 2, m))
    for k in range(m - 2):
        D[k, k:k + 3] = (1, -2, 1)
    A0 = LAM * (ds / (g[1] - g[0])) ** 3 * D.T @ D + np.diag(wt)
    b0 = wt * t
    for k in (0, 1, m - 2, m - 1):                     # level and grade at the far ends
        A0[k, k] += 1e6
        b0[k] += 1e6 * t[k]
    lo, hi = np.full(m, -1e9), np.full(m, 1e9)
    for a, b, zq, sg in req:
        k = (g >= a - 1.6) & (g <= b + 1.6)
        if sg > 0:
            lo[k] = np.maximum(lo[k], zq)
        else:
            hi[k] = np.minimum(hi[k], zq)
    al, ah = np.zeros(m, bool), np.zeros(m, bool)      # the bounds that hold it; one that pulls the wrong way is let go
    z = np.linalg.solve(A0, b0)
    for _ in range(40):
        nl, nh = np.where(al, z <= lo + 1e-4, z < lo - 0.02), np.where(ah, z >= hi - 1e-4, z > hi + 0.02)
        if (nl == al).all() and (nh == ah).all():
            break
        al, ah = nl, nh
        z = np.linalg.solve(A0 + np.diag(3e4 * (al | ah)), b0 + 3e4 * np.where(al, lo, np.where(ah, hi, 0.0)))
    return np.interp(s, g, z)


def under_loop(Pd, sd, loop, hw):
    """where the loop road runs under a deck line Pd (arc sd): [(arc, loop height, half length along the deck)]"""
    LP, LZ = np.asarray(loop[0], float), np.asarray(loop[1], float)
    d0, d1 = Pd.min(0) - 30.0, Pd.max(0) + 30.0
    idx = np.nonzero(((LP > d0) & (LP < d1)).all(1))[0]
    out = []
    if len(idx) < 2:
        return out
    for run in np.split(idx, np.nonzero(np.diff(idx) > 1)[0] + 1):
        if len(run) < 2:
            continue
        Q, ZQ = LP[run], LZ[run]
        for i, t, j, u in _segx(Pd, Q, -1e-6):
            v1, v2 = Pd[i + 1] - Pd[i], Q[j + 1] - Q[j]
            sn = abs(v1[0] * v2[1] - v1[1] * v2[0]) / max(np.hypot(*v1) * np.hypot(*v2), 1e-9)
            out.append((sd[i] + t * (sd[i + 1] - sd[i]), ZQ[j] * (1 - u) + ZQ[j + 1] * u, min((hw + 1.0) / max(sn, 0.3), 14.0)))
    return out


def over_loop(S, lx, ly, extra):
    """v101: [(x, y, radius)] round every deck of the streets that crosses the loop road; radius = half the deck + extra"""
    LP, out = np.c_[np.asarray(lx, float), np.asarray(ly, float)], []
    for d in S.get("decks") or ():
        Pk = np.asarray(d["P"], float)
        Lk = _arc(Pk)
        for sc, _, _ in under_loop(Pk, Lk, (LP, np.zeros(len(LP))), 4.0):
            out.append((float(np.interp(sc, Lk, Pk[:, 0])), float(np.interp(sc, Lk, Pk[:, 1])),
                        max(sc, float(Lk[-1]) - sc) + extra))
    return out


def pins(S, mask, z, rail=None, near_loop=None, hw=4.0, log=print, loop=None):
    """height pins (mask, z over all street samples) for the approaches of the automatic decks; sets d["z"]"""
    ways, decks = S["ways"], S.get("decks") or ()
    if os.environ.get("BRIDGE_DUMP"):                  # the inputs, for tuning offline
        import pickle
        with open(os.environ["BRIDGE_DUMP"], "wb") as f_:
            pickle.dump(dict(S={k: S[k] for k in ("ways", "decks", "sx", "sy", "shw", "sprio", "swid")}, mask=mask, z=z, rail=rail, hw=hw,
                             loop_d=None if near_loop is None else np.asarray(near_loop(np.c_[S["sx"], S["sy"]])[1], float)), f_)
    off = np.cumsum([0] + [len(w["P"]) for w in ways])
    zc = np.concatenate([np.asarray(w["z"], float) for w in ways])
    zb = np.where(mask, z, zc)
    mask, z = mask.copy(), z.copy()
    mask0, z0all, mask2 = mask.copy(), zb.copy(), np.zeros(len(zb), bool)
    pcs, E = _links(S)
    ixd = {q[1]: i for i, q in enumerate(pcs) if q[0] == "d"}
    ixw = {q[1]: i for i, q in enumerate(pcs) if q[0] == "w"}
    tracks = list((rail or {}).get("tracks") or ())
    wbb = [(np.asarray(w["P"]).min(0), np.asarray(w["P"]).max(0)) for w in ways]
    loop_d = np.full(len(zb), 1e9)
    if near_loop is not None:
        loop_d = np.asarray(near_loop(np.c_[S["sx"], S["sy"]])[1], float)
    zd, done = {}, set()

    def _to_end(n, q):
        L_ = _arc(np.asarray(ways[n]["P"], float))
        t_ = ways[n].get("term") or (False, False)
        return (L_[q] if t_[0] else 1e9, L_[-1] - L_[q] if t_[1] else 1e9)

    def samples(seq, pc=None):
        pts, ref = [], []
        for j, rv in seq:
            kind, n, P = (pc or pcs)[j]
            ii = np.arange(len(P))[::-1] if rv else np.arange(len(P))
            pts.append(P[ii])
            ref += [(kind, n, int(q)) for q in ii]
        P = np.vstack(pts)
        return P, ref, _arc(P)

    def solve_line(P, ref, s, req, centre):
        """the line is cut REACH past centre = (s0, s1), and where it hits the loop road, a sample pinned already or a
        bigger road's carriageway"""
        n = len(s)
        isd = np.array([r[0] == "d" for r in ref])
        gi = np.array([off[r[1]] + r[2] if r[0] == "w" else -1 for r in ref])
        wq = gi >= 0
        stop = np.zeros(n, bool)
        stop[wq] = mask[gi[wq]] | (loop_d[gi[wq]] < hw + 1.0)
        why = {int(q): "pinned" if mask[gi[q]] else "loop road" for q in np.nonzero(stop)[0]}
        near_stop = []
        own = {r[1] for r in ref if r[0] == "w"}
        for q in np.nonzero(wq & ~stop)[0]:
            w = ways[ref[q][1]]
            d = np.hypot(S["sx"] - P[q, 0], S["sy"] - P[q, 1])
            for k in np.nonzero((d < S["shw"] + 1.0) & (S["sprio"] > w["prio"]))[0]:
                n2 = int(S["swid"][k])
                # (a slip road ending on this one is lifted with it; only a street running through stops the ramp)
                if n2 in own or min(_to_end(n2, int(k) - int(off[n2]))) < 25.0:
                    continue
                if min(abs(s[q] - centre[0]), abs(s[q] - centre[1])) < 60.0:
                    near_stop.append("%s %s" % (ways[n2]["cls"], ways[n2]["id"]))
                    continue
                stop[q] = True
                why[q] = "%s %s" % (ways[n2]["cls"], ways[n2]["id"])
                break
        c0, c1 = centre
        lo = np.nonzero(stop & (s < c0 - 1.0))[0]
        hi = np.nonzero(stop & (s > c1 + 1.0))[0]
        a = max(int(lo[-1]) if len(lo) else 0, int(np.searchsorted(s, c0 - REACH)))
        b = min(int(hi[0]) if len(hi) else n - 1, max(0, int(np.searchsorted(s, c1 + REACH)) - 1))
        sl = slice(a, b + 1)
        s_, gi_, isd_, ref_ = s[sl], gi[sl], isd[sl], ref[sl]
        wq_ = gi_ >= 0
        if wq_.sum() < 2:
            return "no approach"
        z0 = np.where(wq_, zb[np.maximum(gi_, 0)], 0.0)
        z0 = np.interp(s_, s_[wq_], z0[wq_])
        w = np.where(isd_, 0.0, 1.0)
        if isd_.any():                                 # the elevation data beside a deck is the valley, the cutting below
            dd = np.min(np.abs(s_[:, None] - s_[isd_][None]), 1)
            w = np.where(isd_, 0.0, np.clip(0.03 + dd / 60.0, 0.03, 1.0))
        rq = [(p - s_[0], q - s_[0], v, sg) for p, q, v, sg in req if q >= s_[0] and p <= s_[-1]]
        z1 = _profile(s_ - s_[0], z0, w, rq)
        for (kind, n_, q), zv, g_ in zip(ref_, z1, gi_):
            if kind == "w":
                mask[g_] = True
                z[g_] = zb[g_] = zv
            else:
                zd.setdefault(n_, {})[q] = float(zv)
        gr = np.abs(np.diff(z1)) / np.maximum(np.diff(s_), 0.5)
        dz = z1 - z0
        return "%.0f m before, %.0f m after it, moved %+.1f..%+.1f m, steepest %.1f %% (cut by: %s, %s%s)" % (
            c0 - s_[0], s_[-1] - c1, dz.min(), dz.max(), 100 * gr.max(), why.get(a, "-"), why.get(b, "-"),
            "; crossing close by: " + ", ".join(sorted(set(near_stop))) if near_stop else "")

    def ring_up(P, ref, s, req, c0, c1):
        """v101: a roundabout right behind a deck (road 73 over Veszprem's ring road: 24 m from it, 19 % down to it): the
        elevation data has the cutting there. Its side at the bridge comes up until RING_GRADE does, tilted about its far
        side, so the other arms keep their heights; it is pinned to that plane."""
        for e, gap in ((0, c0 - s[0]), (-1, s[-1] - c1)):
            if gap > 80.0 or ref[e][0] != "w" or not req:
                continue
            p, g0 = P[e], off[ref[e][1]] + ref[e][2]
            up = max(zq - RING_GRADE * max((a - s[0]) if e == 0 else (s[-1] - b), 0.0) for a, b, zq, sg in req if sg > 0) - zb[g0] \
                if any(q[3] > 0 for q in req) else 0.0
            rg = [n for n, w in enumerate(ways) if w.get("ring")]
            grp = [n for n in rg if np.hypot(*(np.asarray(ways[n]["P"]) - p).T).min() < 3.0]
            if up < 0.3 or not grp:
                continue
            for _ in range(8):                         # the ring's other pieces, end to end
                pe = np.array([ways[n]["P"][q] for n in grp for q in (0, -1)])
                more = [n for n in rg if n not in grp and
                        min(np.hypot(*(pe - ways[n]["P"][q]).T).min() for q in (0, -1)) < 2.0]
                if not more:
                    break
                grp += more
            ix = np.concatenate([np.arange(off[n], off[n + 1]) for n in grp])
            if mask[ix].any() or any(np.hypot(*(np.asarray(rb["c"]) - p)) < rb["r_out"] + 8.0 for rb in S.get("rbs") or ()):
                log("bridge: the roundabout %.0f m behind it keeps its height (%.1f m short of a gentle approach)" % (gap, up))
                continue
            up = min(up, 6.0)
            X = np.c_[S["sx"][ix], S["sy"][ix]] - p
            ab = np.linalg.lstsq(np.c_[X, np.ones(len(ix))], zb[ix], rcond=None)[0][:2]
            ab *= min(1.0, 0.06 / max(float(np.hypot(*ab)), 1e-9))
            far = float((X @ ab).max())
            ab *= max(0.0, 1.0 - up / far) if far > 0.1 else 1.0
            zn = zb[g0] + up + X @ ab
            log("bridge: the roundabout %.0f m behind it comes up %.1f m at the bridge, %+.1f m at its far side" % (
                gap, up, float((zn - zb[ix])[np.argmax(np.hypot(*X.T))])))
            z[ix] = zb[ix] = zn
            mask[ix] = True
            for q, rf in enumerate(ref):               # the street between them with it
                if rf[0] == "w" and ((s[q] <= c0) if e == 0 else (s[q] >= c1)):
                    zb[off[rf[1]] + rf[2]] += up

    if loop is not None:                               # v101: where a street passes over the loop (streets.own_level)
        S.setdefault("over_loop", []).extend(over_loop(S, loop[0][:, 0], loop[0][:, 1], 45.0))
    for k, d in enumerate(decks):
        if not d.get("auto") or k in done:
            continue
        if d.get("z_fixed") is not None:               # a deck of a dual carriageway: on that road's own height line
            zd[k] = {q: float(v) for q, v in enumerate(d["z_fixed"])}
            done.add(k)
            if loop is not None:                       # (v101: said if the loop road under it has too little room)
                Pk = np.asarray(d["P"], float)
                Lk = _arc(Pk)
                for sc, zu, h in under_loop(Pk, Lk, loop, hw):
                    zz = float(np.interp(sc, Lk, d["z_fixed"]))
                    log("bridge %s (dual) over the loop road: %.2f m over it (a deck needs %.2f; cache_shared/dual_clear.json)" % (
                        d["ids"], zz - zu, CLEAR_ROAD + THICK))
            Pk = np.asarray(d["P"], float)             # (v102: ... or any other road: Veszprem's ring over 8229 had 3 m)
            Lk = _arc(Pk)
            for n, w in enumerate(ways):
                if (wbb[n][0] > Pk.max(0)).any() or (wbb[n][1] < Pk.min(0)).any() or w["cls"] == "cycleway":
                    continue
                for i, t, j, u in _segx(Pk, np.asarray(w["P"], float), -1e-6):
                    sc = Lk[i] + t * (Lk[i + 1] - Lk[i])
                    if min(sc, Lk[-1] - sc) < 1.0:             # the road itself going on at the end of the bridge
                        continue
                    zz = float(np.interp(sc, Lk, d["z_fixed"]))
                    zu = zb[off[n] + j] * (1 - u) + zb[off[n] + j + 1] * u
                    log("bridge %s (dual) over %s way %s: %.2f m over it%s" % (d["ids"], w["cls"], w["id"], zz - zu,
                        "" if zz - zu > CLEAR_ROAD + THICK - 0.3 else " - TOO LOW, a deck needs %.2f (cache_shared/dual_clear.json)" % (CLEAR_ROAD + THICK)))
            continue
        seq = _line(pcs, E, ixd[k], REACH)
        P, ref, s = samples(seq)
        ks = [pcs[j][1] for j, _ in seq if pcs[j][0] == "d" and decks[pcs[j][1]].get("auto")]
        req, txt, cs, sink = [], [], [], []
        own = {r[1] for r in ref if r[0] == "w"}
        for kd in ks:
            done.add(kd)
            ii = np.array([q for q, r in enumerate(ref) if r[0] == "d" and r[1] == kd])
            Pd, sd = P[ii], s[ii]
            cs += [sd.min(), sd.max()]
            d0, d1 = Pd.min(0), Pd.max(0)
            for n, w in enumerate(ways):
                if n in own or (wbb[n][0] > d1).any() or (wbb[n][1] < d0).any():
                    continue
                Pw = np.asarray(w["P"], float)
                for i, t, j, u in _segx(Pd, Pw, -1e-6):
                    sc = sd[i] + t * (sd[i + 1] - sd[i])
                    zu = zb[off[n] + j] * (1 - u) + zb[off[n] + j + 1] * u
                    v1, v2 = Pd[i + 1] - Pd[i], Pw[j + 1] - Pw[j]
                    sn = abs(v1[0] * v2[1] - v1[1] * v2[0]) / max(np.hypot(*v1) * np.hypot(*v2), 1e-9)
                    h = min(w["w"] / 2 / max(sn, 0.3), 12.0)
                    cl = 3.2 if w["cls"] == "cycleway" else CLEAR_ROAD
                    if w["cls"] == "cycleway" and "path" in (decks[kd].get("over") or ()) and \
                            not {"road", "rail"} & set(decks[kd]["over"]):
                        sink.append((n, j, u, kd, i, t, cl))       # v101: the path goes down under the road, the road stays
                        txt.append("cycleway way %s at %.1f m" % (w["id"], zu))
                        continue
                    if w["cls"] in ("residential", "service", "unclassified", "living_street", "pedestrian"):
                        zu -= SINK                     # a lane under a main road gives way: it dips as much as that
                        sink.append((n, j, u, kd, i, t, cl))
                    req.append((sc - h, sc + h, zu + cl + THICK, 1.0))
                    txt.append("%s way %s at %.1f m" % (w["cls"], w["id"], zu))
            for t_ in tracks:
                if t_.get("lifted"):
                    continue
                Pt = np.asarray(t_["P"], float)
                for i, t, j, u in _segx(Pd, Pt, -1e-6):
                    sc = sd[i] + t * (sd[i + 1] - sd[i])
                    zu = t_["z"][j] * (1 - u) + t_["z"][j + 1] * u
                    req.append((sc - 2.5, sc + 2.5, zu + (CLEAR_RAIL if t_.get("electrified") else CLEAR_RAIL0) + THICK, 1.0))
                    txt.append("rail at %.1f m" % zu)
        # v101: the loop road under a deck (loop = (its centre line (n, 2), its heights)): the deck clears it
        if loop is not None:
            for kd in ks:
                ii = np.array([q for q, r in enumerate(ref) if r[0] == "d" and r[1] == kd])
                for sc, zu, h in under_loop(P[ii], s[ii], loop, hw):
                    req.append((sc - h, sc + h, zu + CLEAR_ROAD + THICK, 1.0))
                    txt.append("the loop road at %.1f m" % zu)
        ring_up(P, ref, s, req, min(cs), max(cs))
        msg = solve_line(P, ref, s, req, (min(cs), max(cs)))
        log("bridge %s over %s: %s" % ([decks[q]["ids"] for q in ks], txt or "a valley", msg))
        for n, j, u, kd, i, t, cl in sink:
            zk = zd.get(kd, {})
            pc_, E_, ix_ = pcs, E, ixw
            if ways[n]["cls"] == "cycleway":
                pc_ = [("w", m, np.asarray(w_["P"], float)) for m, w_ in enumerate(ways) if w_["cls"] == "cycleway" and len(w_["P"]) >= 2]
                E_ = np.array([p for q in pc_ for p in (q[2][0], q[2][-1])])
                ix_ = {q[1]: q_ for q_, q in enumerate(pc_)}
            if i not in zk or i + 1 not in zk or n not in ix_ or mask[off[n] + j]:
                continue
            zt = zk[i] * (1 - t) + zk[i + 1] * t - THICK - cl
            zw = zb[off[n] + j] * (1 - u) + zb[off[n] + j + 1] * u
            if zw > zt + 0.05:
                P2, r2, s2 = samples(_line(pc_, E_, ix_[n], 120.0), pc_)
                q = [k_ for k_, r in enumerate(r2) if r == ("w", n, j)][0]
                m2 = solve_line(P2, r2, s2, [(s2[q] - 6.0, s2[q] + 6.0, zt, -1.0)], (s2[q] - 6.0, s2[q] + 6.0))
                log("   %s %s dips %.1f m under it: %s" % (ways[n]["cls"], ways[n]["id"], zw - zt, m2))
            if ways[n]["cls"] == "cycleway" and not {"road", "rail"} & set(decks[kd].get("over") or ()):
                decks[kd]["floor"] = min(zt, zw)           # (clamp_terrain: the ground under the deck down to it)
    for k, d in enumerate(decks):
        if k in zd and d.get("auto"):
            L = _arc(np.asarray(d["P"], float))
            q = sorted(zd[k])
            d["z"] = np.interp(L, L[q], [zd[k][v] for v in q])
            log("bridge %s: deck %.1f - %.1f m, %.0f m long, %.1f m wide" % (d["ids"], d["z"].min(), d["z"].max(), L[-1], d["w"]))
    # roads under a railway bridge: deep enough to drive through
    for t_ in tracks:
        if not t_.get("rail_bridge"):
            continue
        Pt = np.asarray(t_["P"], float)
        t0, t1 = Pt.min(0), Pt.max(0)
        for n, w in enumerate(ways):
            if (wbb[n][0] > t1).any() or (wbb[n][1] < t0).any() or w["cls"] == "cycleway" or n not in ixw:
                continue
            hits = _segx(np.asarray(w["P"], float), Pt, -1e-6)
            if not hits:
                continue
            i, t, j, u = hits[0]
            zr = t_["z"][j] * (1 - u) + t_["z"][j + 1] * u
            zw = zb[off[n] + i] * (1 - t) + zb[off[n] + i + 1] * t
            t_.setdefault("over", []).append(Pt[j] * (1 - u) + Pt[j + 1] * u)
            if zr - zw >= RAIL_OVER:
                log("railway bridge way %s over %s %s: %.1f m free already" % (t_.get("way"), w["cls"], w["id"], zr - zw))
                continue
            seq = _line(pcs, E, ixw[n], REACH)
            P, ref, s = samples(seq)
            q = [k_ for k_, r in enumerate(ref) if r == ("w", n, i)][0]
            msg = solve_line(P, ref, s, [(s[q] - 5.0, s[q] + 5.0, zr - RAIL_OVER, -1.0)], (s[q] - 5.0, s[q] + 5.0))
            log("railway bridge way %s: %s %s sunk under it (%.1f m apart before): %s" % (t_.get("way"), w["cls"], w["id"], zr - zw, msg))
    # the streets that meet a moved one (slip roads, side streets) go up and down with it, easing back over 110 m
    ch = np.nonzero(mask & ~mask0 & (np.abs(z - z0all) > 0.15))[0]
    if len(ch):
        PA = np.c_[S["sx"], S["sy"]]
        n_dr, seen = 0, set()
        for n, w in enumerate(ways):
            a, b = off[n], off[n + 1]
            if len(w["P"]) < 2 or n in seen or mask[a:b].any():
                continue
            Pw = PA[a:b]
            c = ch[((PA[ch] > Pw.min(0) - 15) & (PA[ch] < Pw.max(0) + 15)).all(1)]
            if not len(c) or any(_segx(np.asarray(d["P"], float), Pw, -1e-6) for d in decks):
                continue
            # the street on through OSM's splits, up to the first deck / moved piece
            if n in ixw:
                seq = _line(pcs, E, ixw[n], 110.0)
                k0 = [q for q, (jj, _) in enumerate(seq) if jj == ixw[n]][0]
                bad = [pcs[jj][0] == "d" or mask[off[pcs[jj][1]]:off[pcs[jj][1] + 1]].any() for jj, _ in seq]
                k1 = k2 = k0
                while k1 > 0 and not bad[k1 - 1]:
                    k1 -= 1
                while k2 + 1 < len(seq) and not bad[k2 + 1]:
                    k2 += 1
                _, ref, L = samples(seq[k1:k2 + 1])
                gi = np.array([off[r_[1]] + r_[2] for r_ in ref])
                wh = np.array([ways[r_[1]]["w"] / 2 for r_ in ref])
                seen |= {r_[1] for r_ in ref}
            else:
                gi, L, wh = np.arange(a, b), _arc(Pw), np.full(b - a, w["w"] / 2)
            Q = PA[gi]
            c = ch[((PA[ch] > Q.min(0) - 15) & (PA[ch] < Q.max(0) + 15)).all(1)]
            D = np.hypot(Q[:, None, 0] - PA[c, 0][None], Q[:, None, 1] - PA[c, 1][None])
            jn = D.argmin(1)
            hit = D.min(1) < S["shw"][c[jn]] + wh + 1.0
            if not hit.any():
                continue
            dz = (z - z0all)[c[jn]]
            h = np.nonzero(hit)[0]
            dd, wt = np.zeros(len(L)), np.zeros(len(L))
            for q in range(len(L)):
                q0 = h[int(np.abs(L[h] - L[q]).argmin())]
                x = abs(L[q] - L[q0])
                room = (L[q0] - L[0]) if q < q0 else (L[-1] - L[q0])       # to this street's other end: back down by then
                R = min(110.0, max(room, 1.0))
                t = min(max(1.0 - x / R, 0.0), 1.0) if x > 0 else 1.0
                wt[q] = t
                dd[q] = dz[q0] * t * t * (3 - 2 * t)
            if len(L) > 3:                             # (two contacts at different levels: no cliff between them)
                K = np.exp(-0.5 * ((L[:, None] - L[None]) / 12.0) ** 2)
                dd = (K @ dd) / K.sum(1)
            sel = (wt > 0) & (loop_d[gi] > hw + 1.0) & (np.abs(dz[h]).max() > 0.15)
            z[gi[sel]] = z0all[gi[sel]] + dd[sel]
            mask2[gi[sel]] = True
            n_dr += 1
        mask |= mask2
        # two moved streets that meet: the smaller one comes to the other's height, easing over 60 m
        for n in sorted(range(len(ways)), key=lambda q: -ways[q]["prio"]):
            a, b = off[n], off[n + 1]
            mv = np.nonzero(mask[a:b] & ~mask0[a:b])[0]
            if not len(mv):
                continue
            Pw = PA[a:b]
            o = np.nonzero(mask & ~mask0 & (S["swid"] != n) & ((S["sprio"] > ways[n]["prio"]) | ((S["sprio"] == ways[n]["prio"]) & (S["swid"] < n))) &
                           ((PA > Pw.min(0) - 15) & (PA < Pw.max(0) + 15)).all(1))[0]
            if not len(o):
                continue
            D = np.hypot(Pw[:, None, 0] - PA[o, 0][None], Pw[:, None, 1] - PA[o, 1][None])
            D[~(mask[a:b] & ~mask0[a:b])] = 1e9
            q, jn = np.unravel_index(int(D.argmin()), D.shape)
            e = z[o[jn]] - z[a + q]
            if D[q, jn] > S["shw"][o[jn]] + 0.5 or abs(e) < 0.2:
                continue
            L = _arc(Pw)
            t = np.clip(1.0 - np.abs(L - L[q]) / 60.0, 0.0, 1.0)
            z[a:b] = np.where(mask[a:b], z[a:b] + e * t * t * (3 - 2 * t), z[a:b])
        log("bridges: %d streets that meet the ramps moved with them" % n_dr)
    return mask, z


# --------------------------------------------------------------------------------------------- places
def deck_dist(S, Q):
    """for points Q: (signed distance to the nearest auto deck's edge, < 0 on it; deck height; distance from its ends)"""
    Q = np.asarray(Q, float).reshape(-1, 2)
    best, zz, se = np.full(len(Q), 1e9), np.zeros(len(Q)), np.zeros(len(Q))
    for d in S.get("decks") or ():
        if d.get("z") is None:
            continue
        P = np.asarray(d["P"], float)
        L = _arc(P)
        near = np.nonzero(((Q > P.min(0) - 20) & (Q < P.max(0) + 20)).all(1))[0]
        for k in range(len(P) - 1):
            a, u = P[k], P[k + 1] - P[k]
            t = ((Q[near] - a) @ u) / max(float(u @ u), 1e-9)
            tc = np.clip(t, 0, 1)
            e = np.hypot(*(Q[near] - a - tc[:, None] * u).T) - d["w"] / 2
            hit = e < best[near]
            i = near[hit]
            best[i] = e[hit]
            zz[i] = (d["z"][k] + (d["z"][k + 1] - d["z"][k]) * tc)[hit]
            sa = L[k] + tc * (L[k + 1] - L[k])
            se[i] = np.minimum(sa, L[-1] - sa)[hit]
    return best, zz, se


def clamp_terrain(S, pts, zp, log=print):
    """the ground under a deck stays under its girders -> (pts, zp): the terrain's points are far apart, so rows of them
    are added along every deck (a triangle between two banks would come up through the asphalt)"""
    dk = [d for d in S.get("decks") or () if d.get("z") is not None]
    if not dk:
        return pts, zp
    lo, hi = pts.min(0), pts.max(0)
    new, nz = [], []
    for d in dk:
        P = np.asarray(d["P"], float)
        L = _arc(P)
        s = np.arange(3.0, L[-1] - 2.9, 4.0)
        if not len(s):
            continue
        C = np.c_[np.interp(s, L, P[:, 0]), np.interp(s, L, P[:, 1])]
        C2 = np.c_[np.interp(s + 0.5, L, P[:, 0]), np.interp(s + 0.5, L, P[:, 1])]
        u = (C2 - C) / np.maximum(np.hypot(*(C2 - C).T), 1e-9)[:, None]
        nr = np.nonzero(((pts > P.min(0) - 150) & (pts < P.max(0) + 150)).all(1))[0]
        if len(nr) < 4 or (P.min(0) < lo).any() or (P.max(0) > hi).any():
            continue                                   # outside this map
        for o in (0.0, d["w"] / 2 + EDGE + 0.5, -(d["w"] / 2 + EDGE + 0.5)):
            Q = C + o * np.c_[-u[:, 1], u[:, 0]]
            r = np.hypot(Q[:, None, 0] - pts[nr, 0][None], Q[:, None, 1] - pts[nr, 1][None])
            k = np.argsort(r, 1)[:, :4]
            rr = np.take_along_axis(r, k, 1)
            w = 1.0 / np.maximum(rr, 0.1) ** 2
            g = rr[:, 0] > 1.5
            new.append(Q[g])
            nz.append(((w * zp[nr][k]).sum(1) / w.sum(1))[g])
    if new:
        pts, zp = np.vstack([pts] + new), np.r_[zp, np.concatenate(nz)]
    e, zd, se = deck_dist(S, pts)
    hit = (e < EDGE + 1.0) & (se > 2.6) & (zp > zd - THICK - 0.5)
    zp = np.where(hit, zd - THICK - 0.5, zp)
    for d in dk:                                       # v101: over a path / stream: open under it, 1:1.5 slopes at its ends
        if d.get("floor") is None:
            continue
        P = np.asarray(d["P"], float)
        near = ((pts > P.min(0) - 12) & (pts < P.max(0) + 12)).all(1)
        L = _arc(P)
        u = (P[-1] - P[0]) / max(float(np.hypot(*(P[-1] - P[0]))), 1e-9)
        a = (pts - P[0]) @ u
        o = np.abs((pts - P[0]) @ np.array([-u[1], u[0]])) - d["w"] / 2
        e2 = np.minimum(a, L[-1] - a)
        zf = np.maximum(d["floor"] - 0.1, float(np.min(d["z"])) - THICK - 0.5 - np.maximum(e2 - 1.0, 0.0) / 1.5)
        k = near & (e2 > 0.6) & (o < 7.0) & (zp > zf)
        cy = np.nonzero(np.array([w_["cls"] == "cycleway" for w_ in S["ways"]])[np.asarray(S["swid"], int)])[0]
        for q in np.nonzero(k)[0] if len(cy) else ():      # (not the path's own rows: its edges would hang in the air)
            if np.hypot(S["sx"][cy] - pts[q, 0], S["sy"][cy] - pts[q, 1]).min() < 4.0:
                k[q] = False
        zp = np.where(k, zf, zp)
        log("bridge %s: the ground under it opened down to %.1f m (%d points)" % (d["ids"], d["floor"], int(k.sum())))
    log("bridges: %d terrain points added under the decks, %d pressed below them" % (sum(map(len, new)), int(hit.sum())))
    return pts, zp


def with_decks(S):
    """a copy of the street tables with the decks as streets again (traffic)"""
    dk = [d for d in S.get("decks") or () if d.get("z") is not None]
    if not dk:
        return S
    import streets as ST
    skip = {"ss", "sL", "stx", "sty", "sopen", "scyc", "st0", "st1", "schain", "cont", "_grid"}
    T = {k: v for k, v in S.items() if k not in skip}
    T["ways"] = [dict(w) for w in S["ways"]] + [dict(d["way"], P=np.asarray(d["P"], float), z=d["z"], w=d["w"], bridge=True,
                                                     deck=None, is_deck=True) for d in dk]
    ws = T["ways"]
    T["sx"] = np.concatenate([w["P"][:, 0] for w in ws])
    T["sy"] = np.concatenate([w["P"][:, 1] for w in ws])
    T["shw"] = np.concatenate([np.full(len(w["P"]), w["w"] / 2) for w in ws])
    T["sprio"] = np.concatenate([np.full(len(w["P"]), w["prio"]) for w in ws])
    T["swid"] = np.concatenate([np.full(len(w["P"]), n) for n, w in enumerate(ws)])
    T["sz"] = np.concatenate([np.asarray(w["z"], float) for w in ws])
    T["ssig"] = np.r_[S.get("ssig", np.zeros(len(S["sx"]))), np.zeros(len(T["sx"]) - len(S["sx"]))]
    ST.tables(T)
    # ways that are a deck or run under one: their lanes' heights come from their own samples, never the other level
    T["two_level"] = {n for n, w in enumerate(ws) if w.get("is_deck") or (deck_dist(S, w["P"])[0] < w["w"]).any()}
    return T


def lane_z(S, seq, Pt, zf, base):
    """heights of a traffic lane's points Pt on the ways seq = [(way, reversed)]"""
    two = S.get("two_level") or ()
    if not any(n in two for n, _ in seq):
        return zf(Pt)
    Q = np.vstack([S["ways"][n]["P"] for n, _ in seq])
    Z = np.concatenate([np.asarray(S["ways"][n]["z"], float) for n, _ in seq])
    return np.array([Z[int(np.argmin(np.hypot(*(Q - p).T)))] for p in Pt]) - base + 0.05


# --------------------------------------------------------------------------------------------- geometry
def _strip(g, mat, A, B, za, zb, s, group="vis", tile=3.0, world=None, up=False):
    """a band between the polylines A and B (heights za, zb)"""
    m = len(A)
    V = np.vstack([np.c_[A, za], np.c_[B, zb]])
    k = np.arange(m - 1)
    F = np.vstack([np.c_[k, k + 1, k + 1 + m], np.c_[k, k + 1 + m, k + m]])
    if world:
        UV = V[:, :2] / world
    else:
        wd = float(np.sqrt(np.hypot(*(A - B).T) ** 2 + (za - zb) ** 2).mean())
        UV = np.vstack([np.c_[s / tile, np.zeros(m)], np.c_[s / tile, np.full(m, wd / tile)]])
    if up:
        nz = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])[:, 2]
        F[nz < 0] = F[nz < 0][:, [0, 2, 1]]
        g.add(mat, V, F, UV, group)
    else:
        # (each side its own corners: shared ones had the two sides' normals cancel out - dark and light saw teeth on girders)
        g.add(mat, np.vstack([V, V]), np.vstack([F, F[:, [0, 2, 1]] + len(V)]), np.vstack([UV, UV]), group)


def _rail_w(g, P, out, zs):
    """W-beam guardrail on the kerb strip: collides"""
    prof = ((0.0, 0.45), (-0.07, 0.53), (0.0, 0.60), (-0.07, 0.68), (0.0, 0.76))
    m, n = len(prof), len(P)
    L = _arc(P)
    V = np.array([(P[q][0] + out[q][0] * o, P[q][1] + out[q][1] * o, zs[q] + h) for q in range(n) for o, h in prof])
    U = np.array([(L[q], (h - 0.45) / 0.31) for q in range(n) for o, h in prof])
    F = []
    for q in range(n - 1):
        for c in range(m - 1):
            a = q * m + c
            for f in ((a, a + m, a + m + 1), (a, a + m + 1, a + 1)):
                F += [f, (f[0], f[2], f[1])]
    g.add("det_metal", V, F, U, "phys")
    for q in range(n):
        g.box("det_metal", (P[q][0] + out[q][0] * 0.1, P[q][1] + out[q][1] * 0.1, zs[q] - 0.1), (0.08, 0.12, 0.83),
              yaw=math.atan2(out[q][1], out[q][0]), uv_full=True)


def _paint(g, C, N, zs, s, lat, wid, dash=None):
    """a painted line at lateral offset lat"""
    ss = np.arange(0.0, s[-1], 1.0)

    def f(a):
        return np.interp(ss, s, a)
    c, n = np.c_[f(C[:, 0]), f(C[:, 1])], np.c_[f(N[:, 0]), f(N[:, 1])]
    lt = f(lat)
    zz = f(zs) + 0.012
    ok = np.ones(len(ss), bool) if dash is None else (ss % (dash[0] + dash[1])) < dash[0]
    V, F, UV = [], [], []
    for j in range(len(ss) - 1):
        if not ok[j]:
            continue
        b = len(V)
        for q in (j, j + 1):
            for sg in (-1, 1):
                p = c[q] + n[q] * (lt[q] + sg * wid / 2)
                V.append((p[0], p[1], zz[q]))
                UV.append(((sg + 1) / 2, ss[q]))
        F += [(b, b + 3, b + 1), (b, b + 2, b + 3)]
    if F:
        V, F = np.array(V), np.array(F)
        dn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])[:, 2] < 0
        F[dn] = F[dn][:, [0, 2, 1]]
        g.add("det_paint", V, F, UV, "vis")


def loop_decks(B, S, log=print):
    """v101: the loop's own bridge spans (it crosses itself on a bridge, build_track.loop_self_bridges): the road is the
    loop's own ribbon; here the kerbs, edge beams, guardrails (collide), railings, the soffit, piers clear of the road
    under it, and the abutments"""
    import roadnet as NET
    g = B.g
    base = float(B.c.get("base", 0.0))
    n = 0
    hwa = np.asarray(B.hwv if B.hwv is not None else np.full(B.N, B.hw), float)
    for d in S.get("loop_decks") or ():
        idx = np.asarray(d["span"], int)
        if len(idx) < 2:
            continue
        C = np.c_[np.asarray(B.cx)[idx], np.asarray(B.cy)[idx]]
        zs = np.asarray(B.cz, float)[idx]
        hw = hwa[idx] + float(d.get("edge", 0.0)) + 0.05
        T = np.c_[np.asarray(B.tx)[idx], np.asarray(B.ty)[idx]]
        N = np.c_[np.asarray(B.nx)[idx], np.asarray(B.ny)[idx]]
        s = _arc(C)
        lw = np.asarray(d.get("low", ()), int)
        LP = np.c_[np.asarray(B.cx)[lw], np.asarray(B.cy)[lw]] if len(lw) else np.zeros((0, 2))
        LH = hwa[lw] + float(d.get("edge", 0.0)) + 1.0 if len(lw) else np.zeros(0)

        def free_of_low(p):
            return float((np.hypot(*(LP - p).T) - LH).min()) if len(LP) else 99.0
        def joined(p, z):
            """v101: a slip road's asphalt lies here at the deck's height (it joins while the loop is still on the deck, Burger
            King): no kerb, rail or wing wall across its lane"""
            p = np.asarray(p, float).reshape(-1, 2)
            if not S.get("net"):
                return np.zeros(len(p), bool)
            k_ = NET.field_at(S, p) < 0.25
            if k_.any():
                q_ = np.nonzero(k_)[0]
                k_[q_] = np.abs(np.asarray(NET.surface(S, p[q_])) - base - np.asarray(z, float).reshape(-1)[q_]) < 1.2
            return k_

        def side_runs(sg):
            sh = joined(C + N * (sg * (hw + 0.45))[:, None], zs) | joined(C + N * (sg * (hw + 0.1))[:, None], zs)
            sh = sh | np.r_[sh[1:], False] | np.r_[False, sh[:-1]] if sh.any() else sh
            q = 0
            while q < len(sh):
                if sh[q]:
                    q += 1
                    continue
                e = q
                while e + 1 < len(sh) and not sh[e + 1]:
                    e += 1
                if e > q:
                    yield slice(q, e + 1)
                q = e + 1
        full = (C, N, hw, zs, s)
        for sg, run in [(sg_, r_) for sg_ in (1.0, -1.0) for r_ in list(side_runs(sg_))]:
            C, N, hw, zs, s = (v_[run] for v_ in full)

            def at(o):
                return C + N * (sg * (hw + o))[:, None]
            e1 = at(EDGE)
            _strip(g, "det_concrete", at(0.0), at(0.02), zs - 0.05, zs + 0.12, s)                  # kerb
            _strip(g, "det_concrete", at(0.02), e1, zs + 0.12, zs + 0.12, s, "phys", up=True)  # edge beam top
            _strip(g, "det_concrete", e1, e1, zs + 0.12, zs - 0.48, s)                        # its face
            _strip(g, "det_concrete", e1, at(-0.15), zs - 0.48, zs - 0.48, s)                 # soffit of the overhang
            _strip(g, "det_concrete", at(-0.15), at(-0.15), zs - 0.48, zs - THICK, s)         # outer girder
            _rail_w(g, at(0.32), N * sg, zs + 0.1)
            rp = at(EDGE - 0.12)                                                              # railing
            for h in (1.12, 0.75, 0.42):
                g.tube("det_metal", np.c_[rp, zs + 0.1 + h], 0.028, sides=4)
            for q in range(len(s)):
                g.box("det_metal", (rp[q][0], rp[q][1], zs[q] + 0.1), (0.05, 0.05, 1.12), uv_full=True)
        C, N, hw, zs, s = full
        # (seen from below only: one face, its normal down)
        a_, b_ = C + N * (hw - 0.15)[:, None], C - N * (hw - 0.15)[:, None]
        V_ = np.vstack([np.c_[a_, zs - THICK], np.c_[b_, zs - THICK]])
        q_, m_ = np.arange(len(s) - 1), len(s)
        F_ = np.vstack([np.c_[q_, q_ + 1, q_ + 1 + m_], np.c_[q_, q_ + 1 + m_, q_ + m_]])
        up_ = np.cross(V_[F_[:, 1]] - V_[F_[:, 0]], V_[F_[:, 2]] - V_[F_[:, 0]])[:, 2] > 0
        F_[up_] = F_[up_][:, [0, 2, 1]]
        g.add("det_concrete", V_, F_, V_[:, :2] / 3.0, "vis")
        for k, sg in ((0, -1.0), (-1, 1.0)):                    # abutments: across under each end, wing walls back
            t, nn = T[k], N[k]
            W = 2 * (hw[k] + EDGE)
            pr = [C[k] + nn * (W / 2) * a - t * sg * 1.2 for a in (-1, -0.5, 0, 0.5, 1)]
            zg = min(B.ground(float(p[0]), float(p[1])) for p in pr) - 1.0
            yaw = math.atan2(t[1], t[0])
            top = zs[k] - THICK + 0.02
            c = C[k] - t * sg * 0.2
            if top > zg + 0.2:
                g.box("det_concrete", (c[0], c[1], zg), (0.9, W, top - zg), yaw=yaw, tile=3.0, group="phys")
            for a in (-1, 1):
                q = C[k] + nn * a * (hw[k] + EDGE - 0.15) + t * sg * 2.6
                zq = min(B.ground(float(p[0]), float(p[1])) for p in (q + nn * a, C[k] + nn * a * (W / 2 + 0.6))) - 1.2
                zq = min(zq, zs[k] - 2.0)
                low = joined([q + t * sg * m_ for m_ in (-2.5, 0.0, 2.5)], np.full(3, zs[k])).any()
                g.box("det_concrete", (q[0], q[1], zq), (5.6, 0.35, zs[k] + (-0.3 if low else 0.1) - zq), yaw=yaw, tile=3.0, group="phys")
        # piers: every ~22 m, moved up to 40 % of a span so none stands on the road under it
        Ld = s[-1]
        nsp = max(1, int(math.ceil(Ld / 22.0)))
        n_p = 0
        for q in range(1, nsp):
            s0, sp = Ld * q / nsp, Ld / nsp
            best = None
            for ds in np.arange(-0.4, 0.41, 0.05) * sp:
                k = int(np.argmin(np.abs(s - s0 - ds)))
                c = C[k]
                free = min(free_of_low(c + N[k] * o) for o in (-hw[k] * 0.7, 0, hw[k] * 0.7))
                zu = zs[k] - THICK - B.ground(float(c[0]), float(c[1]))
                sc = min(free, 3.0) - abs(ds) / sp
                if free > 0.8 and zu > 2.0 and (best is None or sc > best[0]):
                    best = (sc, c, k)
            if best is None:
                continue
            _, c, k = best
            top = zs[k] - THICK
            yaw = math.atan2(T[k][1], T[k][0])
            g.box("det_concrete", (c[0], c[1], top - 0.75), (1.1, 2 * hw[k] - 0.5, 0.77), yaw=yaw, tile=3.0, group="phys",
                  bottom=True)
            for o in ((-0.6, 0.6) if hw[k] < 5.2 else (-0.68, 0.0, 0.68)):
                p = c + N[k] * hw[k] * o
                zg = B.ground(float(p[0]), float(p[1])) - 0.8
                g.box("det_concrete", (p[0], p[1], zg), (0.8, 0.8, top - 0.7 - zg), yaw=yaw, tile=3.0, group="phys")
            n_p += 1
        n += 1
        zl = float(np.asarray(B.cz, float)[lw].min()) if len(lw) else float("nan")
        log("loop deck at (%.0f, %.0f): %.0f m, deck %.1f - %.1f m, %d piers; the road under it %.1f m at the lowest" % (
            d["at"][0], d["at"][1], s[-1], zs.min(), zs.max(), n_p, zl))
    B.notes["loop_decks"] = n
    return n


def _twin(S, d, C, N, zs, hw, sg, base):
    """v101: how wide the kerb strip can be on side sg of deck d, and how much narrower its asphalt: a second deck close beside
    it at the same height (the two carriageways of road 8, of Veszprem's ring) had its kerb, rails and wing walls
    standing on this one's lane. -> (strip width per sample, the asphalt's loss per sample)"""
    eo, cut = np.full(len(C), EDGE), np.zeros(len(C))
    for o in S.get("decks") or ():
        if o is d or o.get("z") is None:
            continue
        P, zo = np.asarray(o["P"], float), np.asarray(o["z"], float)
        if np.hypot(*(P.mean(0) - C.mean(0))) > 400.0:
            continue
        for k in range(len(C)):
            best = None
            for j in range(len(P) - 1):
                u = P[j + 1] - P[j]
                t = float(np.clip((C[k] - P[j]) @ u / max(float(u @ u), 1e-9), 0, 1))
                q = P[j] + t * u
                r = float(np.hypot(*(q - C[k])))
                if best is None or r < best[0]:
                    best = (r, q, zo[j] + (zo[j + 1] - zo[j]) * t - base)
            r, q, z = best
            if (q - C[k]) @ N[k] * sg <= 0.5 * r or abs(z - zs[k]) > 1.5:
                continue
            g = r - hw[k] - o["w"] / 2                        # (from asphalt to asphalt)
            if g < 2 * EDGE:
                eo[k] = min(eo[k], max(0.2, g / 2 - 0.02))
                cut[k] = max(cut[k], min(0.22 - g / 2, hw[k] * 0.3), 0.0)
    if (eo < EDGE).any():                                       # (no notch where the other one ends a little earlier)
        eo = np.array([eo[max(0, k - 2):k + 3].min() for k in range(len(eo))])
        cut = np.array([cut[max(0, k - 2):k + 3].max() for k in range(len(cut))])
    return eo, cut


def build(B, S, rail=None):
    import roadnet as NET
    g = B.g
    base = float(B.c.get("base", 0.0))
    # what must stay clear of the piers: every street sample, every track
    OP, OH = [np.c_[S["sx"], S["sy"]]], [np.asarray(S["shw"], float)]
    for t in (rail or {}).get("tracks") or ():
        OP.append(np.asarray(t["P"], float))
        OH.append(np.full(len(t["P"]), 2.6))
    OP, OH = np.vstack(OP), np.concatenate(OH)
    n_d = n_p = 0
    for d in S.get("decks") or ():
        if d.get("z") is None:
            continue
        D = np.asarray(d["P"], float)
        L = _arc(D)
        s = np.linspace(0, L[-1], max(4, int(L[-1] / 2.0) + 1))
        C = np.c_[np.interp(s, L, D[:, 0]), np.interp(s, L, D[:, 1])]
        zs = np.interp(s, L, d["z"]) - base + NET.LIFT
        T = np.gradient(C, axis=0)
        T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
        N = np.c_[-T[:, 1], T[:, 0]]
        # exactly onto the asphalt of the two streets: height and width
        ends = []
        for k, sg in ((0, -1.0), (-1, 1.0)):
            q = C[k] + T[k] * sg * 0.4
            dz = float(NET.height(B, S, q[None])[0]) - zs[k]
            hit = np.hypot(S["sx"] - C[k, 0], S["sy"] - C[k, 1])
            j = int(np.argmin(hit))
            ends += [dz if abs(dz) < 0.8 else 0.0, float(S["shw"][j]) if hit[j] < 3.0 else d["w"] / 2]
            if abs(dz) > 0.15:
                print("[track] bridge %s: its end stood %.2f m off the street" % (d["ids"], dz))
        ez = min(15.0, s[-1] / 2)
        zs = zs + ends[0] * np.clip(1 - s / ez, 0, 1) + ends[2] * np.clip(1 - (s[-1] - s) / ez, 0, 1)
        hw = ends[1] + (ends[3] - ends[1]) * s / s[-1]
        # the asphalt, 1.2 m onto the streets at both ends, 1.5 cm under theirs
        Ce = np.vstack([C[0] - T[0] * 1.2, C, C[-1] + T[-1] * 1.2])
        Ne = np.vstack([N[0], N, N[-1]])
        g0, g1 = (zs[1] - zs[0]) / (s[1] - s[0]), (zs[-1] - zs[-2]) / (s[-1] - s[-2])
        ze = np.r_[zs[0] - g0 * 1.2 - 0.02, zs, zs[-1] + g1 * 1.2 - 0.02]
        ze[1] -= 0.012
        ze[-2] -= 0.012
        tw = {sg: _twin(S, d, C, N, zs, hw, sg, base) for sg in (1.0, -1.0)}
        hs = {sg: hw - tw[sg][1] for sg in (1.0, -1.0)}
        if (tw[1.0][0] < EDGE).any() or (tw[-1.0][0] < EDGE).any():
            B.notes["twin_decks"] = B.notes.get("twin_decks", 0) + 1
        se = np.r_[0.0, s + 1.2, s[-1] + 2.4]
        he = {sg: np.r_[hs[sg][0], hs[sg], hs[sg][-1]] for sg in (1.0, -1.0)}
        for a, b, sg in ((1.0, 0.5, 1.0), (0.5, 0.0, 1.0), (0.0, -0.5, -1.0), (-0.5, -1.0, -1.0)):
            _strip(g, NET.MAT, Ce + Ne * (he[sg] * a)[:, None], Ce + Ne * (he[sg] * b)[:, None], ze, ze, se, "road",
                   world=NET.TEX_M, up=True)
        if d["cls"] in ("primary", "secondary", "tertiary") or d["w"] > 5.5:
            _paint(g, C, N, zs, s, hs[1.0] - 0.25, 0.12)
            _paint(g, C, N, zs, s, 0.25 - hs[-1.0], 0.12)
            nl = d["lanes"] if d["lanes"] in (2, 3, 4) else (1 if d["oneway"] and d["w"] < 6.5 else 2)
            for q in range(1, nl):
                _paint(g, C, N, zs, s, (hs[1.0] + hs[-1.0]) * q / nl - hs[-1.0], 0.12, None if nl == 4 and q == 2 else (3.0, 6.0))
        for sg in (1.0, -1.0):
            eo = tw[sg][0]

            def at(o):
                return C + N * (sg * (hs[sg] + o))[:, None]
            e0, e1 = at(0.0), at(eo)
            _strip(g, "det_concrete", e0, at(0.02), zs - 0.05, zs + 0.12, s)                  # kerb
            _strip(g, "det_concrete", at(0.02), e1, zs + 0.12, zs + 0.12, s, "phys", up=True)  # edge beam top
            _strip(g, "det_concrete", e1, e1, zs + 0.12, zs - 0.48, s)                        # its face
            _strip(g, "det_concrete", e1, at(-0.15), zs - 0.48, zs - 0.48, s)                 # soffit of the overhang
            _strip(g, "det_concrete", at(-0.15), at(-0.15), zs - 0.48, zs - THICK, s)         # outer girder
            _rail_w(g, at(np.minimum(0.32, eo - 0.02)), N * sg, zs + 0.1)
            if (eo < EDGE - 0.1).any():                        # (no railing for walkers between two carriageways)
                continue
            rp = at(EDGE - 0.12)                                                              # railing
            for h in (1.12, 0.75, 0.42):
                g.tube("det_metal", np.c_[rp, zs + 0.1 + h], 0.028, sides=4)
            for q in range(len(s)):
                g.box("det_metal", (rp[q][0], rp[q][1], zs[q] + 0.1), (0.05, 0.05, 1.12), uv_full=True)
        _strip(g, "det_concrete", C + N * (hw - 0.15)[:, None], C - N * (hw - 0.15)[:, None], zs - THICK, zs - THICK, s)
        # abutments: a wall across under each end, wing walls back along the embankment
        for k, sg in ((0, -1.0), (-1, 1.0)):
            t, n = T[k], N[k]
            W = 2 * (hw[k] + EDGE)
            pr = [C[k] + n * (W / 2) * a - t * sg * 1.2 for a in (-1, -0.5, 0, 0.5, 1)]
            zg = min(B.ground(float(p[0]), float(p[1])) for p in pr) - 1.0
            yaw = math.atan2(t[1], t[0])
            top = zs[k] - THICK + 0.02
            c = C[k] - t * sg * 0.2
            if top > zg + 0.2:
                g.box("det_concrete", (c[0], c[1], zg), (0.9, W, top - zg), yaw=yaw, tile=3.0, group="phys")
            for a in (-1, 1):
                q = C[k] + n * a * (hw[k] + EDGE - 0.15) + t * sg * 2.6
                zq = min(B.ground(float(p[0]), float(p[1])) for p in (q + n * a, C[k] + n * a * (W / 2 + 0.6))) - 1.2
                zq = min(zq, zs[k] - 2.0)
                # (v101: its top under the asphalt where a carriageway runs there: the other deck's, a junction's mouth)
                low = tw[float(a)][0][k] < EDGE - 0.05 or \
                    (NET.field_at(S, np.array([q + t * sg * m_ for m_ in (-2.5, 0.0, 2.5)])) < 0.4).any()
                g.box("det_concrete", (q[0], q[1], zq), (5.6, 0.35, zs[k] + (-0.3 if low else 0.1) - zq), yaw=yaw, tile=3.0, group="phys")
        # piers: every ~24 m, up to 40 % of a span aside so none stands on a road or a track
        Ld = s[-1]
        nsp = max(1, int(math.ceil(Ld / 24.0)))
        try:
            import landmarks_v100 as LV_
            if LV_.own_piers(d["ids"]):                    # Veszprem's viaduct stands on its arches
                nsp = 1
        except ImportError:
            pass
        for q in range(1, nsp):
            s0, sp = Ld * q / nsp, Ld / nsp
            best = None
            for ds in np.arange(-0.4, 0.41, 0.05) * sp:
                c = np.array([np.interp(s0 + ds, s, C[:, 0]), np.interp(s0 + ds, s, C[:, 1])])
                k = int(np.argmin(np.abs(s - s0 - ds)))
                free = min(float((np.hypot(*(OP - (c + N[k] * o)).T) - OH).min()) for o in (-hw[k] * 0.6, 0, hw[k] * 0.6))
                if hasattr(B, "road_dist"):            # v101: nor on the loop road (a deck over it)
                    free = min([free] + [B.road_dist(float((c + N[k] * o)[0]), float((c + N[k] * o)[1])) - B.hw
                                         for o in (-hw[k] * 0.6, 0, hw[k] * 0.6)])
                zu = zs[k] - THICK - B.ground(float(c[0]), float(c[1]))
                sc = min(free, 3.0) - abs(ds) / sp
                if free > 1.3 and zu > 2.0 and (best is None or sc > best[0]):
                    best = (sc, c, k)
            if best is None:
                continue
            _, c, k = best
            top = zs[k] - THICK
            yaw = math.atan2(T[k][1], T[k][0])
            g.box("det_concrete", (c[0], c[1], top - 0.75), (1.1, 2 * hw[k] - 0.5, 0.77), yaw=yaw, tile=3.0, group="phys",
                  bottom=True)
            for o in ((-0.6, 0.6) if hw[k] < 5.2 else (-0.68, 0.0, 0.68)):
                p = c + N[k] * hw[k] * o
                zg = B.ground(float(p[0]), float(p[1])) - 0.8
                g.box("det_concrete", (p[0], p[1], zg), (0.8, 0.8, top - 0.7 - zg), yaw=yaw, tile=3.0, group="phys")
            n_p += 1
        n_d += 1
    n_r = 0
    for t in (rail or {}).get("tracks") or ():
        if not t.get("rail_bridge") or not t.get("over"):
            continue
        P = np.asarray(t["P"], float)
        z = np.asarray(t["z"], float) - base
        s = _arc(P)
        T = np.gradient(P, axis=0)
        T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
        N = np.c_[-T[:, 1], T[:, 0]]
        for sg in (1.0, -1.0):
            e = P + N * sg * 2.35
            _strip(g, "det_concrete", e, e, z - 0.25, z - 1.35, s)
            _strip(g, "det_concrete", P + N * sg * 2.0, e, z - 0.62, z - 0.25, s)
            for h in (0.45, 0.85):
                g.tube("det_metal", np.c_[e, z - 0.25 + h], 0.03, sides=4)
            for q in range(len(P)):
                g.box("det_metal", (e[q][0], e[q][1], z[q] - 0.3), (0.06, 0.06, 0.92), uv_full=True)
        _strip(g, "det_concrete", P + N * 2.35, P - N * 2.35, z - 1.35, z - 1.35, s)
        for k in (0, -1):
            zg = min([B.ground(float(q[0]), float(q[1])) for q in [P[k]] + list(t["over"])]) - 0.5
            if z[k] - 1.3 > zg:
                g.box("det_concrete", (P[k][0], P[k][1], zg), (1.0, 6.5, z[k] - 1.3 - zg), yaw=math.atan2(T[k][1], T[k][0]),
                      tile=3.0, group="phys")
        n_r += 1
    B.notes["auto_bridges"] = n_d
    B.notes["bridge_piers"] = n_p
    B.notes["rail_bridges"] = n_r
