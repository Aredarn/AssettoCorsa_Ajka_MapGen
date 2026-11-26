"""
water.py - lakes, ponds and streams of the map (OSM natural=water / waterway): Torna, Csinger-patak, Szeles-viz,
Csonakazo-to...
  prepare()   lakes: level from the ground along the shore; streams: an even falling bed from the ground along the line
  terrain()   ground points: shores and lake beds, channels dug into the ground (not under roads and rails: culverts)
  masks       in_water() (no trees, houses' gardens...), bank() (no rock there), bed() (bare ground, no grass)
  plants()    reeds along the shores, bushes along the streams
  build()     water surfaces, headwalls and railings where a stream passes under a road
Everything is derived from OpenStreetMap (ODbL) and the elevation data; nothing is copied from other tracks.
"""
import math

import numpy as np

# bottom width, depth of the channel, depth of the water (m)
SIZE = {"Torna": (3.4, 1.5, 0.38), "Széles-víz": (2.4, 1.2, 0.28), "Csinger-patak": (2.2, 1.2, 0.25), "Csigere-patak": (2.2, 1.2, 0.28),
        "Padragi-víz": (2.0, 1.1, 0.25), "Kígyós-patak": (1.8, 1.0, 0.22), "Egres-patak": (1.8, 1.0, 0.22), "Kislődi-Torna": (2.2, 1.1, 0.26),
        "Nádas-ér": (1.6, 0.9, 0.2), "Malom-árok": (1.6, 1.0, 0.22)}
BY_KIND = {"river": (4.0, 1.6, 0.4), "canal": (2.0, 1.1, 0.3), "stream": (1.2, 0.85, 0.16), "ditch": (0.7, 0.6, 0.0), "drain": (0.7, 0.6, 0.0)}
STEP = 4.0
BANK = 1.4                                              # m out per m up
REACH = 280.0                                           # streams further from every road stay a line in the grass
ROAD_FREE = 2.7                                         # m from the asphalt the ground stays (kerb, footpath)


def _sm(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _xy(g, to_local):
    g = [q for q in (g or []) if q]
    if len(g) < 2:
        return None
    x, y = to_local(np.array([q["lon"] for q in g]), np.array([q["lat"] for q in g]))
    return np.c_[x, y]


def _rings(parts):
    """closed rings out of open pieces"""
    out, parts = [], [p for p in parts if p is not None and len(p) >= 2]
    while parts:
        r = parts.pop(0)
        grew = True
        while grew and np.hypot(*(r[0] - r[-1])) > 0.5:
            grew = False
            for k, q in enumerate(parts):
                if np.hypot(*(q[0] - r[-1])) < 0.5:
                    r = np.vstack([r, q[1:]])
                elif np.hypot(*(q[-1] - r[-1])) < 0.5:
                    r = np.vstack([r, q[::-1][1:]])
                else:
                    continue
                parts.pop(k)
                grew = True
                break
        if len(r) >= 4 and np.hypot(*(r[0] - r[-1])) < 0.5:
            out.append(r[:-1])
    return out


def _pava(z):
    """nearest non-increasing sequence"""
    v, w = [], []
    for q in z:
        v.append(float(q))
        w.append(1.0)
        while len(v) > 1 and v[-2] < v[-1]:
            a = (v[-2] * w[-2] + v[-1] * w[-1]) / (w[-2] + w[-1])
            w[-2] += w[-1]
            v[-2] = a
            v.pop()
            w.pop()
    return np.repeat(v, np.array(w, int))


class Lake:
    def __init__(self, outer, inner, name, mud):
        self.outer, self.inner, self.name, self.mud = outer, inner, name, mud
        self.lo, self.hi = outer.min(0), outer.max(0)

    def sd(self, P):
        """signed distance from the shore (negative on the water)"""
        import roadnet as NET
        P = np.asarray(P, float).reshape(-1, 2)
        d = NET.poly_sdf(P[:, 0], P[:, 1], self.outer)
        for r in self.inner:
            d = np.maximum(d, -NET.poly_sdf(P[:, 0], P[:, 1], r))
        return d

    def grid(self, pad=13.0):
        a = float(np.prod(self.hi - self.lo))
        h = float(np.clip(math.sqrt(a) / 90.0, 0.8, 3.0))
        xs = np.arange(self.lo[0] - pad, self.hi[0] + pad + h, h)
        ys = np.arange(self.lo[1] - pad, self.hi[1] + pad + h, h)
        X, Y = np.meshgrid(xs, ys)
        return xs, ys, X, Y, self.sd(np.c_[X.ravel(), Y.ravel()]).reshape(X.shape)


def _lines(xs, ys, F, lev, step):
    import contourpy
    out = []
    for ln in contourpy.contour_generator(xs, ys, F, name="serial").lines(lev):
        ln = np.asarray(ln, float)
        if len(ln) < 3:
            continue
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(ln, axis=0).T))]
        if s[-1] < step:
            continue
        t = np.arange(0.0, s[-1] - 0.3 * step, step)
        out.append(np.c_[np.interp(t, s, ln[:, 0]), np.interp(t, s, ln[:, 1])])
    return out


def prepare(elements, to_local, inside, zg, E, rdist, log=print):
    """inside(P): on the map's ground; zg(P): ground height; E(P): m from the nearest road's / railway's edge (its verge
    included); rdist(P): m from the nearest road (far)"""
    lakes, lines = [], []
    for e in elements:
        t = e.get("tags", {})
        water = t.get("natural") == "water" or t.get("landuse") in ("reservoir", "basin") or t.get("water") in ("reservoir", "lake", "pond", "basin")
        if water and t.get("tunnel") is None and t.get("water") != "wastewater":
            if e["type"] == "way":
                outer, inner = _rings([_xy(e.get("geometry"), to_local)]), []
            elif e["type"] == "relation":
                outer = _rings([_xy(m.get("geometry"), to_local) for m in e.get("members", []) if m.get("role") in ("outer", "")])
                inner = _rings([_xy(m.get("geometry"), to_local) for m in e.get("members", []) if m.get("role") == "inner"])
            else:
                continue
            mud = "vörösiszap" in (t.get("name") or "").lower() or "zagyt" in (t.get("name") or "").lower()
            for r in outer:
                a = 0.5 * abs(float(np.dot(r[:, 0], np.roll(r[:, 1], -1)) - np.dot(np.roll(r[:, 0], -1), r[:, 1])))
                if a < 60.0 or inside(r).mean() < 0.25:
                    continue
                lakes.append(Lake(r, inner, t.get("name", ""), mud))
        elif t.get("waterway") in BY_KIND and e["type"] == "way":
            P = _xy(e.get("geometry"), to_local)
            if P is not None:
                under = t.get("tunnel") not in (None, "no") or str(t.get("layer", "0")).startswith("-")
                lines.append(dict(P=P, name=t.get("name", ""), kind=t["waterway"], under=under))
    # lakes: level
    ok = []
    for lk in lakes:
        xs, ys, X, Y, F = lk.grid()
        sh = _lines(xs, ys, F, 0.0, 6.0)
        if not sh:
            continue
        sh = np.vstack(sh)
        sh = sh[inside(sh)]
        if len(sh) < 4:
            continue
        zs, es = zg(sh), E(sh)
        lk.level = float(np.percentile(zs, 18)) - 0.05
        near = es < 4.0
        if near.any():
            lk.level = min(lk.level, float(zs[near].min()) - 0.45)
        lk.g = (xs, ys, X, Y, F)
        lk.near = bool(rdist(sh).min() < 450.0)
        ok.append(lk)
    lakes = ok
    # streams: pieces that run on as each other become one line
    by0 = {}
    key = lambda p: (round(float(p[0]) * 2), round(float(p[1]) * 2))                       # noqa: E731
    for k, l in enumerate(lines):
        by0.setdefault(key(l["P"][0]), []).append(k)
    ends = {}
    for l in lines:
        ends[key(l["P"][-1])] = ends.get(key(l["P"][-1]), 0) + 1
    used, chains = set(), []
    for k in sorted(range(len(lines)), key=lambda k: ends.get(key(lines[k]["P"][0]), 0) > 0):       # sources first
        if k in used:
            continue
        ch, q = [], k
        while q is not None and q not in used:
            used.add(q)
            ch.append(q)
            nx = [j for j in by0.get(key(lines[q]["P"][-1]), ()) if j not in used]
            nm = [j for j in nx if lines[j]["name"] == lines[q]["name"]]
            q = (nm or (nx if len(nx) == 1 else [None]))[0]
        chains.append(ch)
    streams = []
    for ch in chains:
        P, un, sz = [], [], []
        for q in ch:
            l = lines[q]
            L = np.r_[0, np.cumsum(np.hypot(*np.diff(l["P"], axis=0).T))]
            n = max(2, int(round(L[-1] / STEP)) + 1)
            s = np.linspace(0, L[-1], n)
            C = np.c_[np.interp(s, L, l["P"][:, 0]), np.interp(s, L, l["P"][:, 1])]
            sk = SIZE.get(l["name"]) or BY_KIND[l["kind"]]
            if P:
                C = C[1:]
            P.append(C)
            un.append(np.full(len(C), l["under"]))
            sz.append(np.tile(sk, (len(C), 1)))
        C, un, sz = np.vstack(P), np.concatenate(un), np.vstack(sz)
        if len(C) < 5:
            continue
        for _ in range(3):
            C[1:-1] = 0.5 * C[1:-1] + 0.25 * (C[:-2] + C[2:])
            sz[1:-1] = 0.5 * sz[1:-1] + 0.25 * (sz[:-2] + sz[2:])
        use = inside(C) & (rdist(C) < REACH)
        # runs on the map
        i = 0
        while i < len(C):
            if not use[i]:
                i += 1
                continue
            j = i
            while j + 1 < len(C) and use[j + 1]:
                j += 1
            if j - i >= 6:
                streams.append(dict(C=C[i:j + 1], un=un[i:j + 1], sz=sz[i:j + 1], name=lines[ch[0]]["name"]))
            i = j + 1
    for st in streams:
        C = st["C"]
        t = np.gradient(C, axis=0)
        t /= np.maximum(np.hypot(t[:, 0], t[:, 1]), 1e-9)[:, None]
        n = np.c_[-t[:, 1], t[:, 0]]
        z0 = zg(C)
        zm = np.min([zg(C + n * o) for o in (-5.0, -2.5, 0.0, 2.5, 5.0)], axis=0)
        fit = _pava(zm) if zm[:8].mean() >= zm[-8:].mean() - 0.5 else _pava(zm[::-1])[::-1]
        dep = st["sz"][:, 1]
        bed = np.clip(np.minimum(fit, z0) - dep, z0 - dep - 2.0, z0 - 0.75 * dep)
        for _ in range(3):
            bed[1:-1] = 0.5 * bed[1:-1] + 0.25 * (bed[:-2] + bed[2:])
        st.update(t=t, n=n, z0=z0, bed=bed, b=st["sz"][:, 0] / 2, T=st["sz"][:, 0] / 2 + BANK * np.clip(z0 - bed, 0.4, 4.0))
        lk_in = np.zeros(len(C), bool)
        for lk in lakes:
            m = ((C > lk.lo - 1) & (C < lk.hi + 1)).all(1)
            if m.any():
                lk_in[np.nonzero(m)[0]] |= lk.sd(C[m]) < 0.5
        st["lake"] = lk_in
        st["E"] = E(C)
        st["open"] = ~lk_in & ~st["un"]
        st["free"] = st["open"] & (st["E"] > ROAD_FREE + 0.2)
    W = dict(lakes=lakes, streams=streams, E=E, zg=zg, rdist=rdist, inside=inside)
    W["heads"] = [h for st in streams for h in _head_list(W, st)]
    log("water: %d lakes and ponds (%.1f ha), %.1f km of streams (%s)" % (
        len(lakes), sum(0.5 * abs(float(np.dot(l.outer[:, 0], np.roll(l.outer[:, 1], -1)) - np.dot(np.roll(l.outer[:, 0], -1), l.outer[:, 1]))) for l in lakes) / 1e4,
        sum(float(s["open"].sum()) * STEP for s in streams) / 1000, ", ".join(sorted({s["name"] for s in streams if s["name"]}))))
    return W


def _skd(W):
    if "_kd" not in W:
        from mathutils import kdtree
        ok = [(s, i) for s, st in enumerate(W["streams"]) for i in np.nonzero(st["free"])[0]]
        t = kdtree.KDTree(max(1, len(ok)))
        for k, (s, i) in enumerate(ok):
            c = W["streams"][s]["C"][i]
            t.insert((float(c[0]), float(c[1]), 0.0), k)
        t.balance()
        W["_kd"] = (t, ok)
    return W["_kd"]


def stream_dist(W, P, far=30.0):
    """(distance from the nearest open stream's centre line, its half bottom width, its half width at the top)"""
    P = np.asarray(P, float).reshape(-1, 2)
    t, ok = _skd(W)
    d, b, T = np.full(len(P), far), np.zeros(len(P)), np.zeros(len(P))
    if not ok:
        return d, b, T
    cells = W.get("_cells")
    if cells is None:
        C = np.vstack([st["C"][st["free"]] for st in W["streams"] if st["free"].any()])
        q = np.unique(np.floor(C / 32.0).astype(np.int64), axis=0)
        cells = W["_cells"] = {(a + i, c + j) for a, c in q.tolist() for i in (-1, 0, 1) for j in (-1, 0, 1)}
    kq = np.floor(P / 32.0).astype(np.int64)
    for k in np.nonzero(np.fromiter(((a, c) in cells for a, c in kq.tolist()), bool, len(P)))[0]:
        p, q, dd = t.find((float(P[k, 0]), float(P[k, 1]), 0.0))
        if dd > far + 4.0:
            continue
        s, i = ok[q]
        st = W["streams"][s]
        v = P[k] - st["C"][i]
        al = float(v @ st["t"][i])
        d[k] = min(far, math.hypot(max(0.0, abs(al) - STEP * 0.6), float(v @ st["n"][i])))
        b[k], T[k] = st["b"][i], st["T"][i]
    return d, b, T


def lake_dist(W, P, far=30.0, pad=15.0):
    P = np.asarray(P, float).reshape(-1, 2)
    d = np.full(len(P), far)
    for lk in W["lakes"]:
        m = np.nonzero(((P > lk.lo - pad) & (P < lk.hi + pad)).all(1))[0]
        if len(m):
            d[m] = np.minimum(d[m], lk.sd(P[m]))
    return d


def in_water(W, P, margin=0.8):
    """on a lake or in a channel (bank included)"""
    d, b, T = stream_dist(W, P)
    return (lake_dist(W, P) < margin) | (d < b + 0.5 * (T - b) + margin)


def bank(W, P):
    """shores and banks (grass however steep)"""
    d, b, T = stream_dist(W, P)
    return (lake_dist(W, P) < 10.0) | (d < T + 2.5)


def bed(W, P):
    """under water"""
    d, b, T = stream_dist(W, P)
    return (lake_dist(W, P) < -0.3) | (d < b + 0.15)


def terrain(W, pts, log=print):
    """(points, heights, mask of the given points that stay)"""
    E, zg = W["E"], W["zg"]
    NP, NZ = [], []
    keep = np.ones(len(pts), bool)
    Ep = None
    for lk in W["lakes"]:
        xs, ys, X, Y, F = lk.g
        m = np.nonzero(((pts > lk.lo - 9.0) & (pts < lk.hi + 9.0)).all(1))[0]
        if len(m):
            sd = lk.sd(pts[m])
            k = m[sd < 8.3]
            if len(k):
                keep[k[E(pts[k]) > 3.0]] = False
        big = float((lk.hi - lk.lo).max())
        for lev, step, dz in ((8.6, 7.0, None), (4.5, 5.0, None), (1.6, 3.6, None), (0.0, 2.6, 0.02), (-1.5, 4.0, -0.45), (-4.0, 6.0, -1.0)):
            for ln in _lines(xs, ys, F, lev, step):
                z0 = zg(ln)
                if dz is None:
                    z = np.clip(z0, lk.level + 0.10 + 0.03 * lev, lk.level + 0.25 + 0.7 * lev)
                else:
                    z = np.full(len(ln), lk.level + dz)
                e = E(ln)
                t = _sm((e - ROAD_FREE) / 3.0)
                z = z0 * (1 - t) + z * t
                ok = e > 2.9
                NP.append(ln[ok])
                NZ.append(z[ok])
        st = 11.0 if big < 250 else 16.0
        gx, gy = np.meshgrid(np.arange(lk.lo[0], lk.hi[0], st), np.arange(lk.lo[1], lk.hi[1], st))
        Q = np.c_[gx.ravel(), gy.ravel()]
        Q = Q[lk.sd(Q) < -6.5]
        if len(Q):
            e = E(Q)
            t = _sm((e - ROAD_FREE) / 3.0)
            z = zg(Q) * (1 - t) + (lk.level - 1.4) * t
            NP.append(Q[e > 2.9])
            NZ.append(z[e > 2.9])
    d, b, T = stream_dist(W, pts, far=14.0)
    k = np.nonzero(d < T + 0.7)[0]
    if len(k):
        k = k[E(pts[k]) > ROAD_FREE - 0.3]
        keep[k] = False
    for st in W["streams"]:
        for o, kind in ((-1, "top"), (1, "top"), (-1, "bed"), (1, "bed"), (0, "mid")):
            off = o * (st["T"] + 0.5) if kind == "top" else o * st["b"]
            Q = st["C"] + st["n"] * np.asarray(off)[:, None] if o else st["C"].copy()
            z = zg(Q) if kind == "top" else (st["bed"] - (0.1 if kind == "mid" else 0.0))
            e = E(Q)
            ok = st["open"] & (e > ROAD_FREE + (0.2 if kind == "top" else 0.75))
            if W["lakes"]:
                ok &= lake_dist(W, Q) > 1.0
            NP.append(Q[ok])
            NZ.append(z[ok])
    if not NP:
        return np.zeros((0, 2)), np.zeros(0), keep
    P, Z = np.vstack(NP), np.concatenate(NZ)
    # two lines of points closer than 0.8 m (a confluence, a bend): the lower one stays
    o = np.argsort(Z, kind="stable")
    P, Z = P[o], Z[o]
    _, u = np.unique(np.floor(P / 0.8).astype(np.int64), axis=0, return_index=True)
    P, Z = P[u], Z[u]
    # a channel's end at a road: full depth right up to the headwall, the ground behind it as it was
    HP, HZ = [], []
    for h in W["heads"]:
        st, i = h["st"], h["a"]
        for al, deep in ((0.05, True), (0.32, False)):
            for off, kind in ((-st["T"][i] - 0.5, "top"), (-st["b"][i], "bed"), (0.0, "mid"), (st["b"][i], "bed"), (st["T"][i] + 0.5, "top")):
                q = h["p"] + h["u"] * al + h["t"] * off
                HP.append(q)
                HZ.append(float(st["bed"][i]) - (0.1 if kind == "mid" else 0.0) if deep and kind != "top" else np.nan)
    if HP:
        HP, HZ = np.array(HP), np.array(HZ)
        m = np.isnan(HZ)
        HZ[m] = zg(HP[m])
        ok = E(HP) > 1.3
        HP, HZ = HP[ok], HZ[ok]
        from mathutils import kdtree
        kh = kdtree.KDTree(len(HP))
        for k, q in enumerate(HP):
            kh.insert((float(q[0]), float(q[1]), 0.0), k)
        kh.balance()
        far = np.array([kh.find((float(a_), float(b_), 0.0))[2] > 0.75 for a_, b_ in P], bool)
        P, Z = np.vstack([P[far], HP]), np.r_[Z[far], HZ]
    ins = W["inside"](P)
    P, Z = P[ins], Z[ins]
    log("water: %d ground points for shores and channels, %d others cleared" % (len(P), int((~keep).sum())))
    return P, Z, keep


def plants(W, rng, sprites=()):
    """reeds and bushes [(x, y, scale, sprite)]"""
    out = []
    for lk in W["lakes"]:
        if lk.mud or not lk.near:
            continue
        xs, ys, X, Y, F = lk.g
        for lev, step in ((-0.7, 2.2), (0.3, 2.0), (1.3, 3.0)):
            for ln in _lines(xs, ys, F, lev, step):
                gaps = np.sin(np.arange(len(ln)) * step / 17.0 + rng.uniform(0, 6)) > 0.15          # reed beds with open shore between
                k = np.nonzero(gaps & (rng.random(len(ln)) < 0.75) & (W["rdist"](ln) < 260.0) & (W["E"](ln) > 4.0))[0]
                for q in k:
                    p = ln[q] + rng.uniform(-0.8, 0.8, 2)
                    out.append((float(p[0]), float(p[1]), float(rng.uniform(1.7, 2.6)), "tallgrass_a"))
    for st in W["streams"]:
        for sd in (-1, 1):
            k = np.nonzero(st["open"] & (rng.random(len(st["C"])) < 0.22) & (st["E"] > 9.0))[0]
            for q in k:
                p = st["C"][q] + st["n"][q] * sd * (st["T"][q] + rng.uniform(-0.2, 1.8)) + st["t"][q] * rng.uniform(-2, 2)
                r = rng.random()
                if r < 0.45:
                    out.append((float(p[0]), float(p[1]), float(rng.uniform(0.9, 1.5)), "bush_a"))
                elif r < 0.75:
                    out.append((float(p[0]), float(p[1]), float(rng.uniform(1.2, 1.9)), "tallgrass_a"))
                else:                                   # alders and willows
                    out.append((float(p[0]), float(p[1]), float(rng.uniform(0.35, 0.6)), "bkhorn_a"))
    out = [o for o in out if not sprites or o[3] in sprites]
    if out:
        Q = np.array([o[:2] for o in out])
        ok = W["inside"](Q) & (W["E"](Q) > 3.4)
        out = [o for o, k in zip(out, ok) if k]
    return out


def make_textures(tex_dir):
    """det_water (with a ripple normal map) and det_mud"""
    import os
    from PIL import Image
    rng = np.random.default_rng(5)
    n = 512
    f = np.fft.fftfreq(n)[:, None] ** 2 + np.fft.fftfreq(n)[None] ** 2

    def noise(lo, hi):
        g = np.fft.fft2(rng.normal(size=(n, n)))
        r = np.sqrt(f) * n
        g *= np.exp(-((r - (lo + hi) / 2) / (hi - lo)) ** 2)
        h = np.real(np.fft.ifft2(g))
        return (h - h.mean()) / h.std()
    h = 0.6 * noise(6, 14) + 0.4 * noise(18, 36)
    c = np.stack([34 + 4 * h, 46 + 5 * h, 41 + 4 * h], -1)
    Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).save(os.path.join(tex_dir, "det_water_diff.png"))
    gx, gy = np.roll(h, -1, 1) - np.roll(h, 1, 1), np.roll(h, -1, 0) - np.roll(h, 1, 0)
    N = np.stack([-gx * 0.09, -gy * 0.09, np.ones_like(h)], -1)
    N /= np.linalg.norm(N, axis=-1, keepdims=True)
    Image.fromarray(np.clip((N * 0.5 + 0.5) * 255, 0, 255).astype(np.uint8)).save(os.path.join(tex_dir, "det_water_nrm.png"))
    m = 0.7 * noise(2, 9) + 0.3 * noise(20, 60)
    c = np.stack([138 + 12 * m, 66 + 8 * m, 44 + 6 * m], -1)          # dried red mud (the tailings basins of the alumina works)
    Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).save(os.path.join(tex_dir, "det_mud_diff.png"))


def build(B, W):
    """meshes (scene heights: absolute - base)"""
    import contourpy
    import roadnet as NET
    zb = float(B.c.get("base", 0.0))
    n_l = n_s = n_w = 0
    for lk in W["lakes"]:
        xs, ys, X, Y, F = lk.g
        Er = W["E"](np.c_[X.ravel(), Y.ravel()][(F < 3.0).ravel()])
        G = F - 0.6
        g = G.ravel().copy()
        g[(F < 3.0).ravel()] = np.maximum(g[(F < 3.0).ravel()], 1.0 - Er)      # (clear of the roads' embankments)
        wet = g < 4.0
        ins = np.zeros(len(g), bool)
        ins[wet] = W["inside"](np.c_[X.ravel(), Y.ravel()][wet])
        if (wet & ~ins).any():                                 # (a big lake reaching beyond the edge of the map)
            g = np.where(ins, g, np.maximum(g, 1.0))
        G = g.reshape(F.shape)
        rings = []
        for ln in contourpy.contour_generator(xs, ys, G, name="serial").lines(0.0):
            ln = np.asarray(ln, float)
            if len(ln) < 5 or np.hypot(*(ln[0] - ln[-1])) > 0.01:
                continue
            r = ln[:-1]
            r = r[NET._dp_keep(r, np.zeros(len(r), bool), 0.18)]
            if len(r) >= 3:
                rings.append(r)
        if not rings:
            continue
        try:
            V, Fc, _ = NET._cdt(rings, np.zeros((0, 2)))
        except Exception as ex:  # noqa
            print("lake skipped:", ex)
            continue
        if not len(Fc):
            continue
        P3 = V[Fc]
        cr = (P3[:, 1, 0] - P3[:, 0, 0]) * (P3[:, 2, 1] - P3[:, 0, 1]) - (P3[:, 2, 0] - P3[:, 0, 0]) * (P3[:, 1, 1] - P3[:, 0, 1])
        Fc[cr < 0] = Fc[cr < 0][:, [0, 2, 1]]
        B.g.add("det_mud" if lk.mud else "det_water", np.c_[V, np.full(len(V), lk.level - zb)], Fc, V / (14.0 if lk.mud else 9.0), "vis")
        n_l += 1
    for st in W["streams"]:
        h = st["sz"][:, 2]
        hw = st["b"] + h * BANK + 0.12
        ok = st["open"] & (h > 0.05)
        z = st["bed"] + h - zb
        # (over short gaps - a road's culvert - the water runs on under the road)
        V, Fc, U = [], [], []
        s = np.arange(len(h)) * STEP
        for i in range(len(h)):
            for sg in (-1.0, 1.0):
                p = st["C"][i] + st["n"][i] * sg * hw[i]
                V.append((p[0], p[1], z[i]))
                U.append((0.5 + sg * hw[i] / 9.0, s[i] / 9.0))
        for i in range(len(h) - 1):
            if ok[i] and ok[i + 1]:
                a = 2 * i
                Fc += [(a, a + 1, a + 3), (a, a + 3, a + 2)]
                n_s += STEP
        if Fc:
            V, Fc = np.array(V), np.array(Fc)
            P3 = V[Fc]
            cr = (P3[:, 1, 0] - P3[:, 0, 0]) * (P3[:, 2, 1] - P3[:, 0, 1]) - (P3[:, 2, 0] - P3[:, 0, 0]) * (P3[:, 1, 1] - P3[:, 0, 1])
            Fc[cr < 0] = Fc[cr < 0][:, [0, 2, 1]]
            B.g.add("det_water", V, Fc, U, "vis")
        n_w += _heads(B, W, st, zb)
    B.notes["lakes"] = n_l
    B.notes["stream_m"] = int(n_s)
    B.notes["culvert_heads"] = n_w


def _head_list(W, st):
    """where the channel ends at a road or goes underground: [dict(st, a (sample), p (point), u (towards the road), t (across))]"""
    free = st["free"]
    out = []
    for i in range(1, len(free)):
        if free[i] == free[i - 1]:
            continue
        a, b = (i - 1, i) if free[i - 1] else (i, i - 1)      # a: in the open, b: at the road / underground
        if st["lake"][b]:
            continue
        p = st["C"][a].copy()
        d = st["C"][b] - st["C"][a]
        road = bool(st["E"][b] <= ROAD_FREE + 0.2)
        if road:
            for f in np.linspace(0, 1, 11):                # where the ground starts to stay
                q = st["C"][a] + d * f
                if float(W["E"](q[None])[0]) < ROAD_FREE + 0.1:
                    break
                p = q
        u = d / max(float(np.hypot(*d)), 1e-9)
        if road:                                         # along the road's edge
            e = 0.6
            gr = np.array([float(W["E"]((p + [e, 0])[None])[0] - W["E"]((p - [e, 0])[None])[0]),
                           float(W["E"]((p + [0, e])[None])[0] - W["E"]((p - [0, e])[None])[0])])
            if np.hypot(*gr) > 0.2:
                g_ = -gr / np.hypot(*gr)
                if float(g_ @ u) > 0.35:
                    u = g_
        out.append(dict(st=st, a=a, p=p, u=u, t=np.array([-u[1], u[0]]), road=road))
    return out


def _heads(B, W, st, zb):
    """headwall and railing where the channel ends at a road or goes underground"""
    g = B.g
    n = 0
    for h in W["heads"]:
        if h["st"] is not st:
            continue
        a, p, u, t, road = h["a"], h["p"], h["u"], h["t"], h["road"]
        yaw = math.atan2(t[1], t[0])
        q0 = p + u * 0.7
        zt = B.ground(float(q0[0]), float(q0[1])) + 0.08
        z0 = float(st["bed"][a]) - zb - 0.4
        if zt - z0 < 0.6:
            continue
        Wd = 2 * float(st["T"][a]) + 0.8
        c = p + u * 0.19
        g.box("det_concrete", (c[0], c[1], z0), (Wd, 0.36, zt - z0), yaw=yaw, tile=2.0)
        # the dark opening
        o = p - u * 0.02
        r = min(0.9 * float(st["b"][a]), 0.55 * (zt - z0))
        zc = float(st["bed"][a]) - zb - 0.1
        top = min(zc + 1.7 * r, zt - 0.22)
        g.quad("det_iron", (o[0] + t[0] * r, o[1] + t[1] * r, zc), (o[0] - t[0] * r, o[1] - t[1] * r, zc),
               (o[0] - t[0] * r, o[1] - t[1] * r, top), (o[0] + t[0] * r, o[1] + t[1] * r, top), uv=((0.14, 0.855),) * 4, double=True)      # (black)
        if road and st["sz"][a, 0] > 1.9:
            for hh in (0.55, 1.0):
                g.box("det_metal", (c[0], c[1], zt + hh - 0.03), (Wd + 1.2, 0.06, 0.06), yaw=yaw, tile=1.0)
            k = max(2, int(round((Wd + 1.2) / 1.6)) + 1)
            for v in np.linspace(-(Wd + 1.2) / 2, (Wd + 1.2) / 2, k):
                q = c + t * v
                g.box("det_metal", (q[0], q[1], zt - 0.4), (0.06, 0.06, 1.43), uv_full=True)
        n += 1
    return n
