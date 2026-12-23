"""
dual.py - dual carriageways (2 x 2 lanes, e.g. road 8 Herend - Marko) built as ONE road, not as two unrelated streets.

OSM has them as two one-way lines cut into dozens of pieces, with straight runs between a few points, lane counts that
change at every junction (so the width jumped 8 -> 13 m and back) and heights solved apart (the two sides stood up to
2.7 m from each other). Here both sides hang on one smooth axis: same height, same width, a median of constant width.

  python dual.py                 (once, offline) cache_shared/dual.json <- OSM one-way pairs + the LiDAR terrain model.
                                 Every region of the merged map reads the same file, so the road meets itself at a seam.
  apply(ways)                    end of streets.prepare: the lines and widths; slip roads' ends follow
  pins(S, mask, z)               the heights
  rails(B, S)                    the guardrail down the median
"""
import json
import math
import os

import numpy as np

import trackcfg as TC

HERE = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(HERE, "cache_shared", "dual.json")
W = 10.0               # m, one carriageway (2 lanes, with the map's wider roads)
SEP = 12.8             # m between the two centre lines at least: a median of 2.8 m
TAPER = 170.0          # m over which the two sides part where the road becomes a dual one
DS = 4.0
L_LINE = 45.0          # m, smoothing length of the line ...
L_SEP = 90.0           # ... of the distance between the sides ...
L_Z = 85.0             # ... and of the heights


def _arc(P):
    return np.r_[0.0, np.cumsum(np.hypot(*np.diff(np.asarray(P, float), axis=0).T))]


def _smooth(y, w, length, ds=DS):
    """least squares: near y (weights w), bending penalised; length: features shorter than about 6x this go"""
    y = np.asarray(y, float)
    m, lam = len(y), (length / ds) ** 4
    d0 = np.asarray(w, float).copy()                       # lam * D'D + diag(w): five diagonals
    d1, d2 = np.zeros(m), np.zeros(m)
    for k in range(m - 2):
        d0[k] += lam
        d0[k + 1] += 4 * lam
        d0[k + 2] += lam
        d1[k] -= 2 * lam
        d1[k + 1] -= 2 * lam
        d2[k] += lam
    x = (w[:, None] * y) if y.ndim == 2 else (w * y)[:, None]
    x = x.copy()
    D, a1, a2 = np.zeros(m), np.zeros(m), np.zeros(m)      # LDL'
    for k in range(m):
        D[k] = d0[k] - (a1[k - 1] ** 2 * D[k - 1] if k > 0 else 0) - (a2[k - 2] ** 2 * D[k - 2] if k > 1 else 0)
        a1[k] = (d1[k] - (a1[k - 1] * a2[k - 1] * D[k - 1] if k > 0 else 0)) / D[k]
        a2[k] = d2[k] / D[k]
        if k > 0:
            x[k] -= a1[k - 1] * x[k - 1]
        if k > 1:
            x[k] -= a2[k - 2] * x[k - 2]
    x /= D[:, None]
    for k in range(m - 2, -1, -1):
        x[k] -= a1[k] * x[k + 1]
        if k + 2 < m:
            x[k] -= a2[k] * x[k + 2]
    return x if y.ndim == 2 else x[:, 0]


def _normal(P):
    t = np.gradient(P, axis=0)
    t /= np.maximum(np.hypot(*t.T), 1e-9)[:, None]
    return np.c_[-t[:, 1], t[:, 0]]


def _near(P, Q):
    """for points Q: (arc length, distance) of the nearest place on the polyline P"""
    P, Q = np.asarray(P, float), np.asarray(Q, float).reshape(-1, 2)
    L = _arc(P)
    a, u = P[:-1], np.diff(P, axis=0)
    uu = np.maximum((u * u).sum(1), 1e-9)
    s, d = np.zeros(len(Q)), np.zeros(len(Q))
    for k, q in enumerate(Q):
        t = np.clip(((q - a) * u).sum(1) / uu, 0, 1)
        e = np.hypot(*(a + u * t[:, None] - q).T)
        j = int(e.argmin())
        s[k], d[k] = L[j] + t[j] * (L[j + 1] - L[j]), e[j]
    return s, d


# ------------------------------------------------------------------------------------------------ offline
def build(elements, to_local, height, log=print):
    """-> [dict(P (n, 2) axis, sep, z, ways {id: side}, bridge ids)]"""
    W_ = {}
    for e in elements:
        t = e.get("tags", {})
        g = [p for p in (e.get("geometry") or []) if p]
        if e.get("type") == "way" and t.get("highway") in ("motorway", "trunk", "primary") and t.get("oneway") == "yes" \
                and t.get("junction") not in ("roundabout", "circular") and len(g) >= 2:
            X, Y = to_local(np.array([p["lon"] for p in g]), np.array([p["lat"] for p in g]))
            W_[int(e["id"])] = dict(P=np.c_[X, Y], bridge=t.get("bridge") not in (None, "no"),
                                    ref=t.get("ref", ""), a=(g[0]["lon"], g[0]["lat"]), b=(g[-1]["lon"], g[-1]["lat"]))
    start = {}
    for i, w in W_.items():
        start.setdefault(w["a"], []).append(i)
    has_prev = set()
    nxt = {}
    for i, w in W_.items():
        best = None
        for j in start.get(w["b"], ()):
            if j == i or W_[j]["ref"] != w["ref"]:
                continue
            u, v = w["P"][-1] - w["P"][-2], W_[j]["P"][1] - W_[j]["P"][0]
            c = float(u @ v) / max(np.hypot(*u) * np.hypot(*v), 1e-9)
            if c > 0.7 and (best is None or c > best[0]):
                best = (c, j)
        if best and best[1] not in has_prev:
            nxt[i] = best[1]
            has_prev.add(best[1])
    chains = []
    for i in W_:
        if i in has_prev:
            continue
        ids = [i]
        while ids[-1] in nxt and nxt[ids[-1]] not in ids:
            ids.append(nxt[ids[-1]])
        P = np.vstack([W_[ids[0]]["P"]] + [W_[j]["P"][1:] for j in ids[1:]])
        if _arc(P)[-1] > 1200.0:
            chains.append((ids, P))
    out, used = [], set()
    for a in range(len(chains)):
        for b in range(a + 1, len(chains)):
            if a in used or b in used:
                continue
            (ia, Pa), (ib, Pb) = chains[a], chains[b]
            L = _arc(Pa)
            s = np.linspace(0.0, L[-1], int(L[-1] / DS) + 1)
            A = np.c_[np.interp(s, L, Pa[:, 0]), np.interp(s, L, Pa[:, 1])]
            Lb = _arc(Pb)
            sb, d = _near(Pb, A)
            Q = np.c_[np.interp(sb, Lb, Pb[:, 0]), np.interp(sb, Lb, Pb[:, 1])]
            ok = d < 40.0
            # the longest stretch side by side, the other line running backwards
            best, k = (0, 0), 0
            while k < len(ok):
                if not ok[k]:
                    k += 1
                    continue
                j = k
                while j + 1 < len(ok) and ok[j + 1] and sb[j + 1] <= sb[j] + 1.0:
                    j += 1
                if j - k > best[1] - best[0]:
                    best = (k, j)
                k = j + 1
            k, j = best
            if (j - k) * DS < 1200.0:
                continue
            used |= {a, b}
            A, Q, d = A[k:j + 1], Q[k:j + 1], d[k:j + 1]
            C = (A + Q) / 2
            Lc = _arc(C)
            s = np.arange(0.0, Lc[-1], DS)
            C = np.c_[np.interp(s, Lc, C[:, 0]), np.interp(s, Lc, C[:, 1])]
            raw = np.interp(s, Lc, d)
            m = len(C)
            w = np.ones(m)
            w[[0, -1]] = 1e5
            ax = _smooth(C, w, L_LINE)
            log("dual carriageway %s .. %s: %.1f km, sides %.1f-%.1f m apart, line moved up to %.2f m" % (
                ia[0], ib[0], s[-1] / 1000, raw.min(), raw.max(), np.hypot(*(ax - C).T).max()))
            sep = np.maximum(_smooth(np.maximum(raw, SEP), np.ones(m), L_SEP), SEP)
            meet0, meet1 = raw[0] < 4.0, raw[-1] < 4.0         # (the two sides come out of one road there)
            for m_, q in ((meet0, s), (meet1, s[-1] - s)):
                if m_:
                    t = np.clip(q / TAPER, 0, 1)
                    sep = sep * t * t * (3 - 2 * t)
            # heights: the ground at both sides and the middle; not under a bridge, where the model has the valley
            n = _normal(ax)
            h = [np.asarray(height(ax + n * o), float) for o in (-4.0, 0.0, 4.0)]
            z0 = np.mean(h, 0)
            wz = np.ones(m)
            for i in ia + ib:
                if W_[i]["bridge"]:
                    sa, da = _near(ax, W_[i]["P"])
                    if da.min() > 60.0:
                        continue
                    wz[(s > sa.min() - 25.0) & (s < sa.max() + 25.0)] = 0.0
            z = _smooth(z0, np.maximum(wz, 1e-6), L_Z)
            log("  heights: moved %+.2f..%+.2f m off the ground (bridges left out), steepest %.1f %%, sharpest crest 1/R %.5f" % (
                ((z - z0)[wz > 0]).min(), ((z - z0)[wz > 0]).max(), 100 * np.abs(np.gradient(z, DS)).max(), np.abs(np.diff(z, 2)).max() / DS ** 2))
            sides = {}
            for ids, sg in ((ia, -1.0), (ib, 1.0)):            # traffic keeps right: the side that runs along the axis is right of it
                for i in ids:
                    sa, da = _near(ax, W_[i]["P"])
                    if np.median(da) < 40.0:
                        sides[i] = sg
            out.append(dict(P=ax.round(3).tolist(), sep=sep.round(3).tolist(), z=z.round(3).tolist(), ways={str(k_): v_ for k_, v_ in sides.items()},
                            meet=[bool(meet0), bool(meet1)]))
    return out


def main():
    import glob
    from pyproj import Transformer
    els, seen = [], set()
    for f in sorted(glob.glob(os.path.join(HERE, "cache_*", "osm_area.json"))):
        for e in json.load(open(f, encoding="utf-8")).get("elements", []):
            if e.get("type") == "way" and e["id"] not in seen and (e.get("tags") or {}).get("highway"):
                seen.add(e["id"])
                els.append(e)
    import trackcfg
    T = trackcfg.TRACKS["bakony2"] if hasattr(trackcfg, "TRACKS") else trackcfg.T
    ox, oy = T["world_origin"]
    utm = Transformer.from_crs(4326, __import__("trackcfg").CRS, always_xy=True)
    back = Transformer.from_crs(__import__("trackcfg").CRS, 4326, always_xy=True)
    # the LiDAR terrain model, with build_track's own reader
    src = open(os.path.join(HERE, "build_track.py"), encoding="utf-8").read()
    src = src[src.index("class LidarDtm"):src.index("def clip_to_seam")]
    ns = dict(np=np, os=os, log=print)
    exec(src, ns)

    class Nothing:
        def sample(self, lon, lat):
            return np.zeros(np.shape(lon))
    dem = ns["LidarDtm"](os.path.join(HERE, "cache_ajka", "lechner", "Veszprem_DTM_25m_opendata_V1.tif"), 23700, Nothing())
    dem.w = (dem.w > 0).astype(np.float32)

    def height(Q):
        lon, lat = back.transform(Q[:, 0] + ox, Q[:, 1] + oy)
        return dem.sample(np.asarray(lon), np.asarray(lat))

    def to_local(lon, lat):
        x, y = utm.transform(lon, lat)
        return np.asarray(x) - ox, np.asarray(y) - oy
    R = build(els, to_local, height)
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    json.dump(R, open(FILE, "w"))
    print(len(R), "dual carriageways ->", FILE)


# ------------------------------------------------------------------------------------------------ in a build
_C = None


def corridors():
    global _C
    if _C is None:
        _C = []
        if os.path.exists(FILE):
            for c in json.load(open(FILE)):
                P = np.array(c["P"])
                _C.append(dict(P=P, n=_normal(P), L=_arc(P), sep=np.array(c["sep"]), z=np.array(c["z"]),
                               ways={int(k): float(v) for k, v in c["ways"].items()}, meet=c["meet"]))
        f2 = os.path.join(HERE, "cache_shared", "dual_ring.json")       # v102: Veszprem's ring (bridges/v102/mkring.py)
        if os.path.exists(f2):
            for c in json.load(open(f2)):
                P = np.array(c["P"])
                _C.append(dict(P=P, n=_normal(P), L=_arc(P), sep=np.array(c["sep"]), z=np.array(c["z"]), ring_road=True,
                               ways={int(k): float(v) for k, v in c["ways"].items()}, meet=c["meet"]))
        # a region's own divided roads (the Balaton map: dual_bal_fured.json, the form of dual.json); after the shared ones, so that
        # the numbers in dual_clear.json stay
        f3 = os.path.join(HERE, "cache_shared", "dual_%s.json" % os.environ.get("TRACK", "-"))
        if os.path.exists(f3):
            for c in json.load(open(f3)):
                P = np.array(c["P"])
                _C.append(dict(P=P, n=_normal(P), L=_arc(P), sep=np.array(c["sep"]), z=np.array(c["z"]),
                               ways={int(k): float(v) for k, v in c["ways"].items()}, meet=c["meet"]))
        # v101: a road under a dual carriageway's bridge needs it this much higher than the elevation model has it
        # (cache_shared/dual_clear.json: corridor, arc s, dz, half length r; a smooth hump, the same in every region)
        fc = os.path.join(os.path.dirname(FILE), "dual_clear.json")
        if os.path.exists(fc):
            for b in json.load(open(fc, encoding="utf-8")):
                c = _C[int(b["corridor"])]
                t = np.clip(1.0 - np.abs(c["L"] - float(b["s"])) / float(b["r"]), 0.0, 1.0)
                c["z"] = c["z"] + float(b["dz"]) * t * t * (3 - 2 * t)
    return _C


def _pos(c, s, off):
    """points at arc s, off metres to the left of the axis"""
    f = lambda v: np.interp(s, c["L"], v)                       # noqa: E731
    P = np.c_[f(c["P"][:, 0]), f(c["P"][:, 1])]
    n = np.c_[f(c["n"][:, 0]), f(c["n"][:, 1])]
    n /= np.maximum(np.hypot(*n.T), 1e-9)[:, None]
    return P + n * np.asarray(off)[:, None]


def _ease(c, s):
    """1 inside the corridor, 0 at an end where the two sides just leave it (the map's edge)"""
    r = np.ones(len(s))
    for m, q in zip(c["meet"], (s, c["L"][-1] - s)):
        if not m:
            t = np.clip(q / 60.0, 0, 1)
            r = r * t * t * (3 - 2 * t)
    return r


def apply(ways, log=print):
    old, n = [], 0
    for c in corridors():
        for w in ways:
            sd = c["ways"].get(w["id"])
            if sd is None or len(w["P"]) < 2:
                continue
            P0 = np.asarray(w["P"], float)
            s, _ = _near(c["P"], P0)
            s = np.maximum.accumulate(s) if s[-1] > s[0] else np.minimum.accumulate(s)
            P = _pos(c, s, sd * np.interp(s, c["L"], c["sep"]) / 2)
            e = _ease(c, s)[:, None]
            P = P0 + (P - P0) * e
            keep = np.r_[True, np.hypot(*np.diff(P, axis=0).T) > 0.3]
            keep[-1] = True
            old.append((P0, P - P0))
            w["P"], w["w"], w["lanes"], w["dual"] = P[keep], W, 2, True
            n += 1
    if not old:
        return
    A, D = np.vstack([a for a, _ in old]), np.vstack([d for _, d in old])
    k = 0
    for w in ways:                                              # the slip roads: their ends go along
        if w.get("dual") or w.get("aux") or len(w["P"]) < 2 or w["cls"] == "cycleway":
            continue
        P = np.asarray(w["P"], float).copy()
        if ((P.max(0) < A.min(0) - 5) | (P.min(0) > A.max(0) + 5)).any():
            continue
        for e in (0, -1):
            d = np.hypot(*(A - P[e]).T)
            j = int(d.argmin())
            if d[j] > 2.6 or np.hypot(*D[j]) < 0.05:
                continue
            L = _arc(P)
            q = L if e == 0 else L[-1] - L
            t = np.clip(1.0 - q / min(40.0, max(L[-1], 1.0)), 0, 1)
            P += D[j] * (t * t * (3 - 2 * t))[:, None]
            k += 1
        w["P"] = P
    log("dual carriageways: %d street pieces on a common line, moved up to %.1f m; %d ends of slip roads with them" % (
        n, np.hypot(*D.T).max(), k))


def heights(P):
    """(height, inside: well within a corridor) of points near an axis"""
    P = np.asarray(P, float).reshape(-1, 2)
    z, ok = np.zeros(len(P)), np.zeros(len(P), bool)
    for c in corridors():
        s, d = _near(c["P"], P)
        k = (d < 30.0) & (s > (-1.0 if c["meet"][0] else 30.0)) & (s < c["L"][-1] - (-1.0 if c["meet"][1] else 30.0))
        k &= d < np.interp(s, c["L"], c["sep"]) / 2 + 8.0       # (at the end itself: not the streets beside it)
        z[k], ok[k] = np.interp(s[k], c["L"], c["z"]), True
    return z, ok


def pins(S, mask, z, log=print):
    """the heights of both sides; the decks on the way (a viaduct) get theirs here too"""
    mask, z = np.array(mask, bool), np.array(z, float)
    a, n = 0, 0
    for w in S["ways"]:
        b = a + len(w["P"])
        if w.get("dual") or w.get("aux"):
            h, ok = heights(w["P"])
            z[a:b] = np.where(ok, h, z[a:b])
            mask[a:b] |= ok
            n += int(ok.sum())
        a = b
    nd = 0
    for d in S.get("decks") or ():
        if (d.get("way") or {}).get("dual"):
            h, ok = heights(d["P"])
            if ok.all():
                d["z_fixed"] = h
                nd += 1
    if n:
        log("dual carriageways: %d samples at the common height, %d decks" % (n, nd))
    return mask, z


def road_z(B, P):
    """the road's height beside points P in the build's own heights, or None where P is not all along a dual road"""
    h, ok = heights(P)
    return h - float(B.c.get("base", 0.0)) if len(h) and ok.all() else None


def across(P):
    """(distance from the axis, the sides' distance from each other) at points P; distance inf away from any axis"""
    P = np.asarray(P, float).reshape(-1, 2)
    d, sep = np.full(len(P), np.inf), np.zeros(len(P))
    for c in corridors():
        s, q = _near(c["P"], P)
        k = q < d
        d[k], sep[k] = q[k], np.interp(s[k], c["L"], c["sep"])
    return d, sep


def side(i):
    """-1: way i runs along the axis, +1: against it"""
    return next((c["ways"][i] for c in corridors() if i in c["ways"]), 0.0)


def axis(P):
    """the points of the axis nearest to P, and which corridor"""
    P = np.asarray(P, float).reshape(-1, 2)
    Q, i, best = P.copy(), np.full(len(P), -1), np.full(len(P), np.inf)
    for j, c in enumerate(corridors()):
        s, q = _near(c["P"], P)
        k = q < best
        Q[k], i[k], best[k] = _pos(c, s[k], np.zeros(int(k.sum()))), j, q[k]
    return Q, i


def rails(B, S, rail):
    """the double-sided guardrail down the middle of a median: straight along the axis, its height the road's.
    -> (metres, test(point): is that median mine?)"""
    cs = corridors()
    n_m = 0.0
    ways = [np.asarray(w["P"], float) for w in S["ways"] if w.get("dual")]
    if not ways or not cs:
        return 0.0, lambda p: False
    A = np.vstack(ways)
    base = float(B.c.get("base", 0.0))
    O = [np.asarray(w["P"], float) for w in S["ways"] if not w.get("dual") and not w.get("aux") and len(w["P"]) and
         w.get("cls") not in ("footway", "path", "cycleway", "track", "steps")]
    others = np.vstack(O) if O else np.zeros((0, 2))
    n_j = 0.0
    for c in cs:
        s = np.arange(0.0, c["L"][-1], 4.0)
        C = _pos(c, s, np.zeros(len(s)))
        d = [np.hypot(*(A - p).T).min() if len(A) else 1e9 for p in C]
        sep = np.interp(s, c["L"], c["sep"])
        gap = sep - W
        ok = (np.array(d) < 12.0)
        ok &= np.array([min([1e9] + [float(np.hypot(*(np.asarray(k["P"]) - p).T).min()) for k in S.get("decks") or ()]) > 14.0 for p in C])
        near = ok & (gap > 1.4)
        nrm = _pos(c, s, np.ones(len(s))) - C
        z = np.interp(s, c["L"], c["z"]) - base
        # v101: where the two carriageways part (the median still narrow and widening, or paved: the hatched nose at
        # road 8's start east of Ajka, Street View 2026) a concrete barrier, the W-beam only on the full-width median;
        # not where a street crosses or meets the median
        paved = np.array([B.sidx.edge_dist(float(p[0]), float(p[1])) <= 0.5 for p in C]) if getattr(B, "sidx", None) \
            else np.zeros(len(s), bool)
        taper = np.abs(np.gradient(sep, s)) > 0.004 if len(s) > 1 else np.zeros(len(s), bool)
        # (a wide grass median that only changes its width, as at Marko, keeps the W-beam: the driver, v100 point 1)
        tap = ok & (gap > 0.7) & (paved | (taper & (gap < 2.85)))
        if tap.any() and len(others):
            tap &= np.array([np.hypot(*(others - p).T).min() > 15.0 for p in C])
        n_j += _runs(tap, lambda q: _jersey(B, C[q], nrm[q], z[q]), min_len=20.0)
        near &= ~paved & ~tap
        if TC.T.get("main_roads"):                             # v102: at a crossing the rail ends 10 m before it, not at the edge of the lane
            k = 0
            while k < len(s):
                if near[k]:
                    k += 1
                    continue
                j = k
                while j + 1 < len(s) and not near[j + 1]:
                    j += 1
                if k > 0 and j + 1 < len(s) and 2 <= j - k + 1 <= 15 and paved[k:j + 1].sum() >= 2:
                    near[max(k - 3, 0):k] = False
                    near[j + 1:j + 4] = False
                    j += 3
                k = j + 1
        k = 0
        while k < len(s):
            if not near[k]:
                k += 1
                continue
            j = k
            while j + 1 < len(s) and near[j + 1]:
                j += 1
            if (j - k) * 4.0 >= 20.0:
                q = slice(k, j + 1)
                n_m += rail(B, S, C[q] - nrm[q] * 0.13, nrm[q], z[q])
                rail(B, S, C[q] + nrm[q] * 0.13, -nrm[q], z[q])
            k = j + 1

    B.notes["median_concrete_barrier_m"] = int(n_j)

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


if __name__ == "__main__":
    main()
