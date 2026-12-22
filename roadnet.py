"""
roadnet.py - the open-world streets, their junctions, the side streets' mouths on the loop road and the roundabouts
as ONE continuous road surface (trackcfg "open_streets").

Before, every street was its own ribbon laid over the next one at a junction, convex-hull aprons filled the gaps and
every roundabout was a mesh of its own: overlapping pieces, square ends, grass wedges, texture jumps, slabs sticking
out, faceted shading. Now the network is drawn the way a road plan is drawn:

  field      a signed distance field of the carriageways on a 0.4 m grid, in tiles of 64 m. Each street (OSM ways that
             run on as each other are one street) is its centre line widened to its carriageway. Streets that meet
             are joined with a round union: a circular kerb radius in every corner (3-7 m by class, 6 m onto the loop
             road and at a roundabout's ring). Streets that only pass close by are not joined. A roundabout is its
             ring minus its island. The loop road's carriageway is cut out (it has its own mesh, with its lines):
             the network ends exactly on its edge, and at a roundabout on the loop exactly on the loop's cut row.
  outline    the zero contour of the field (contourpy), simplified and resampled. Points on the loop road's edge or
             cut row are put exactly on its edge line / row, with the loop's own edge vertices in between: the two
             meshes share that line (no gap, no lip, no overlap), with a skirt under the loop against hairline cracks.
  mesh       a constrained Delaunay triangulation of the outline with a 2 m lattice inside (1 m near the loop road),
             welded into one mesh across the tiles (smooth shading). Heights from the street surface
             (streets.surface_z: the solved profiles, the junction blends, the roundabout planes), blended into the
             loop road over 8 m from its edge. One seamless asphalt (photo_tex.make_street) mapped in world space.
  ground     terrain points: 0.3 m outside the kerb at the surface, 2.5 m out, a lattice 8 cm under the asphalt, the
             roundabout islands at their plane.
  car parks  every mapped car park / forecourt / bus station is an area of the same surface (minus the buildings
             on it). Its height is ONE smooth sheet (fit_lots): through the streets around it, as even as possible
             inside. Before, each aisle was a street of its own with its own height, the lot's asphalt cut out under it.
  footpaths  the band 0.9-2.3 m outside the kerb along the town streets: they turn round the junction corners.

prepare() runs in build_track once the roundabouts are registered (before the terrain); build() in the detail pass.
(c) OpenStreetMap contributors, ODbL.
"""
import math
import time

import numpy as np

import trackcfg as TC

GRID = 0.4             # m between field samples
NC = 160               # field cells per tile side
TILE = GRID * NC       # 64 m
CLIP = 12.0            # field value where nothing is near
R_CLASS = {"primary": 7.0, "primary_link": 6.0, "secondary": 7.0, "secondary_link": 6.0, "tertiary": 6.0,
           "tertiary_link": 5.0, "unclassified": 5.0, "residential": 5.0, "living_street": 4.0, "service": 3.0,
           "pedestrian": 3.0, "cycleway": 1.2}
R_LOOP = 6.0           # kerb radius of a street's mouth on the loop road
R_RB = 3.5             # kerb radius where an arm meets a roundabout's ring (6 m: the corners of wide arms met, no round edge was left)
RB_STRIP = 1.2         # grass between a ring and a cycle path round it
RB_TOL = 0.004         # ... and the outline's tolerance round it (2 cm: edges up to 2.4 m long, the circle looked cut from card)
R_MAX = 7.0
LOOP_SHRINK = 0.45     # the loop's band, shrunk this much, joins the streets (their kerb radii end on its edge)
SNAP = 0.3             # outline points this close to the loop's edge / cut row are put on it
LAT = 2.5              # interior lattice
LAT_NEAR = 1.0         # ... within NEAR_LOOP m of the loop road (where the streets blend into it)
NEAR_LOOP = 5.0
SEG_MAX = 2.4          # longest outline edge
DP_TOL = 0.02          # outline simplification tolerance
EDGE_LOW = 0.03        # the ground 0.15 m beside an edge without a kerb: this much over the solved surface (2 cm under the asphalt)
TEX_M = 8.0            # m per texture tile (photo_tex.make_street)
LIFT = 0.05            # the asphalt over the solved street surface (as the old ribbons)
MAT = "det_street"
WALK = (0.9, 2.3)      # footpath band outside the kerb (concrete, behind a grass strip)
WALK_A = (0.17, 1.95)  # ... on the main streets: asphalt, right at the kerb (Street View: Sport u., Fo ut)
KERB_H, KERB_FACE, KERB_TOP = 0.08, 0.06, 0.17     # kerb: height, width of its sloped face, outer edge of its top (m)
RAISE = 0.11           # the ground behind a kerb, over the solved street surface (6 cm over the asphalt)
R_LOT = 4.0            # kerb radius where a street joins a car park (gaps under ~2.3 m between them close)
R_LOTS = 8.0           # ... between two car parks (a strip of grass under ~4.7 m between them goes)
TAPER = 14.0           # m over which a street changes its width
BLUR = 0.8             # m (sigma): every corner of the outline is eased a little
PAD = 8                # field cells computed beyond a tile (the blur needs them)
MIN_HOLE, MIN_PIECE = 6.0, 12.0      # m2: smaller grass slivers inside the asphalt are paved, loose bits dropped
LOT_BLEND = 8.0        # m outside a car park over which the streets leave its surface
MAIN_CLASSES = ("primary", "secondary", "tertiary")
TOWN_CLASSES = ("primary", "secondary", "tertiary", "unclassified", "residential", "living_street",
                "primary_link", "secondary_link", "tertiary_link")


# ------------------------------------------------------------------------------------------------ members
def _members(S, L, log=print):
    """the parts of the field: 0 = the loop road, then the roundabout rings, then the streets (chains of ways),
    main roads first. Each: dict(kind, A, B (segment ends), ha, hb (half widths), sh (shrink), way (per segment),
    r (kerb radius), prio). Plus the connection matrix (who is joined with a kerb radius)"""
    import streets as ST
    ST.tables(S)
    ways = S["ways"]
    rbs = S.get("rbs") or []
    rb_rings = {n for rb in rbs for n in rb["ring_ways"]}
    off = np.cumsum([0] + [len(w["P"]) for w in ways])
    M = []
    # the loop road: its meshed carriageway (shrunk) and, at a roundabout on it, the arms in to the ring (full width)
    lx, ly, lhw = L["x"], L["y"], L["hw"]
    N = len(lx)
    in_rb = L["in_rb"]
    i0 = np.arange(N)
    i1 = (i0 + 1) % N
    meshed = ~(in_rb[i0] | in_rb[i1])
    A = [np.c_[lx[i0], ly[i0]][meshed]]
    Bv = [np.c_[lx[i1], ly[i1]][meshed]]
    ha, hb = [lhw[i0][meshed]], [lhw[i1][meshed]]
    sh = [np.full(int(meshed.sum()), LOOP_SHRINK)]
    for rb in rbs:
        for a in rb["arms"]:
            if a["kind"] != "loop":
                continue
            P = np.asarray(a["path"], float)
            W = np.asarray(a.get("pathW", np.full(len(P), a["hw"])), float)
            if len(P) < 2:
                continue
            A.append(P[:-1]); Bv.append(P[1:]); ha.append(W[:-1]); hb.append(W[1:]); sh.append(np.zeros(len(P) - 1))
    M.append(dict(kind="loop", A=np.vstack(A), B=np.vstack(Bv), ha=np.concatenate(ha), hb=np.concatenate(hb),
                  sh=np.concatenate(sh), way=np.full(sum(len(a_) for a_ in A), -1), r=R_LOOP, prio=99))
    # roundabout rings
    for rb in rbs:
        rm, hr = (rb["r_in"] + rb["r_out"]) / 2, (rb["r_out"] - rb["r_in"]) / 2
        M.append(dict(kind="ring", c=np.asarray(rb["c"], float), rm=rm, hr=hr, r=R_RB, prio=98, rb=rb["id"]))
    # car parks
    lots = S.get("lots") or []
    lot0 = len(M)
    for lt in lots:
        M.append(dict(kind="lot", P=lt["P"], bld=lt["bld"], r=R_LOT, prio=97))
    # streets: chains of ways
    groups = {}
    for n, w in enumerate(ways):
        if len(w["P"]) < 2 or n in rb_rings:
            continue
        groups.setdefault(int(S["schain"][off[n]]), []).append(n)
    narrow = {}                                        # (way, end) -> half width it starts with there: that of the way it
    for n1, e1, n2, e2 in S.get("cont", ()):           # runs on as (the widest, where it forks: a slip road leaving a main
        for a, ea, b in ((n1, e1, n2), (n2, e2, n1)):  # road pinched that to its own 5 m)
            narrow[(a, ea)] = max(narrow.get((a, ea), 0.0), ways[b]["w"] / 2)
    narrow = {k_: v_ for k_, v_ in narrow.items() if v_ < ways[k_[0]]["w"] / 2 - 0.025}
    S["narrow"] = narrow
    import mainroads as MR_
    MR_.flares(S, narrow, log=log)                     # v102: a long taper where the lanes change, on the narrower side
    chain_of = np.full(len(ways), -1)
    tees, after = _tees(S, L, groups, rb_rings)
    import bridges_auto as BA_
    cuts_ = BA_.cuts(S)                                # (a street ends square where a bridge's deck takes over)
    for ns in _ordered(groups, ways, after):
        A, Bv, ha, hb, way = [], [], [], [], []
        for n in ns:
            P = ways[n]["P"]
            hv = np.full(len(P), ways[n]["w"] / 2)
            sv = np.r_[0.0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
            for e in (0, 1):
                if (n, e) in narrow:
                    t = np.clip((sv if e == 0 else sv[-1] - sv) / TAPER, 0.0, 1.0)
                    hv = np.minimum(hv, narrow[(n, e)] + (ways[n]["w"] / 2 - narrow[(n, e)]) * t * t * (3 - 2 * t))
            if S.get("flare"):
                hv = MR_.half_along(S, n, sv)
            A.append(P[:-1]); Bv.append(P[1:]); ha.append(hv[:-1]); hb.append(hv[1:])
            way.append(np.full(len(P) - 1, n))
        top = max(ns, key=lambda n: ways[n]["prio"])
        h, h2 = np.concatenate(ha), np.concatenate(hb)
        for n in ns:
            chain_of[n] = len(M)
        M.append(dict(kind="chain", A=np.vstack(A), B=np.vstack(Bv), ha=h, hb=h2, sh=np.zeros(len(h)),
                      way=np.concatenate(way), r=R_CLASS.get(ways[top]["cls"], 4.0), prio=ways[top]["prio"],
                      tees=[t_ for n in ns for t_ in tees.get(n, ())],
                      cuts=[(p_, u_, max(ways[n]["w"] for n in ns) / 2) for p_, u_ in cuts_
                            if any(math.hypot(*(ways[n]["P"][k] - p_)) < 2.0 for n in ns for k in (0, -1))]))
    nM = len(M)
    conn = np.zeros((nM, nM), bool)
    # streets touching each other (any two samples of different chains closer than their half widths + 0.5 m)
    sx, sy, shw = S["sx"], S["sy"], S["shw"]
    sch = chain_of[S["swid"]]
    ok = sch >= 0
    C = 12.0
    key = ST._keys(sx, sy, C)
    o = np.argsort(key, kind="stable")
    skey = key[o]
    cxs, cys = np.floor(sx / C).astype(np.int64), np.floor(sy / C).astype(np.int64)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            k = (cxs + dx + 2 ** 20) * 2 ** 21 + (cys + dy + 2 ** 20)
            lo = np.searchsorted(skey, k, "left")
            cnt = np.searchsorted(skey, k, "right") - lo
            tot = int(cnt.sum())
            if not tot:
                continue
            a = np.repeat(np.arange(len(sx)), cnt)
            b = o[np.repeat(lo - (np.cumsum(cnt) - cnt), cnt) + np.arange(tot)]
            hit = ok[a] & ok[b] & (sch[a] != sch[b]) & \
                (np.hypot(sx[a] - sx[b], sy[a] - sy[b]) < shw[a] + shw[b] + 0.5)
            conn[sch[a[hit]], sch[b[hit]]] = True
    # streets on the loop road (a street ending on it keeps one sample on it)
    il, dl = L["near"](np.c_[sx, sy])
    on = ok & (dl < lhw[il] + shw + 0.5)
    conn[0, sch[on]] = True
    # arms on a ring
    for j, rb in enumerate(rbs):
        mi = 1 + j
        d = np.hypot(sx - rb["c"][0], sy - rb["c"][1])
        hit = ok & (np.abs(d - rb["R"]) < rb["W"] / 2 + shw + 0.5)
        conn[mi, sch[hit]] = True
        if rb.get("on_loop"):
            conn[mi, 0] = True
    # car parks: the streets on / along them, each other (gap < 3 m), the loop road where they reach its edge
    for j, lt in enumerate(lots):
        mi = lot0 + j
        x0, y0 = lt["P"].min(0) - 10.0
        x1, y1 = lt["P"].max(0) + 10.0
        k = np.nonzero(ok & (sx > x0) & (sx < x1) & (sy > y0) & (sy < y1))[0]
        if len(k):
            d = poly_sdf(sx[k], sy[k], lt["P"])
            conn[mi, sch[k[d < shw[k] + 0.5]]] = True
        for j2 in range(j):
            q = lots[j2]["P"]
            if (q.min(0) < lt["P"].max(0) + 3.0).all() and (q.max(0) > lt["P"].min(0) - 3.0).all():
                if min(poly_sdf(q[:, 0], q[:, 1], lt["P"]).min(), poly_sdf(*lt["P"].T, q).min()) < 3.0:
                    conn[mi, lot0 + j2] = True
        kl = np.nonzero((lx > x0) & (lx < x1) & (ly > y0) & (ly < y1))[0]
        if len(kl) and (poly_sdf(lx[kl], ly[kl], lt["P"]) < lhw[kl] + 0.5).any():
            conn[mi, 0] = True
    conn |= conn.T
    np.fill_diagonal(conn, False)
    log("road network: %d streets, %d roundabouts, %d car parks, %d joints with a kerb radius" % (
        nM - 1 - len(rbs) - len(lots), len(rbs), len(lots), int(conn.sum()) // 2))
    return M, conn, chain_of


def _tees(S, L, groups, rb_rings):
    """where a street ends on another (or on the loop road): {way: [(foot point on that one's centre line, unit normal
    towards this street)]} - the corners' curves belong on this street's side only (rounded together all round, the
    asphalt swelled 1.5 m out on the far side of every T-junction) - and, for chains of the same class, which one has
    to be laid first {chain: set of chains}"""
    import streets as ST
    G = ST._grid(S)
    ways = S["ways"]
    no_z = "sz" not in S                               # (the network is laid out before its heights are known)
    if no_z:
        S["sz"] = np.zeros(len(S["sx"]))
    tees, after = {}, {}
    ch_of = {n: c for c, ns in groups.items() for n in ns}
    for n, c in ch_of.items():
        w = ways[n]
        P = w["P"]
        if len(P) < 3:
            continue
        for e in (0, 1):
            if not w["term"][e]:
                continue
            p = P[0] if e == 0 else P[-1]
            if any(math.hypot(p[0] - rb["c"][0], p[1] - rb["c"][1]) < rb["r_out"] + 14.0 for rb in S.get("rbs") or ()):
                continue                                   # a roundabout's arm: its own curves
            s = (P[min(3, len(P) - 1)] if e == 0 else P[max(-4, -len(P))]) - p
            s = s / max(float(np.hypot(*s)), 1e-9)
            foot = nm = None
            il, dl = L["near"](p[None])
            if dl[0] < L["hw"][il[0]] + w["w"] / 2 + 0.5:
                foot, nm = np.array([L["x"][il[0]], L["y"][il[0]]]), np.array([L["nx"][il[0]], L["ny"][il[0]]])
            else:
                qi, gi = ST._pairs(G, p[None])
                if not len(qi):
                    continue
                k, d, z, tr, Ls, bey, term = ST._project(S, G, p[None], qi, gi)
                ok = (d < S["shw"][k] + 0.6) & (S["sprio"][k] >= w["prio"]) & (~S["scyc"][k] | (w["cls"] == "cycleway")) & \
                    np.array([int(q) in ch_of and ch_of[int(q)] != c for q in S["swid"][k]], bool)
                if not ok.any():
                    continue
                i = np.nonzero(ok)[0]
                i = i[np.lexsort((d[i], -S["sprio"][k[i]]))[0]]
                a = np.array([S["sx"][k[i]], S["sy"][k[i]]])
                ab = np.array([S["sx"][k[i] + 1], S["sy"][k[i] + 1]]) - a
                foot = a + ab * float(np.clip(tr[i], 0.0, 1.0))
                nm = np.array([-ab[1], ab[0]]) / max(float(np.hypot(*ab)), 1e-9)
                if S["sprio"][k[i]] == w["prio"]:
                    after.setdefault(c, set()).add(ch_of[int(S["swid"][k[i]])])
            g = float(s @ nm)
            if abs(g) < 0.3:                               # merging almost alongside
                continue
            tees.setdefault(n, []).append((foot, nm * np.sign(g)))
    if no_z:
        del S["sz"]
    return tees, after


def _ordered(groups, ways, after):
    """the chains, main roads first; within a class one that ends on another after that one"""
    out, state = [], {}

    def visit(c, depth=0):
        if state.get(c) or depth > 40:
            return
        state[c] = 1
        for c2 in sorted(after.get(c, ())):
            if c2 in groups and not state.get(c2):
                visit(c2, depth + 1)
        out.append(groups[c])
    by = {}
    for c, ns in groups.items():
        by.setdefault(max(ways[n]["prio"] for n in ns), []).append(c)
    for pr in sorted(by, reverse=True):
        here = set(by[pr])
        for c in by[pr]:
            after[c] = {c2 for c2 in after.get(c, ()) if c2 in here}
        for c in by[pr]:
            visit(c)
    return out


def _seg_bins(M, reach):
    """tile -> [(member, segment indices)]"""
    bins = {}
    for mi, m in enumerate(M):
        if m["kind"] == "lot":
            lo = np.floor((m["P"].min(0) - reach) / TILE).astype(int)
            hi = np.floor((m["P"].max(0) + reach) / TILE).astype(int)
            for tx in range(lo[0], hi[0] + 1):
                for ty in range(lo[1], hi[1] + 1):
                    bins.setdefault((tx, ty), {})[mi] = None
            continue
        if m["kind"] == "ring":
            R = m["rm"] + m["hr"] + reach
            c = m["c"]
            for tx in range(int(math.floor((c[0] - R) / TILE)), int(math.floor((c[0] + R) / TILE)) + 1):
                for ty in range(int(math.floor((c[1] - R) / TILE)), int(math.floor((c[1] + R) / TILE)) + 1):
                    bins.setdefault((tx, ty), {})[mi] = None
            continue
        A, B = m["A"], m["B"]
        h = np.maximum(m["ha"], m["hb"]) + reach
        x0 = np.floor((np.minimum(A[:, 0], B[:, 0]) - h) / TILE).astype(int)
        x1 = np.floor((np.maximum(A[:, 0], B[:, 0]) + h) / TILE).astype(int)
        y0 = np.floor((np.minimum(A[:, 1], B[:, 1]) - h) / TILE).astype(int)
        y1 = np.floor((np.maximum(A[:, 1], B[:, 1]) + h) / TILE).astype(int)
        for s in range(len(A)):
            for tx in range(x0[s], x1[s] + 1):
                for ty in range(y0[s], y1[s] + 1):
                    bins.setdefault((tx, ty), {}).setdefault(mi, []).append(s)
    return bins


def _dist_segs(X, Y, A, B, ha, hb, sh, chunk=48):
    """min over segments of (distance to the segment - half width there + shrink); also the argmin segment and the
    parameter t along it. X, Y flat arrays"""
    best = np.full(len(X), np.inf)
    arg = np.zeros(len(X), np.int64)
    tb = np.zeros(len(X))
    for c0 in range(0, len(A), chunk):
        a, b = A[c0:c0 + chunk], B[c0:c0 + chunk]
        abx, aby = (b[:, 0] - a[:, 0])[None], (b[:, 1] - a[:, 1])[None]
        L2 = np.maximum(abx * abx + aby * aby, 1e-12)
        px, py = X[:, None] - a[None, :, 0], Y[:, None] - a[None, :, 1]
        t = np.clip((px * abx + py * aby) / L2, 0.0, 1.0)
        d = np.hypot(px - t * abx, py - t * aby) - (ha[c0:c0 + chunk][None] + (hb - ha)[c0:c0 + chunk][None] * t) \
            + sh[c0:c0 + chunk][None]
        j = np.argmin(d, axis=1)
        dj = d[np.arange(len(X)), j]
        upd = dj < best
        best[upd] = dj[upd]
        arg[upd] = j[upd] + c0
        tb[upd] = t[np.arange(len(X)), j][upd]
    return best, arg, tb


def poly_sdf(X, Y, P):
    """signed distance of points from the closed polygon P (negative inside)"""
    import streets as ST
    X, Y = np.asarray(X, float).ravel(), np.asarray(Y, float).ravel()
    zr = np.zeros(len(P))
    d = _dist_segs(X, Y, P, np.roll(P, -1, axis=0), zr, zr, zr)[0]
    return np.where(ST._in_poly(X, Y, P), -d, d)


def _round_union(F, D, r):
    u1 = np.maximum(r - F, 0.0)
    u2 = np.maximum(r - D, 0.0)
    return np.maximum(r, np.minimum(F, D)) - np.sqrt(u1 * u1 + u2 * u2)


# ------------------------------------------------------------------------------------------------ loop helpers
class _Loop:
    """the loop road's centre line, edges, rows and the roundabout runs (cut rows) for cutting and snapping"""

    def __init__(self, L, rbs):
        self.x, self.y, self.hw = L["x"], L["y"], L["hw"]
        self.nx, self.ny = L["nx"], L["ny"]
        self.N = len(self.x)
        self.P = np.c_[self.x, self.y]
        self.EL = np.c_[self.x + self.nx * self.hw, self.y + self.ny * self.hw]     # build_track's L edge
        self.ER = np.c_[self.x - self.nx * self.hw, self.y - self.ny * self.hw]     # ... R edge
        nxt = (np.arange(self.N) + 1) % self.N
        self.seg = np.hypot(self.x[nxt] - self.x, self.y[nxt] - self.y)
        self.s = np.r_[0.0, np.cumsum(self.seg)[:-1]]
        self.len = float(self.seg.sum())
        self.in_rb = L["in_rb"]
        self.runs = []                               # (k0, k1, s0, run length, rb centre, reach)
        for rb in rbs:
            run = rb.get("loop_run")
            if run is None or not len(run):
                continue
            k0, k1 = int((run[0] - 1) % self.N), int((run[-1] + 1) % self.N)
            run_len = (self.s[k1] - self.s[k0]) % self.len
            self.runs.append((k0, k1, float(self.s[k0]), float(run_len), np.asarray(rb["c"], float),
                              rb["r_out"] + 30.0))
        cell = 16.0
        self.cell = cell
        self.grid = {}
        mx, my = (self.x + self.x[nxt]) / 2, (self.y + self.y[nxt]) / 2
        for i in range(self.N):
            self.grid.setdefault((int(mx[i] // cell), int(my[i] // cell)), []).append(i)

    def segs_near(self, x0, y0, x1, y1, pad):
        c = self.cell
        out = []
        for gx in range(int((x0 - pad) // c), int((x1 + pad) // c) + 1):
            for gy in range(int((y0 - pad) // c), int((y1 + pad) // c) + 1):
                out += self.grid.get((gx, gy), [])
        return np.array(sorted(set(out)), np.int64)

    def field(self, X, Y, segs):
        """true distance from the loop's edge (negative on it) and the run coordinate c (positive inside a
        roundabout's run, where the network replaces the loop) at points X, Y"""
        i0 = segs
        i1 = (segs + 1) % self.N
        d, j, t = _dist_segs(X, Y, self.P[i0], self.P[i1], self.hw[i0], self.hw[i1], np.zeros(len(i0)))
        c = np.full(len(X), -np.inf)
        if self.runs:
            sq = self.s[i0[j]] + t * self.seg[i0[j]]
            for k0, k1, s0, rl, cc, reach in self.runs:
                near = np.hypot(X - cc[0], Y - cc[1]) < reach
                if not near.any():
                    continue
                ds = (sq[near] - s0) % self.len
                inside = ds <= rl
                cv = np.where(inside, np.minimum(ds, rl - ds), -np.minimum(ds - rl, self.len - ds))
                for k, sg in ((k0, 1.0), (k1, -1.0)):           # beside a cut row: exactly its line
                    rx, ry = X[near] - self.x[k], Y[near] - self.y[k]
                    by = np.hypot(rx, ry) < 7.0
                    cv = np.where(by, sg * (rx * self.ny[k] - ry * self.nx[k]), cv)
                c[near] = np.maximum(c[near], cv)
        return d, c, i0[j], t


# ------------------------------------------------------------------------------------------------ tiles
def _tile_field(net, key):
    """field of one tile: (xs, ys, F (ny, nx), loop distance, run coordinate) - F < 0 on the network"""
    M, conn, bins = net["M"], net["conn"], net["bins"]
    tx, ty = key
    xs = (tx * NC + np.arange(-PAD, NC + PAD + 1)) * GRID
    ys = (ty * NC + np.arange(-PAD, NC + PAD + 1)) * GRID
    nc = NC + 2 * PAD
    F = np.full((nc + 1, nc + 1), CLIP)
    Pl = np.full((nc + 1, nc + 1), CLIP)
    own = np.full((nc + 1, nc + 1), -1, np.int64)
    kinds, rr = net["kind_of"], net["r_of"]
    ent = bins.get(key, {})
    # round a roundabout two arms join the ring, not each other: their 5-7 m corners paved the wedge between them and
    # the ring's round edge was gone
    cap = None
    for rb in net["rbs"]:
        c = rb["c"]
        R = rb["r_out"] + 16.0
        if c[0] + R < xs[0] or c[0] - R > xs[-1] or c[1] + R < ys[0] or c[1] - R > ys[-1]:
            continue
        t = np.clip((np.hypot(xs[None, :] - c[0], ys[:, None] - c[1]) - rb["r_out"] - 5.0) / 10.0, 0.0, 1.0)
        q = R_RB + (R_LOTS - R_RB) * t * t * (3 - 2 * t)
        cap = q if cap is None else np.minimum(cap, q)
    for mi in sorted(ent):                                 # loop, rings, then streets main roads first
        m = M[mi]
        if m["kind"] == "lot":
            bx0, by0 = m["P"].min(0) - R_MAX - 1.0
            bx1, by1 = m["P"].max(0) + R_MAX + 1.0
        elif m["kind"] == "ring":
            c = m["c"]
            R = m["rm"] + m["hr"] + R_MAX + 1.0
            bx0, bx1, by0, by1 = c[0] - R, c[0] + R, c[1] - R, c[1] + R
        else:
            sg = np.asarray(ent[mi], np.int64)
            A, B = m["A"][sg], m["B"][sg]
            h = float(np.max(np.maximum(m["ha"][sg], m["hb"][sg]))) + R_MAX + 1.0
            bx0, bx1 = min(A[:, 0].min(), B[:, 0].min()) - h, max(A[:, 0].max(), B[:, 0].max()) + h
            by0, by1 = min(A[:, 1].min(), B[:, 1].min()) - h, max(A[:, 1].max(), B[:, 1].max()) + h
        i0 = int(np.clip(math.floor((bx0 - xs[0]) / GRID), 0, nc))
        i1 = int(np.clip(math.ceil((bx1 - xs[0]) / GRID), 0, nc))
        j0 = int(np.clip(math.floor((by0 - ys[0]) / GRID), 0, nc))
        j1 = int(np.clip(math.ceil((by1 - ys[0]) / GRID), 0, nc))
        if i1 <= i0 or j1 <= j0:
            continue
        X, Y = np.meshgrid(xs[i0:i1 + 1], ys[j0:j1 + 1])
        X, Y = X.ravel(), Y.ravel()
        if m["kind"] == "ring":
            D = np.abs(np.hypot(X - m["c"][0], Y - m["c"][1]) - m["rm"]) - m["hr"]
        elif m["kind"] == "lot":
            D = poly_sdf(X, Y, m["P"])
            for Pb in m["bld"]:                              # not over a building standing on it
                D = np.maximum(D, 0.8 - poly_sdf(X, Y, Pb))
        else:
            D = _dist_segs(X, Y, A, B, m["ha"][sg], m["hb"][sg], m["sh"][sg])[0]
        for p_, u_, h_ in m.get("cuts") or ():
            if bx0 - 25.0 < p_[0] < bx1 + 25.0 and by0 - 25.0 < p_[1] < by1 + 25.0:
                a_ = (X - p_[0]) * u_[0] + (Y - p_[1]) * u_[1]
                o_ = np.abs((X - p_[0]) * -u_[1] + (Y - p_[1]) * u_[0])
                D = np.maximum(D, np.minimum(np.minimum(a_, h_ + 2.0 - a_), h_ + 3.0 - o_))
        if m["kind"] == "chain" and m["r"] <= 2.0:
            # a cycle path that runs close round a roundabout stays a path of its own behind a strip of grass (they melted
            # into one slab and the ring had a straight side)
            for rb in net["rbs"]:
                if bx0 - 20.0 < rb["c"][0] + rb["r_out"] and rb["c"][0] - rb["r_out"] < bx1 + 20.0 and \
                        by0 - 20.0 < rb["c"][1] + rb["r_out"] and rb["c"][1] - rb["r_out"] < by1 + 20.0:
                    D = np.maximum(D, rb["r_out"] + RB_STRIP - np.hypot(X - rb["c"][0], Y - rb["c"][1]))
        Dr = D                                               # the distance the corners' curves go by: far across a T, farther
        for foot, nm in m.get("tees") or ():
            if not (bx0 - 22.0 < foot[0] < bx1 + 22.0 and by0 - 22.0 < foot[1] < by1 + 22.0):
                continue
            px, py = X - foot[0], Y - foot[1]
            rq = np.hypot(px, py)
            if rq.min() > 20.0:
                continue
            bey = np.maximum(0.0, -(px * nm[0] + py * nm[1])) * np.clip((20.0 - rq) / 6.0, 0.0, 1.0)
            Dr = Dr + 2.5 * bey
        D = D.reshape(j1 - j0 + 1, i1 - i0 + 1)
        Dr = Dr.reshape(D.shape)
        Fs = F[j0:j1 + 1, i0:i1 + 1]
        Ps = Pl[j0:j1 + 1, i0:i1 + 1]
        Os = own[j0:j1 + 1, i0:i1 + 1]
        has = Os >= 0
        Oc = np.maximum(Os, 0)
        joined = has & conn[mi][Oc]
        if m["kind"] == "chain" and m["r"] <= 2.0:
            joined &= kinds[Oc] != 2
        r = np.minimum(m["r"], rr[Oc])
        ko = kinds[Oc]
        if m["kind"] == "lot":
            r = np.where(ko == 3, R_LOTS, R_LOT)
        elif m["kind"] == "ring":
            r = np.full(Os.shape, R_RB)
        elif m["kind"] == "chain":
            if m["r"] > 2.0:                                 # (a cycle path joins with its own small corners)
                r = np.where(ko == 2, R_RB, np.where(ko == 1, max(m["r"], R_LOOP), r))
        if cap is not None:
            q = cap[j0:j1 + 1, i0:i1 + 1]
            if m["kind"] == "chain" and m["r"] <= 2.0:          # a cycle path there: no wide corners that fill the strip of grass
                q = 0.4 + (q - R_RB) * 1.6 / (R_LOTS - R_RB)
            r = np.minimum(r, q)
        Fs[...] = np.where(joined, np.minimum(_round_union(Fs, Dr, r), np.minimum(Fs, D)), np.minimum(Fs, D))
        upd = D < Ps
        Ps[upd] = D[upd]
        Os[upd] = mi
    # a dual carriageway's narrow median stays grass: where its two sides join at the ends they count as streets that
    # meet, and the corners' curves would pave the strip (and bury its guardrail) all along
    md = net.get("med")
    if md is not None and len(md):
        md = md[(md[:, 0] > xs[0] - 8) & (md[:, 0] < xs[-1] + 8) & (md[:, 1] > ys[0] - 8) & (md[:, 1] < ys[-1] + 8)]
        if len(md):
            X, Y = np.meshgrid(xs, ys)
            strip = np.zeros(F.shape, bool)
            for x_, y_, g_ in md:
                strip |= (X - x_) ** 2 + (Y - y_) ** 2 < (g_ / 2 + 1.6) ** 2
            F = np.where(strip, np.maximum(F, Pl), F)
    # v101: a street that passes over the loop on a bridge does not join it: no corner curves down to the loop beside
    # its abutments (a black wall of asphalt from the deck's end to the road under it, Marko)
    for cx_, cy_, r_ in net.get("over") or ():
        if xs[0] - r_ < cx_ < xs[-1] + r_ and ys[0] - r_ < cy_ < ys[-1] + r_:
            m_ = np.hypot(xs[None, :] - cx_, ys[:, None] - cy_) < r_
            F = np.where(m_, np.maximum(F, Pl), F)
    # ease every corner (a small Gaussian on the distance field), then back to the tile itself
    ker = np.exp(-0.5 * (np.arange(-PAD, PAD + 1) * GRID / BLUR) ** 2)
    ker /= ker.sum()
    Fc = np.minimum(F, 6.0)
    G = sum(k_ * Fc[:, i:i + NC + 1] for i, k_ in enumerate(ker))
    F = sum(k_ * G[i:i + NC + 1] for i, k_ in enumerate(ker))
    xs, ys, own = xs[PAD:-PAD], ys[PAD:-PAD], own[PAD:-PAD, PAD:-PAD]
    for rb in net["rbs"]:                                  # (the blur drew the ring's edge 3 cm in)
        c, R = rb["c"], rb["r_out"] + 1.0
        if c[0] + R > xs[0] and c[0] - R < xs[-1] and c[1] + R > ys[0] and c[1] - R < ys[-1]:
            F = np.minimum(F, np.hypot(xs[None, :] - c[0], ys[:, None] - c[1]) - rb["r_out"])
    # islands
    for rb in net["rbs"]:
        c = rb["c"]
        if c[0] + rb["r_in"] < xs[0] or c[0] - rb["r_in"] > xs[-1] or c[1] + rb["r_in"] < ys[0] or \
                c[1] - rb["r_in"] > ys[-1]:
            continue
        X, Y = np.meshgrid(xs, ys)
        F = np.maximum(F, rb["r_in"] - np.hypot(X - c[0], Y - c[1]))
    # the loop road's own carriageway is cut out (but not where a roundabout's mesh replaces it)
    LP = net["loop"]
    segs = LP.segs_near(xs[0], ys[0], xs[-1], ys[-1], 12.0)
    dl = np.full(F.shape, np.inf)
    cr = np.full(F.shape, -np.inf)
    if len(segs):
        X, Y = np.meshgrid(xs, ys)
        d_, c_, _, _ = LP.field(X.ravel(), Y.ravel(), segs)
        dl, cr = d_.reshape(F.shape), c_.reshape(F.shape)
        F = np.maximum(F, -np.maximum(dl, cr))
    return xs, ys, F, dl, cr, own


def _bilinear(xs, ys, A, P):
    fx = np.clip((P[:, 0] - xs[0]) / GRID, 0, NC - 1e-9)
    fy = np.clip((P[:, 1] - ys[0]) / GRID, 0, NC - 1e-9)
    i, j = fx.astype(int), fy.astype(int)
    u, v = fx - i, fy - j
    return (A[j, i] * (1 - u) * (1 - v) + A[j, i + 1] * u * (1 - v) + A[j + 1, i] * (1 - u) * v +
            A[j + 1, i + 1] * u * v)


def _filled(xs, ys, F, lo, hi):
    """filled contour polygons of lo < F < hi: list of rings per polygon [(outer, hole, ...)]"""
    import contourpy
    cg = contourpy.contour_generator(xs, ys, F, name="serial", fill_type=contourpy.FillType.OuterOffset)
    pts, offs = cg.filled(lo, hi)
    out = []
    for P, O in zip(pts, offs):
        rings = []
        for a, b in zip(O[:-1], O[1:]):
            R = np.asarray(P[a:b], float)
            if len(R) > 1 and np.allclose(R[0], R[-1]):
                R = R[:-1]
            if len(R) >= 3:
                rings.append(R)
        if rings:
            out.append(rings)
    return out


def _on_border(R, xs, ys):
    e = 1e-7
    return (np.abs(R[:, 0] - xs[0]) < e) | (np.abs(R[:, 0] - xs[-1]) < e) | \
        (np.abs(R[:, 1] - ys[0]) < e) | (np.abs(R[:, 1] - ys[-1]) < e)


def _dp_keep(R, fixed, tol):
    """Douglas-Peucker on a closed ring between fixed points: bool keep mask"""
    n = len(R)
    keep = fixed.copy()
    if not keep.any():
        keep[0] = True
        keep[n // 2] = True
    idx = np.nonzero(keep)[0]
    for a, b in zip(idx, np.r_[idx[1:], idx[0] + n]):
        stack = [(a, b)]
        while stack:
            i, j = stack.pop()
            if j - i < 2:
                continue
            k = np.arange(i + 1, j)
            p, q = R[i % n], R[j % n]
            P = R[k % n]
            v = q - p
            L = math.hypot(v[0], v[1])
            if L < 1e-9:
                d = np.hypot(P[:, 0] - p[0], P[:, 1] - p[1])
            else:
                d = np.abs((P[:, 0] - p[0]) * v[1] - (P[:, 1] - p[1]) * v[0]) / L
            m = int(np.argmax(d))
            tm_ = tol if np.isscalar(tol) else float(tol[k % n].min())
            if d[m] > tm_:
                km = int(k[m])
                keep[km % n] = True
                stack += [(i, km), (km, j)]
    return keep


def _proj_poly(E, i, q):
    """projection of q on the polyline segment E[i] -> E[i+1] (wrapping): (point, t)"""
    a, b = E[i % len(E)], E[(i + 1) % len(E)]
    v = b - a
    L2 = max(float(v @ v), 1e-12)
    t = float(np.clip((q - a) @ v / L2, 0.0, 1.0))
    return a + v * t, t


def _snap_ring(R, fixed, net, xs, ys):
    """put outline points on the loop's edge / cut rows exactly; insert the loop's edge vertices between them.
    Returns (ring, fixed, snap) with snap rows (kind 0 free / 1 edge / 2 row / 3 loop vertex, i, t, side)"""
    LP = net["loop"]
    n = len(R)
    snap = np.zeros((n, 4))
    if n == 0:
        return R, fixed, snap
    x0, y0 = R.min(0)
    x1, y1 = R.max(0)
    segs = LP.segs_near(x0, y0, x1, y1, 2.0)
    if not len(segs):
        return R, fixed, snap
    d, c, i, t = LP.field(R[:, 0], R[:, 1], segs)
    cand = np.nonzero((np.abs(d) < SNAP) | ((np.abs(c) < SNAP) & (d < SNAP)))[0]
    if not len(cand):
        return R, fixed, snap
    R = R.copy()
    rows = {}
    for k0, k1, *_ in LP.runs:
        for k in (k0, k1):
            rows[k] = (LP.ER[k], LP.EL[k])
    for q in cand:
        p = R[q]
        # a cut row (the loop mesh's last row before a roundabout)
        done = False
        if c[q] > -SNAP and c[q] < SNAP and rows:
            k = min(rows, key=lambda k_: math.hypot(*(LP.P[k_] - p)))
            a, b = rows[k]
            v = b - a
            L2 = float(v @ v)
            u = float(np.clip((p - a) @ v / L2, 0.0, 1.0))
            foot = a + v * u
            if math.hypot(*(foot - p)) < SNAP + 0.05 and math.hypot(*(LP.P[k] - p)) < LP.hw[k] + SNAP + 0.1:
                if u * math.sqrt(L2) < SNAP:
                    foot, u = a.copy(), 0.0
                elif (1 - u) * math.sqrt(L2) < SNAP:
                    foot, u = b.copy(), 1.0
                R[q] = foot
                snap[q] = (2, k, u, 0)
                done = True
        if done or c[q] > 0.0 or abs(d[q]) >= SNAP:
            continue
        # the loop's edge (the side the point is on)
        j = int(i[q])
        best = None
        for side, E in ((1, LP.EL), (-1, LP.ER)):
            for jj in (j - 1, j, j + 1):
                jj %= LP.N
                if LP.in_rb[jj] and LP.in_rb[(jj + 1) % LP.N]:
                    continue
                f, tt = _proj_poly(E, jj, p)
                dd = math.hypot(*(f - p))
                if best is None or dd < best[0]:
                    best = (dd, f, jj, tt, side)
        if best is not None and best[0] < SNAP + 0.1:
            R[q] = best[1]
            snap[q] = (1, best[2], best[3], best[4])
    fixed = fixed | (snap[:, 0] > 0)
    # insert the loop's own vertices between neighbouring points on the same edge, and the row corners
    outR, outF, outS = [], [], []
    for q in range(n):
        outR.append(R[q]); outF.append(fixed[q]); outS.append(snap[q])
        q2 = (q + 1) % n
        a, b = snap[q], snap[q2]
        if a[0] == 1 and b[0] == 1 and a[3] == b[3]:
            ja, jb = int(a[1]), int(b[1])
            dj = (jb - ja + LP.N // 2) % LP.N - LP.N // 2
            if 0 < abs(dj) < 40:
                E = LP.EL if a[3] > 0 else LP.ER
                step = 1 if dj > 0 else -1
                for m in range(1, abs(dj) + 1):
                    v = (ja + (m if step > 0 else -m + 1)) % LP.N
                    outR.append(E[v].copy()); outF.append(True); outS.append(np.array([3, v, 0.0, a[3]]))
        elif (a[0] == 2) != (b[0] == 2) and (a[0] in (1, 2)) and (b[0] in (1, 2)):
            r_, e_ = (a, b) if a[0] == 2 else (b, a)
            k = int(r_[1])
            corner = LP.ER[k] if e_[3] < 0 else LP.EL[k]
            pa, pb = R[q], R[q2]
            if math.hypot(*(corner - pa)) > 1e-4 and math.hypot(*(corner - pb)) > 1e-4:
                outR.append(corner.copy()); outF.append(True); outS.append(np.array([3, k, 0.0, e_[3]]))
    # drop duplicates (two points snapped onto the same spot): the snapped / fixed one stays
    R2, F2, S2 = [], [], []
    for p, f, s in zip(outR, outF, outS):
        if R2 and math.hypot(p[0] - R2[-1][0], p[1] - R2[-1][1]) < 1e-4:
            if s[0] > S2[-1][0] or (f and not F2[-1]):
                R2[-1], F2[-1], S2[-1] = p, f, s
            continue
        R2.append(p); F2.append(f); S2.append(s)
    while len(R2) > 1 and math.hypot(R2[0][0] - R2[-1][0], R2[0][1] - R2[-1][1]) < 1e-4:
        if S2[-1][0] > S2[0][0] or (F2[-1] and not F2[0]):
            R2[0], F2[0], S2[0] = R2[-1], F2[-1], S2[-1]
        R2.pop(); F2.pop(); S2.pop()
    return np.array(R2), np.array(F2, bool), np.array(S2)


def _process_ring(R, net, xs, ys):
    """one outline ring of a tile: border points thinned (the same in both tiles), snapped to the loop, simplified,
    resampled. Returns (points, snap)"""
    bd = _on_border(R, xs, ys)
    # border grid nodes: every 3rd kept (by their global index, so the neighbouring tile keeps the same ones)
    gi = np.round(R / GRID)
    node = bd & (np.abs(R[:, 0] / GRID - gi[:, 0]) < 1e-6) & (np.abs(R[:, 1] / GRID - gi[:, 1]) < 1e-6)
    corner = ((np.abs(R[:, 0] - xs[0]) < 1e-7) | (np.abs(R[:, 0] - xs[-1]) < 1e-7)) & \
        ((np.abs(R[:, 1] - ys[0]) < 1e-7) | (np.abs(R[:, 1] - ys[-1]) < 1e-7))
    on_x =(np.abs(R[:, 0] - xs[0]) < 1e-7) | (np.abs(R[:, 0] - xs[-1]) < 1e-7)
    keep_node = np.where(on_x, gi[:, 1].astype(np.int64) % 3 == 0, gi[:, 0].astype(np.int64) % 3 == 0)
    drop = node & ~keep_node & ~corner
    # (a border node next to a contour crossing stays, so the outline's turn onto the border is not cut)
    nb = np.roll(bd & ~node, 1) | np.roll(bd & ~node, -1)
    drop &= ~nb
    R = R[~drop]
    bd = bd[~drop]
    if len(R) < 3:
        return None, None
    R, fixed, snap = _snap_ring(R, bd.copy(), net, xs, ys)
    if len(R) < 3:
        return None, None
    tol = np.full(len(R), DP_TOL)
    for rb in net.get("rbs") or ():
        tol[np.hypot(R[:, 0] - rb["c"][0], R[:, 1] - rb["c"][1]) < rb["r_out"] + 10.0] = RB_TOL
    keep = _dp_keep(R, fixed, tol)
    R, snap, fixed = R[keep], snap[keep], fixed[keep]
    # resample long edges (not along the loop's edge: those lie on its own straight segments)
    outR, outS = [], []
    n = len(R)
    for q in range(n):
        p, p2 = R[q], R[(q + 1) % n]
        outR.append(p); outS.append(snap[q])
        if snap[q][0] > 0 and snap[(q + 1) % n][0] > 0:
            continue
        L = math.hypot(*(p2 - p))
        m = int(math.ceil(L / SEG_MAX))
        for k in range(1, m):
            outR.append(p + (p2 - p) * k / m); outS.append(np.zeros(4))
    return np.array(outR), np.array(outS)


def _in_rings(P, rings):
    import streets as ST
    ins = np.zeros(len(P), bool)
    for R in rings:
        ins ^= ST._in_poly(P[:, 0], P[:, 1], R)
    return ins


def _seg_dist_min(P, rings):
    """distance from points P to the nearest outline edge"""
    E0 = np.vstack([R for R in rings])
    E1 = np.vstack([np.roll(R, -1, axis=0) for R in rings])
    best = np.full(len(P), np.inf)
    for c0 in range(0, len(E0), 256):
        a, b = E0[c0:c0 + 256], E1[c0:c0 + 256]
        v = b - a
        L2 = np.maximum((v * v).sum(1), 1e-12)
        px, py = P[:, None, 0] - a[None, :, 0], P[:, None, 1] - a[None, :, 1]
        t = np.clip((px * v[None, :, 0] + py * v[None, :, 1]) / L2[None], 0, 1)
        d = np.hypot(px - t * v[None, :, 0], py - t * v[None, :, 1]).min(1)
        best = np.minimum(best, d)
    return best


def _cdt(rings, inner):
    """constrained Delaunay of the outline rings + interior points; triangles inside. -> (V2, F, index of the
    original input point per output vertex)"""
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    pts = np.vstack(rings + ([inner] if len(inner) else []))
    edges, o = [], 0
    for R in rings:
        n = len(R)
        edges += [(o + k, o + (k + 1) % n) for k in range(n)]
        o += n
    ov, _, of, orig, _, _ = delaunay_2d_cdt([Vector(p) for p in pts.tolist()], edges, [], 0, 1e-6)
    V = np.array([(v[0], v[1]) for v in ov])
    F = np.array([f for f in of if len(f) == 3], np.int64)
    src = np.array([o_[0] if len(o_) else -1 for o_ in orig], np.int64)
    if not len(F):
        return V, F, src
    cen = V[F].mean(1)
    F = F[_in_rings(cen, rings)]
    return V, F, src


def prepare(S, L, log=print, bbox=None, trace=False):
    """the network's outline and 2D mesh (no heights yet), the footpath band, the field for the terrain.
    L = dict(x, y, nx, ny, hw (per loop sample), near (P -> (index, distance to the loop centre line)))"""
    t0 = time.time()
    rbs = S.get("rbs") or []
    N = len(L["x"])
    in_rb = np.zeros(N, bool)
    for rb in rbs:
        if rb.get("loop_run") is not None:
            in_rb[rb["loop_run"]] = True
    L = dict(L, in_rb=in_rb)
    M, conn, chain_of = _members(S, L, log=log)
    net = dict(M=M, conn=conn, rbs=rbs, loop=_Loop(L, rbs), chain_of=chain_of)
    import streets as ST_
    md_ = [np.c_[M_, g_][g_ < 8.0] for M_, g_ in ST_.medians(dict(ways=S["ways"]))]
    md_ += ST_.dual_medians(S)                         # v101: a dual road whose other side is the loop (Veszprem, road 8)
    net["med"] = np.vstack(md_) if md_ else np.zeros((0, 3))
    import bridges_auto as BA_
    net["over"] = BA_.over_loop(S, L["x"], L["y"], 14.0)
    if net["over"]:
        log("road network: %d bridges over the loop road, kept off it" % len(net["over"]))
    try:
        import wear as WR
        WR.potholes(S, L, log=log)
    except Exception as e:  # noqa
        log("potholes skipped:", e)
        S["potholes"] = np.zeros((0, 4))
    net["kind_of"] = np.array([{"chain": 0, "loop": 1, "ring": 2, "lot": 3}[m["kind"]] for m in M])
    net["r_of"] = np.array([m["r"] for m in M])
    net["bins"] = _seg_bins(M, R_MAX + 1.5 + PAD * GRID)
    keys = sorted(k for k, ent in net["bins"].items() if any(M[mi]["kind"] != "loop" for mi in ent))
    if bbox is not None:                               # (tests: only the tiles over bbox = (x0, y0, x1, y1))
        keys = [k for k in keys if bbox[0] - TILE <= k[0] * TILE <= bbox[2] and bbox[1] - TILE <= k[1] * TILE <= bbox[3]]
    fields = {}
    Vs, Fs, Ss, Ws, WFs, As, AFs = [], [], [], [], [], [], []
    nv = nw = na = 0
    main_tiles = {}
    for w in S["ways"]:
        if w["cls"] in MAIN_CLASSES:
            for k_ in set(map(tuple, np.floor(w["P"] / TILE).astype(int).tolist())):
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        main_tiles[(k_[0] + dx, k_[1] + dy)] = True
    tm = dict(field=0.0, outline=0.0, lattice=0.0, cdt=0.0, walk=0.0)
    for key in keys:
        if trace:
            print("tile", key, flush=True)
        t1 = time.time()
        xs, ys, F, dl, cr, own = _tile_field(net, key)
        fields[key] = np.clip(F, -CLIP, CLIP).astype(np.float16)
        t2 = time.time(); tm["field"] += t2 - t1
        # footpath band (also in a tile that holds only the band's edge)
        if (F < WALK[1]).any() and (F > WALK[0]).any():
            wr2 = []
            for poly in _filled(xs, ys, F, WALK[0], WALK[1]):
                for R in poly:
                    R2, _ = _process_ring(R, dict(net, loop=_NoLoop()), xs, ys)
                    if R2 is not None:
                        wr2.append(R2)
            if wr2:
                try:
                    Vw, Fw, _ = _cdt(wr2, np.zeros((0, 2)))
                    if len(Fw):
                        Ws.append(Vw); WFs.append(Fw + nw)
                        nw += len(Vw)
                except Exception:  # noqa
                    pass
        # the main streets' footpath band (only where a main street is in the tile)
        if main_tiles.get(key) and (F < WALK_A[1]).any() and (F > WALK_A[0]).any():
            wr2 = []
            for poly in _filled(xs, ys, F, WALK_A[0], WALK_A[1]):
                for R in poly:
                    R2, _ = _process_ring(R, dict(net, loop=_NoLoop()), xs, ys)
                    if R2 is not None:
                        wr2.append(R2)
            if wr2:
                try:
                    Vw, Fw, _ = _cdt(wr2, np.zeros((0, 2)))
                    if len(Fw):
                        As.append(Vw); AFs.append(Fw + na)
                        na += len(Vw)
                except Exception:  # noqa
                    pass
        t3 = time.time(); tm["walk"] += t3 - t2
        if not (F < 0).any():
            continue
        rings, snaps = [], []
        for poly in _filled(xs, ys, F, -1e30, 0.0):
            for ri, R in enumerate(poly):
                if ri > 0 and 0.5 * abs(float(np.sum(R[:, 0] * np.roll(R[:, 1], -1) -
                                                     np.roll(R[:, 0], -1) * R[:, 1]))) < MIN_HOLE:
                    continue                                   # a sliver of grass inside the asphalt
                R2, S2 = _process_ring(R, net, xs, ys)
                if R2 is not None:
                    rings.append(R2)
                    snaps.append(S2)
        t4 = time.time(); tm["outline"] += t4 - t3
        if not rings:
            continue
        # interior lattice (global, so tiles agree): 2 m, 1 m near the loop road
        inner = []
        dlf = np.where(np.isfinite(dl), dl, 99.0)
        for step in (LAT, LAT_NEAR):
            gx = np.arange(math.floor(xs[0] / step) * step + step / 2, xs[-1], step)
            gy = np.arange(math.floor(ys[0] / step) * step + step / 2, ys[-1], step)
            gx = gx[(gx > xs[0] + 0.05) & (gx < xs[-1] - 0.05)]
            gy = gy[(gy > ys[0] + 0.05) & (gy < ys[-1] - 0.05)]
            if not len(gx) or not len(gy):
                continue
            G = np.stack(np.meshgrid(gx, gy), -1).reshape(-1, 2)
            G = G[_bilinear(xs, ys, F, G) < -0.2]
            if len(G):
                near_ = _bilinear(xs, ys, dlf, G) < NEAR_LOOP
                G = G[near_] if step == LAT_NEAR else G[~near_]
            if len(G):
                G = G[_in_rings(G, rings)]
            if len(G):
                G = G[_seg_dist_min(G, rings) > 0.45 * step]
            if len(G):
                inner.append(G)
        if S.get("potholes") is not None and len(S["potholes"]):
            import wear as WR
            hp_, hc_ = WR.inner_points(S, xs[0], ys[0], xs[-1], ys[-1])
            if len(hp_):
                hp_ = hp_[(_bilinear(xs, ys, F, hp_) < -0.3)]
                if len(hp_):
                    hp_ = hp_[_in_rings(hp_, rings)]
                if len(hp_):
                    inner = [G_[np.hypot(*(G_[:, None, :] - hc_[None]).transpose(2, 0, 1)).min(1) > 1.4] for G_ in inner]
                    inner.append(hp_)
        if S.get("rail_lines"):
            # level crossings: rows of points along the rails (the rise, the flangeways, the panel joints)
            import railway as RW
            rp_, rc_ = RW.mesh_points(S, xs[0], ys[0], xs[-1], ys[-1])
            if len(rp_):
                rp_ = rp_[_bilinear(xs, ys, F, rp_) < -0.12]
                if len(rp_):
                    rp_ = rp_[_in_rings(rp_, rings)]
                if len(rp_):
                    rp_ = rp_[_seg_dist_min(rp_, rings) > 0.1]
                if len(rp_):
                    inner = [G_[np.hypot(*(G_[:, None, :] - rc_[None]).transpose(2, 0, 1)).min(1) > RW.XING_REACH + 0.3]
                             for G_ in inner if len(G_)]
                    inner.append(rp_)
        inner = np.vstack(inner) if inner else np.zeros((0, 2))
        t5 = time.time(); tm["lattice"] += t5 - t4
        try:
            V, Fc, src = _cdt(rings, inner)
        except Exception as e:  # noqa
            log("road network: tile %s triangulation failed: %s" % (key, e))
            continue
        tm["cdt"] += time.time() - t5
        if not len(Fc):
            continue
        sn = np.vstack(snaps)
        Sv = np.zeros((len(V), 4))
        okv = (src >= 0) & (src < len(sn))
        Sv[okv] = sn[src[okv]]
        Vs.append(V); Fs.append(Fc + nv); Ss.append(Sv)
        nv += len(V)
    log("road network: time per stage " + ", ".join("%s %.0f s" % kv for kv in tm.items()))
    net["fields"] = fields
    V2, F2, Sv = _weld(Vs, Fs, Ss)
    V2, F2, Sv, n_loose = _drop_small(V2, F2, Sv)
    net["V2"], net["F"], net["snap"] = V2, F2, Sv
    if Ws:
        Vw, Fw, _ = _weld(Ws, WFs, [np.zeros((len(v), 4)) for v in Ws])
        net["walk"] = (Vw, Fw)
    if As:
        Vw, Fw, _ = _weld(As, AFs, [np.zeros((len(v), 4)) for v in As])
        net["walk_a"] = (Vw, Fw)
    S["net"] = net
    area = 0.0
    if len(F2):
        P3 = V2[F2]
        area = 0.5 * float(np.abs((P3[:, 1, 0] - P3[:, 0, 0]) * (P3[:, 2, 1] - P3[:, 0, 1]) -
                                  (P3[:, 2, 0] - P3[:, 0, 0]) * (P3[:, 1, 1] - P3[:, 0, 1])).sum())
    log("road network: one surface of %.2f km2 in %d tiles - %d vertices, %d triangles, %d on the loop's edge, "
        "%.0f s" % (area / 1e6, len(keys), len(V2), len(F2), int((Sv[:, 0] > 0).sum()), time.time() - t0))
    return net


class _NoLoop:
    runs = []

    def segs_near(self, *a):
        return np.zeros(0, np.int64)


def _drop_small(V, F, Sn):
    """connected pieces under MIN_PIECE m2 dropped (slivers beside the loop road)"""
    if not len(F):
        return V, F, Sn, 0
    lab = np.arange(len(V))
    E = np.vstack([F[:, [0, 1]], F[:, [1, 2]]])
    for _ in range(200):                               # label propagation with pointer jumping
        m = np.minimum(lab[E[:, 0]], lab[E[:, 1]])
        new = lab.copy()
        np.minimum.at(new, E[:, 0], m)
        np.minimum.at(new, E[:, 1], m)
        new = new[new]
        if (new == lab).all():
            break
        lab = new
    P = V[F]
    ar = 0.5 * np.abs((P[:, 1, 0] - P[:, 0, 0]) * (P[:, 2, 1] - P[:, 0, 1]) -
                      (P[:, 2, 0] - P[:, 0, 0]) * (P[:, 1, 1] - P[:, 0, 1]))
    tot = np.bincount(lab[F[:, 0]], ar, minlength=len(V))
    keep = tot[lab[F[:, 0]]] >= MIN_PIECE
    used, loc = np.unique(F[keep], return_inverse=True)
    return V[used], loc.reshape(-1, 3), Sn[used], int((~keep).sum())


def _weld(Vs, Fs, Ss):
    if not Vs:
        return np.zeros((0, 2)), np.zeros((0, 3), np.int64), np.zeros((0, 4))
    V = np.vstack(Vs)
    F = np.vstack(Fs)
    Sn = np.vstack(Ss)
    q = np.round(V / 1e-4).astype(np.int64)
    key = q[:, 0] * (2 ** 31) + q[:, 1]
    u, first, inv = np.unique(key, return_index=True, return_inverse=True)
    inv = inv.ravel()
    V2 = V[first]
    S2 = np.zeros((len(u), 4))
    order = np.argsort(Sn[:, 0])                         # a snapped copy wins over a free one
    S2[inv[order]] = Sn[order]
    F2 = inv[F]
    ok = (F2[:, 0] != F2[:, 1]) & (F2[:, 1] != F2[:, 2]) & (F2[:, 0] != F2[:, 2])
    return V2, F2[ok], S2


# ------------------------------------------------------------------------------------------------ queries
def field_at(S, P):
    """the network's field at points P (n, 2): < 0 on the asphalt, ~ the distance from the kerb outside"""
    net = S.get("net")
    P = np.asarray(P, float).reshape(-1, 2)
    out = np.full(len(P), CLIP)
    if not net:
        return out
    tk = np.floor(P / TILE).astype(np.int64)
    keys, inv = np.unique(tk, axis=0, return_inverse=True)
    inv = inv.ravel()
    order = np.argsort(inv, kind="stable")
    bounds = np.searchsorted(inv[order], np.arange(len(keys) + 1))
    for ki, k in enumerate(keys):
        A = net["fields"].get((int(k[0]), int(k[1])))
        if A is None:
            continue
        sel = order[bounds[ki]:bounds[ki + 1]]
        xs = (int(k[0]) * NC + np.arange(NC + 1)) * GRID
        ys = (int(k[1]) * NC + np.arange(NC + 1)) * GRID
        out[sel] = _bilinear(xs, ys, A.astype(np.float32), P[sel])
    return out


def _owner(S, Q):
    """nearest street (way index, -1 = none within reach) and the nearest point of its centre line"""
    import streets as ST
    ST.tables(S)
    G = ST._grid(S)
    own = np.full(len(Q), -1, np.int64)
    C = Q.copy()
    for c0 in range(0, len(Q), 60000):
        q = Q[c0:c0 + 60000]
        qi, gi = ST._pairs(G, q)
        if not len(qi):
            continue
        k, d, z, tr, Ls, bey, term = ST._project(S, G, q, qi, gi)
        dd = d - S["shw"][k]
        o = np.lexsort((dd, qi))
        qi, k, tr = qi[o], k[o], tr[o]
        u = np.r_[True, qi[1:] != qi[:-1]]
        qi, k, tr = qi[u], k[u], np.clip(tr[u], 0, 1)
        own[c0 + qi] = S["swid"][k]
        C[c0 + qi, 0] = S["sx"][k] + (S["sx"][k + 1] - S["sx"][k]) * tr
        C[c0 + qi, 1] = S["sy"][k] + (S["sy"][k + 1] - S["sy"][k]) * tr
    return own, C


def kerb_at(S, Q):
    """1 where the road's edge next to Q has a kerb (town streets, their junctions and roundabouts, car parks in
    town), else 0"""
    Q = np.asarray(Q, float).reshape(-1, 2)
    if not len(Q):
        return np.zeros(0)
    ways = S["ways"]
    own, _ = _owner(S, Q)
    has = np.array([bool(w.get("town")) and w["cls"] in TOWN_CLASSES for w in ways] + [False])
    town = np.array([bool(w.get("town")) or w["cls"] in ("service", "cycleway") for w in ways] + [False])
    f = has[own].astype(float)
    for lt in S.get("lots") or ():
        if lt["area"] < 200.0 or lt["tags"].get("amenity") != "parking":
            continue
        x0, y0 = lt["P"].min(0) - 3.0
        x1, y1 = lt["P"].max(0) + 3.0
        k = np.nonzero((Q[:, 0] > x0) & (Q[:, 0] < x1) & (Q[:, 1] > y0) & (Q[:, 1] < y1))[0]
        if len(k):
            k = k[np.abs(poly_sdf(Q[k, 0], Q[k, 1], lt["P"])) < 2.9]
            f[k] = np.where(town[own[k]], 1.0, f[k])
    return f


def surface_raw(S, Q):
    """absolute height of the solved street surface at Q (the nearest street's, blended where streets meet)"""
    import streets as ST
    Q = np.asarray(Q, float).reshape(-1, 2)
    own, C = _owner(S, Q)
    return ST._z_fill(S, Q, own=own, C=C)


def settle(S, loop_z, zr, log=print):
    """the final asphalt height of every vertex of the network: net["A"] (absolute). Where one street's surface hands
    over to another's the solved heights jump by centimetres (stepped facets across big junctions): there the surface
    is drawn through the heights around (a local plane fitted to everything within 7 m, three passes), fading out
    5-13 m from the seam. On the loop road's edge exactly its height."""
    import streets as ST
    from mathutils import kdtree
    net = S.get("net")
    if not net or not len(net["V2"]):
        return
    t0 = time.time()
    net.pop("A", None)
    V, F, Sn = net["V2"], net["F"], net["snap"]
    n = len(V)
    A = surface_raw(S, V) + LIFT
    zl, de = loop_z(V)
    wl = ST.own_level(S, V, A, zl, de, ST.loop_w(de))
    A = A * (1 - wl) + np.asarray(zl, float) * wl
    zr = np.asarray(zr, float)
    Nl = len(zr)
    fx = Sn[:, 0] > 0
    k, i, t = Sn[:, 0].astype(int), Sn[:, 1].astype(int) % Nl, Sn[:, 2]
    A = np.where(k == 1, zr[i] * (1 - t) + zr[(i + 1) % Nl] * t, np.where(k >= 2, zr[i], A))
    own, _ = _owner(S, V)
    co = np.asarray(net["chain_of"])
    ch = np.where(own >= 0, co[np.maximum(own, 0)], -1)
    E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    seam = ch[E[:, 0]] != ch[E[:, 1]]
    seeds = np.unique(E[seam])
    if len(seeds):
        kd = kdtree.KDTree(len(seeds))
        for q, v in enumerate(seeds):
            kd.insert((V[v, 0], V[v, 1], 0.0), q)
        kd.balance()
        d = np.array([kd.find((p[0], p[1], 0.0))[2] for p in V])
        tt = np.clip((d - 5.0) / 8.0, 0.0, 1.0)
        al = (1.0 - tt * tt * (3 - 2 * tt)) * (1.0 - wl ** 2)
        al[fx] = 0.0
        z = np.nonzero(al > 0.01)[0]
        R, sg = 7.0, 2.8
        key = np.floor(V / R).astype(np.int64)
        kk = key[:, 0] * 1000003 + key[:, 1]
        o = np.argsort(kk, kind="stable")
        sk = kk[o]
        A0 = A.copy()
        jump0 = np.abs(A[E[seam][:, 0]] - A[E[seam][:, 1]])
        for _ in range(3):
            Anew = A.copy()
            for c0 in range(0, len(z), 20000):
                q = z[c0:c0 + 20000]
                I, J = [], []
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        kq = (key[q, 0] + dx) * 1000003 + key[q, 1] + dy
                        lo = np.searchsorted(sk, kq, "left")
                        cnt = np.searchsorted(sk, kq, "right") - lo
                        tot = int(cnt.sum())
                        if tot:
                            I.append(np.repeat(np.arange(len(q)), cnt))
                            J.append(o[np.repeat(lo - (np.cumsum(cnt) - cnt), cnt) + np.arange(tot)])
                I, J = np.concatenate(I), np.concatenate(J)
                D = V[J] - V[q[I]]
                r2 = (D * D).sum(1)
                ok = (r2 < R * R) & (np.abs(A[J] - A[q[I]]) < 0.9)
                I, J, D, r2 = I[ok], J[ok], D[ok], r2[ok]
                w = np.exp(-r2 / sg ** 2)
                m = len(q)
                bc = lambda x: np.bincount(I, x, minlength=m)                       # noqa: E731
                zj = A[J] - A[q[I]]
                s0, sx_, sy_ = bc(w), bc(w * D[:, 0]), bc(w * D[:, 1])
                M = np.empty((m, 3, 3))
                M[:, 0, 0], M[:, 0, 1], M[:, 0, 2] = s0, sx_, sy_
                M[:, 1, 1], M[:, 1, 2], M[:, 2, 2] = bc(w * D[:, 0] ** 2), bc(w * D[:, 0] * D[:, 1]), bc(w * D[:, 1] ** 2)
                M[:, 1, 0], M[:, 2, 0], M[:, 2, 1] = M[:, 0, 1], M[:, 0, 2], M[:, 1, 2]
                M[:, 1, 1] += 1e-3 * s0 + 1e-9
                M[:, 2, 2] += 1e-3 * s0 + 1e-9
                b = np.stack([bc(w * zj), bc(w * D[:, 0] * zj), bc(w * D[:, 1] * zj)], 1)
                fit = np.linalg.solve(M, b[..., None])[:, 0, 0]
                Anew[q] = A[q] + al[q] * fit
            A = Anew
        jump1 = np.abs(A[E[seam][:, 0]] - A[E[seam][:, 1]])
        for q_ in np.argsort(-jump1)[:400:40]:
            e_ = E[seam][q_]
            log("   step %.2f m at (%.0f, %.0f): ways %s" % (jump1[q_], V[e_[0], 0], V[e_[0], 1], [(S["ways"][int(own[v_])]["id"], S["ways"][int(own[v_])]["cls"]) for v_ in e_ if own[v_] >= 0]))
        le = np.maximum(np.hypot(*(V[E[seam][:, 0]] - V[E[seam][:, 1]]).T), 0.05)
        log("road network: junction surfaces drawn smooth at %d vertices (moved up to %.2f m, RMS %.3f); steepest step where "
            "streets meet %.0f %% -> %.0f %% (99%%: %.0f %% -> %.0f %%), %.0f s" % (
                len(z), float(np.abs(A - A0).max()), float(np.sqrt(np.mean((A - A0)[z] ** 2))),
                100 * float((jump0 / le).max()), 100 * float((jump1 / le).max()),
                100 * float(np.percentile(jump0 / le, 99)), 100 * float(np.percentile(jump1 / le, 99)), time.time() - t0))
    try:
        import wear as WR
        own_, C_ = _owner(S, V)
        ways_ = S["ways"]
        hw_ = np.array([w["w"] / 2 for w in ways_] + [0.0])
        back_ = np.array([WR.is_back(w) for w in ways_] + [False])
        o_ = np.where(own_ >= 0, own_, len(ways_))
        ob_ = (back_[o_] & (np.hypot(*(V - C_).T) < hw_[o_] + 1.5)).astype(float)
        from mathutils import kdtree
        mk_ = np.nonzero(~back_[S["swid"]] & ~S["scyc"])[0]
        md_ = np.full(len(V), 99.0)
        if len(mk_):
            km_ = kdtree.KDTree(len(mk_))
            for i_, j_ in enumerate(mk_):
                km_.insert((float(S["sx"][j_]), float(S["sy"][j_]), 0.0), i_)
            km_.balance()
            for i_, (a_, b_) in enumerate(V):
                _, j_, d_ = km_.find((float(a_), float(b_), 0.0))
                md_[i_] = d_ - float(S["shw"][mk_[j_]])
        _, dl_ = loop_z(V)
        A, n_ph = WR.apply(S, V, A, ob_, md_, np.asarray(dl_, float))
        net["back_vert"] = ob_
        log("back roads: %d potholes pressed into the surface (%d vertices), undulations on %d vertices" % (
            len(S.get("potholes", ())), n_ph, int((ob_ > 0).sum())))
    except Exception as e:  # noqa
        import traceback
        log("back road wear skipped:", e)
        traceback.print_exc()
    if S.get("rail_lines"):
        try:
            import railway as RW
            A, _ = RW.apply_surface(S, V, A, lambda P_: field_at(S, P_), log=log)
        except Exception as e:  # noqa
            import traceback
            log("level crossings in the surface skipped:", e)
            traceback.print_exc()
    net["A"] = A
    net.pop("bvh2", None)


def _interp(S, Q):
    """asphalt height (absolute) at Q from the settled network mesh: on it its surface, beside it its nearest edge's.
    Returns (z, distance to the network)"""
    from mathutils.bvhtree import BVHTree
    net = S["net"]
    if "bvh2" not in net:
        net["bvh2"] = BVHTree.FromPolygons([(float(a), float(b), 0.0) for a, b in net["V2"]], net["F"].tolist(), all_triangles=True)
    V, F, A, find = net["V2"], net["F"], net["A"], net["bvh2"].find_nearest
    m = len(Q)
    idx = np.zeros(m, np.int64)
    P = np.zeros((m, 2))
    d = np.full(m, 1e9)
    for q in range(m):
        h = find((float(Q[q, 0]), float(Q[q, 1]), 0.0), 40.0)
        if h[0] is not None:
            idx[q] = h[2]
            P[q] = h[0].x, h[0].y
            d[q] = h[3]
    T = F[idx]
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    den = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
    den = np.where(np.abs(den) < 1e-12, 1e-12, den)
    l0 = np.clip(((b[:, 1] - c[:, 1]) * (P[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (P[:, 1] - c[:, 1])) / den, 0, 1)
    l1 = np.clip(((c[:, 1] - a[:, 1]) * (P[:, 0] - c[:, 0]) + (a[:, 0] - c[:, 0]) * (P[:, 1] - c[:, 1])) / den, 0, 1)
    l2 = np.clip(1.0 - l0 - l1, 0, 1)
    sm = l0 + l1 + l2
    return (l0 * A[T[:, 0]] + l1 * A[T[:, 1]] + l2 * A[T[:, 2]]) / sm, d


def surface(S, Q):
    """absolute height of the street surface under the network at Q (before the lift)"""
    Q = np.asarray(Q, float).reshape(-1, 2)
    if "A" not in S["net"]:
        return surface_raw(S, Q)
    z, d = _interp(S, Q)
    z = z - LIFT
    far = d > 30.0
    if far.any():
        z[far] = surface_raw(S, Q[far])
    return z


def height(B, S, Q):
    """scene height of the network's asphalt at Q"""
    import streets as ST
    Q = np.asarray(Q, float).reshape(-1, 2)
    zb = float(B.c.get("base", 0.0))
    z = surface(S, Q) - zb + LIFT
    if not len(Q) or "A" in S["net"]:
        return z                                          # (the settled surface has the loop road in it)
    hwm = float(np.max(B.hwv)) if B.hwv is not None else float(B.hw)
    dn = np.array([B.nearest(float(a), float(b))[1] for a, b in Q])
    near = np.nonzero(dn < hwm + ST.LOOP_BLEND + 1.0)[0]
    if len(near):
        z[near] = ST.loop_blend(B, Q[near], z[near], flat=True)
    return z


def terrain_points(S, loop_z=None):
    """ground for the terrain triangulation under and beside the network: (P (n, 2), Z (n,) absolute)"""
    import streets as ST
    net = S.get("net")
    if not net or not len(net["V2"]):
        return np.zeros((0, 2)), np.zeros(0)
    LP = net["loop"]
    Ps, Ds = [], []
    # a lattice 8 cm under the asphalt (the network's own interior vertices and a 2.5 m lattice)
    # (the ground under the asphalt itself is dropped from the terrain: only a rim under its edge is needed)
    for lev, step in ((-0.26, 2.4), (0.15, 1.6), (0.3, 2.4), (2.5, 6.0)):
        pts = []
        for key, A in net["fields"].items():
            xs = (key[0] * NC + np.arange(NC + 1)) * GRID
            ys = (key[1] * NC + np.arange(NC + 1)) * GRID
            Af = A.astype(np.float64)
            if not ((Af < lev).any() and (Af > lev).any()):
                continue
            import contourpy
            cg = contourpy.contour_generator(xs, ys, Af, name="serial")
            for line in cg.lines(lev):
                line = np.asarray(line, float)
                if len(line) < 2:
                    continue
                s = np.r_[0, np.cumsum(np.hypot(*np.diff(line, axis=0).T))]
                t = np.arange(step / 2, s[-1], step) if s[-1] > step else np.array([s[-1] / 2])
                pts.append(np.c_[np.interp(t, s, line[:, 0]), np.interp(t, s, line[:, 1])])
        if pts:
            Q = np.vstack(pts)
            segs = LP.segs_near(Q[:, 0].min(), Q[:, 1].min(), Q[:, 0].max(), Q[:, 1].max(), 2.0)
            if len(segs):
                d, c, _, _ = LP.field(Q[:, 0], Q[:, 1], segs)
                keep = (d > 0.8) | (c > 0)                # the loop road's own rows rule beside it
                Q, d = Q[keep], d[keep]
            else:
                d = np.full(len(Q), 99.0)
            kf = kerb_at(S, Q) * np.clip((d - 0.8) / 2.5, 0.0, 1.0)
            if lev < 0:                                       # under the asphalt's rim
                Ps.append(Q); Ds.append(np.full(len(Q), 0.14))
                continue
            if lev in (0.15, 0.3):                            # no kerb: the grass meets the asphalt's edge (it lay 8 cm lower: a gap)
                k = (kf < 0.04) == (lev == 0.15)
                Q, kf, d = Q[k], kf[k], d[k]
            Ps.append(Q)
            Ds.append(-RAISE * kf if lev != 0.15 else -EDGE_LOW * np.clip((d - 0.8) / 2.5, 0.0, 1.0))
    # narrow wedges of grass (the tips of splitter islands, a strip between a street and a cycle path): the 0.3 m row does
    # not fit into them, so they get points of their own in the middle
    pts = []
    for key, A in net["fields"].items():
        Af = A.astype(np.float64)
        if not ((Af < 0.05).any() and (Af > 0.05).any()):
            continue
        import contourpy
        xs = (key[0] * NC + np.arange(NC + 1)) * GRID
        ys = (key[1] * NC + np.arange(NC + 1)) * GRID
        for line in contourpy.contour_generator(xs, ys, Af, name="serial").lines(0.05):
            line = np.asarray(line, float)
            if len(line) < 2:
                continue
            s_ = np.r_[0, np.cumsum(np.hypot(*np.diff(line, axis=0).T))]
            t = np.arange(0.4, max(s_[-1], 0.41), 0.8)
            pts.append(np.c_[np.interp(t, s_, line[:, 0]), np.interp(t, s_, line[:, 1])])
    if pts:
        Q = np.vstack(pts)
        e = 0.2
        g = np.c_[field_at(S, Q + [e, 0]) - field_at(S, Q - [e, 0]), field_at(S, Q + [0, e]) - field_at(S, Q - [0, e])]
        g /= np.maximum(np.hypot(g[:, 0], g[:, 1]), 1e-6)[:, None]
        f1, f2 = field_at(S, Q + g * 0.12), field_at(S, Q + g * 0.28)
        nar = f2 < 0.26
        Q, g, f1 = Q[nar], g[nar], f1[nar]
        Q = np.where((f1 > 0.08)[:, None], Q + g * 0.08, Q)
        _, fi = np.unique(np.floor(Q / 0.5).astype(np.int64), axis=0, return_index=True)
        Q = Q[fi]
        segs = LP.segs_near(Q[:, 0].min(), Q[:, 1].min(), Q[:, 0].max(), Q[:, 1].max(), 2.0) if len(Q) else []
        if len(segs):
            d, c, _, _ = LP.field(Q[:, 0], Q[:, 1], segs)
            Q = Q[(d > 0.8) | (c > 0)]
        Ps.append(Q); Ds.append(np.full(len(Q), -0.02))
    P = np.vstack(Ps)
    D = np.concatenate(Ds)
    Z = surface(S, P)
    # roundabout islands: at their plane
    import roundabouts as RB
    for rb in S.get("rbs", ()):
        if rb.get("plane") is None:
            continue
        r = rb["r_in"] - 0.5
        g = np.arange(-r, r + 0.01, 2.5)
        G = np.stack(np.meshgrid(g, g), -1).reshape(-1, 2)
        G = G[np.hypot(G[:, 0], G[:, 1]) < r] + rb["c"]
        P = np.vstack([P, G]); D = np.r_[D, np.zeros(len(G))]
        Z = np.r_[Z, RB.plane_z(rb, G)]
    if loop_z is not None:
        zl, de = loop_z(P)
        wb = ST.own_level(S, P, Z, zl, de, ST.loop_w(de))
        Z = Z * (1 - wb) + (np.asarray(zl) - 0.03) * wb
    return P, Z - D


# ------------------------------------------------------------------------------------------------ meshes
def build(B, S):
    """the network mesh (heights, UVs, the skirt under the loop's edge) and the footpaths"""
    import streets as ST
    net = S.get("net")
    if not net or not len(net["F"]):
        return
    V2, F, Sn = net["V2"], net["F"], net["snap"]
    zb = float(B.c.get("base", 0.0))
    z = (net["A"] - zb) if "A" in net else height(B, S, V2)
    # on the loop's edge / cut row: exactly the loop mesh's height there
    cz = np.asarray(B.cz, float)
    Nl = len(cz)
    for q in np.nonzero(Sn[:, 0] > 0)[0]:
        kind, i, t = int(Sn[q, 0]), int(Sn[q, 1]), float(Sn[q, 2])
        if kind == 1:
            z[q] = cz[i % Nl] * (1 - t) + cz[(i + 1) % Nl] * t
        else:
            z[q] = cz[i % Nl]
    V = np.c_[V2, z]
    P3 = V[F]
    cr = (P3[:, 1, 0] - P3[:, 0, 0]) * (P3[:, 2, 1] - P3[:, 0, 1]) - (P3[:, 2, 0] - P3[:, 0, 0]) * (P3[:, 1, 1] - P3[:, 0, 1])
    F = F.copy()
    F[cr < 0] = F[cr < 0][:, [0, 2, 1]]
    try:
        import wear as WR
        cen_ = V2[F].mean(1)
        own_, C_ = _owner(S, cen_)
        ways_ = S["ways"]
        hw_ = np.array([w["w"] / 2 for w in ways_] + [0.0])
        back_ = np.array([WR.is_back(w) for w in ways_] + [False])
        o_ = np.where(own_ >= 0, own_, len(ways_))
        old_ = back_[o_] & (np.hypot(*(cen_ - C_).T) < hw_[o_] + 1.2)
    except Exception as e:  # noqa
        log_ = print
        log_("old asphalt skipped:", e)
        old_ = np.zeros(len(F), bool)
    # gravel forest roads (OSM surface / tracktype): their own surface, not asphalt
    try:
        grv_ = np.array([bool(w.get("gravel")) for w in S["ways"]] + [False])[o_] & \
            (np.hypot(*(cen_ - C_).T) < hw_[o_] + 1.2)
    except Exception:  # noqa
        grv_ = np.zeros(len(F), bool)
    old_ &= ~grv_
    B.g.add(MAT, V, F[~old_ & ~grv_], V2 / TEX_M, "road")
    if old_.any():
        B.g.add("det_street_old", V, F[old_], V2 / TEX_M, "road")
    if grv_.any():
        B.g.add("det_gravel", V, F[grv_], V2 / 4.0, "road")
        B.notes["gravel_road_tris"] = int(grv_.sum())
    B.notes["old_asphalt_tris"] = int(old_.sum())
    net["V3"] = V
    # skirt: from every outline edge on the loop's edge / cut row 0.3 m in under the loop, 4 cm down
    LP = net["loop"]
    E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    Es = np.sort(E, axis=1)
    ku = Es[:, 0] * (len(V) + 1) + Es[:, 1]
    u, cnt = np.unique(ku, return_counts=True)
    bnd = set(u[cnt == 1].tolist())
    sv, sf, n_sk = [], [], 0
    for a, b in E:
        k_ = min(a, b) * (len(V) + 1) + max(a, b)
        if k_ not in bnd or Sn[a, 0] == 0 or Sn[b, 0] == 0:
            continue
        bnd.discard(k_)
        quad = []
        for v in (a, b):
            p = V2[v]
            i = int(Sn[v, 1]) % LP.N
            if int(Sn[v, 0]) == 2:                       # a cut row: on under the loop's last quads
                tng = LP.P[(i + 1) % LP.N] - LP.P[i - 1]
                tng = tng / max(float(np.linalg.norm(tng)), 1e-9)
                run_side = any(k0 == i for k0, *_ in LP.runs)
                u_ = -tng if run_side else tng
            else:
                u_ = LP.P[i] - p
                u_ = u_ / max(float(np.linalg.norm(u_)), 1e-9)
            quad.append((p[0] + u_[0] * 0.3, p[1] + u_[1] * 0.3, V[v, 2] - 0.04))
        o = len(sv)
        sv += [tuple(V[a]), tuple(V[b]), quad[1], quad[0]]
        sf += [[o, o + 1, o + 2], [o, o + 2, o + 3]]
        n_sk += 1
    if sf:
        sv = np.array(sv)
        sf = np.array(sf)
        P3 = sv[sf]
        cr = (P3[:, 1, 0] - P3[:, 0, 0]) * (P3[:, 2, 1] - P3[:, 0, 1]) - (P3[:, 2, 0] - P3[:, 0, 0]) * (P3[:, 1, 1] - P3[:, 0, 1])
        sf[cr < 0] = sf[cr < 0][:, [0, 2, 1]]
        B.g.add(MAT, sv, sf, sv[:, :2] / TEX_M, "road")
    B.notes["road_network_tris"] = int(len(F))
    B.notes["road_network_skirt"] = n_sk
    _edges(B, S, net, V, F)
    _footpaths(B, S, net)
    _paint_bays(B, S)


def _edges(B, S, net, V, F):
    """the road surface's rim: concrete kerbs along the town streets, junctions, roundabouts and car parks (dropped at
    side roads without one, at zebras and towards the loop road), a worn gravelly edge everywhere else"""
    Sn = net["snap"]
    E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    ku = np.minimum(E[:, 0], E[:, 1]).astype(np.int64) * (len(V) + 1) + np.maximum(E[:, 0], E[:, 1])
    _, inv, cnt = np.unique(ku, return_inverse=True, return_counts=True)
    E = E[cnt[inv.ravel()] == 1]                              # directed: the asphalt on the left, outside on the right
    nxt = {}
    for a, b in E.tolist():
        nxt.setdefault(a, []).append(b)
    f_all = np.zeros(len(V))
    bv = np.unique(E)
    f_all[bv] = kerb_at(S, V[bv, :2])
    f_all[Sn[:, 0] > 0] = 0.0
    own_, _ = _owner(S, V[bv, :2])                            # worn edges along streets (not service roads, cycle paths)
    wear_c = np.array([w["cls"] in TOWN_CLASSES for w in S["ways"]] + [False])
    wear = np.zeros(len(V), bool)
    wear[bv] = wear_c[own_]
    wide = wear.copy()                                        # service roads, tracks: a narrower one (none: their edge hung over the grass)
    wear[bv] |= np.array([w["cls"] not in ("cycleway", "footway", "path", "pedestrian") and not w.get("gravel") for w in S["ways"]] + [False])[own_]
    zebra = np.array(S.get("cross_pts") or np.zeros((0, 2)), float).reshape(-1, 2)
    if len(zebra):
        zc = {}
        for q in zebra:
            zc.setdefault((int(q[0] // 8), int(q[1] // 8)), []).append(q)
        for v in bv:
            p = V[v, :2]
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for q in zc.get((int(p[0] // 8) + dx, int(p[1] // 8) + dy), ()):
                        if (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 < 25.0:
                            f_all[v] = min(f_all[v], 0.2)
    rbs = S.get("rbs") or []
    KV, KF, KU, GV, GF, GU, WV, WF, WU = [], [], [], [], [], [], [], [], []
    nk = ng = 0
    km = gm = 0.0
    import bridges_auto as BA_
    dends = BA_.ends(S)
    zb_ = float(B.c.get("base", 0.0))
    rng = np.random.default_rng(7)
    for start in list(nxt):
        while nxt.get(start):
            loop = [start]
            cur = nxt[start].pop()
            while cur != start:
                loop.append(cur)
                q = nxt.get(cur)
                if not q:
                    break
                cur = q.pop()
            closed = cur == start
            if len(loop) < 3:
                continue
            L = np.array(loop)
            P = V[L]
            if any((np.hypot(P[:, 0] - rb["c"][0], P[:, 1] - rb["c"][1]) < rb["r_in"] + 0.6).all() for rb in rbs):
                continue                                  # a roundabout's island has its own kerb
            d = np.roll(P[:, :2], -1, axis=0) - P[:, :2]
            ds = np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-6)
            en = np.c_[d[:, 1], -d[:, 0]] / ds[:, None]       # outward of edge i (i -> i + 1)
            if not closed:                                # an outline the walk could not close: an open line of kerb
                en[-1] = en[-2]
                ds[-1] = 1e6
            ep = np.roll(en, 1, axis=0)
            if not closed:
                ep[0] = en[0]
            vn = en + ep
            ln = np.maximum(np.hypot(vn[:, 0], vn[:, 1]), 0.5)
            vn = vn / ln[:, None] * np.minimum(2.0 / ln, 1.35)[:, None]
            f = f_all[L].copy()
            # ramps: a kerb rises over 1.5 m
            for _ in range(2):
                for i in range(len(L)):
                    f[i] = min(f[i], f[i - 1] + ds[i - 1] / 1.5)
                for i in range(len(L) - 1, -1, -1):
                    j = (i + 1) % len(L)
                    f[i] = min(f[i], f[j] + ds[i] / 1.5)
            valid = np.ones(len(L), bool)
            if not closed:
                valid[-1] = False
                ds[-1] = 0.01
            # v101: no kerb and no worn edge across the square end where a bridge's deck carries on
            sqe = np.zeros(len(L), bool)
            Pm = (P + np.roll(P, -1, axis=0)) / 2
            for p_, u_, h_, z_ in dends:
                if not (np.abs(P[:, :2] - p_).max(1) < h_ + 3.0).any():
                    continue
                v_ = Pm[:, :2] - p_
                sqe |= (en @ u_ > 0.35) & (v_ @ u_ > -1.6) & (v_ @ u_ < 1.0) & \
                    (np.abs(v_[:, 0] * -u_[1] + v_[:, 1] * u_[0]) < h_ + 0.6) & (np.abs(Pm[:, 2] + zb_ - z_) < 1.5)
            if sqe.any():
                B.notes["kerb_off_deck_ends_m"] = round(B.notes.get("kerb_off_deck_ends_m", 0.0) + float(ds[sqe].sum()), 1)
            s = np.r_[0.0, np.cumsum(ds)]
            m = len(L)
            idx = np.r_[np.arange(m), 0]
            z = P[idx, 2]
            pk = P[idx, :2]
            nk_ = vn[idx]
            fk = f[idx]
            # kerb: foot of the face, its top, the top's back edge, down into the ground
            # (v100: and the back, 0.35 m down - where the ground behind lies lower one saw the sky under the stone)
            prof = ((0.0, -0.02, 0.0), (KERB_FACE, KERB_H, 0.12), (KERB_TOP, KERB_H - 0.005, 0.27), (KERB_TOP + 0.02, -0.35, 0.45))
            n_p = len(prof)
            on = (fk[:-1] > 0.04) & (fk[1:] > 0.04) & valid & ~sqe
            if on.any():
                R = np.stack([np.c_[pk + nk_ * o, z + (h * fk if h > 0 else h)] for o, h, _ in prof], 1)      # (m + 1, n_p, 3)
                U = np.stack([np.c_[np.full(m + 1, u), s / 2.0] for _, _, u in prof], 1)
                b0 = len(KV) and sum(len(x) for x in KV)
                KV.append(R.reshape(-1, 3)); KU.append(U.reshape(-1, 2))
                i = np.nonzero(on)[0]
                for c in range(n_p - 1):
                    a0 = b0 + i * n_p + c
                    KF.append(np.vstack([np.c_[a0, a0 + 1, a0 + n_p + 1], np.c_[a0, a0 + n_p + 1, a0 + n_p]]))
                km += float(ds[on].sum())
            # the asphalt's side, wherever no kerb closes it: one saw through under the edge
            side = valid & ~on & ~((Sn[L][:, 0] > 0) & (Sn[np.roll(L, -1)][:, 0] > 0))
            if side.any():
                i = np.nonzero(side)[0]
                b0 = sum(len(x) for x in WV)
                WV.append(np.vstack([np.c_[pk, z], np.c_[pk + nk_ * 0.015, z - 0.32]]))
                WU.append(np.vstack([np.c_[s / TEX_M, np.zeros(m + 1)], np.c_[s / TEX_M, np.full(m + 1, 0.32 / TEX_M)]]))
                a0, a1 = b0 + i, b0 + i + m + 1
                WF.append(np.vstack([np.c_[a0, a1, a1 + 1], np.c_[a0, a1 + 1, a0 + 1]]))       # facing out
                B.notes["asphalt_side_m"] = int(B.notes.get("asphalt_side_m", 0) + ds[side].sum())
            # worn edge
            off = valid & ~sqe & (fk[:-1] <= 0.04) & (fk[1:] <= 0.04) & (Sn[L][:, 0] == 0) & (Sn[np.roll(L, -1)][:, 0] == 0) & wear[L] & wear[np.roll(L, -1)]
            if off.any():
                wd = 0.42 + 0.06 * np.sin(s * 0.31 + rng.uniform(0, 6)) + 0.03 * np.sin(s * 0.83 + rng.uniform(0, 6))
                wd = wd * np.where(wide[L], 1.0, 0.6)[idx]
                use = np.zeros(m + 1, bool)
                use[:-1] |= off
                use[1:] |= off
                po = pk + nk_ * wd[:, None]
                zo = z - 0.045
                ui = np.nonzero(use)[0]
                zo[ui] = [B.ground(float(a), float(b)) + 0.015 for a, b in po[ui]]
                zo = np.minimum(zo, z + 0.06)
                b0 = sum(len(x) for x in GV)
                GV.append(np.stack([np.c_[pk - nk_ * 0.05, z + 0.004], np.c_[po, zo]], 1).reshape(-1, 3))
                GU.append(np.stack([np.c_[np.full(m + 1, 0.01), s / 4.0], np.c_[np.full(m + 1, 0.985), s / 4.0]], 1).reshape(-1, 2))
                i = np.nonzero(off)[0]
                a0 = b0 + i * 2
                GF.append(np.vstack([np.c_[a0, a0 + 1, a0 + 3], np.c_[a0, a0 + 3, a0 + 2]]))
                gm += float(ds[off].sum())
    for KV_, KF_, KU_, mat, grp in ((KV, KF, KU, "det_kerb", "vis"), (GV, GF, GU, "det_edge", "vis")):
        if not KF_:
            continue
        Vx, Fx, Ux = np.vstack(KV_), np.vstack(KF_), np.vstack(KU_)
        p0, p1, p2 = Vx[Fx[:, 0]], Vx[Fx[:, 1]], Vx[Fx[:, 2]]
        nz = np.cross(p1 - p0, p2 - p0)[:, 2]
        fl = nz < -1e-9
        Fx[fl] = Fx[fl][:, [0, 2, 1]]
        B.g.add(mat, Vx, Fx, Ux, grp)
    if WF:
        B.g.add(MAT, np.vstack(WV), np.vstack(WF), np.vstack(WU), "vis")
    B.notes["kerb_m"] = int(km)
    B.notes["worn_edge_m"] = int(gm)


def rim_points(S, lev=-0.16, step=1.1):
    """points along the road surface's rim, |lev| m inside it (for the terrain's check)"""
    import contourpy
    net = S.get("net")
    out = []
    for key, A in net["fields"].items():
        Af = A.astype(np.float64)
        if not ((Af < lev).any() and (Af > lev).any()):
            continue
        xs = (key[0] * NC + np.arange(NC + 1)) * GRID
        ys = (key[1] * NC + np.arange(NC + 1)) * GRID
        for line in contourpy.contour_generator(xs, ys, Af, name="serial").lines(lev):
            line = np.asarray(line, float)
            if len(line) < 2:
                continue
            s = np.r_[0, np.cumsum(np.hypot(*np.diff(line, axis=0).T))]
            t = np.arange(step / 2, s[-1], step)
            if len(t):
                out.append(np.c_[np.interp(t, s, line[:, 0]), np.interp(t, s, line[:, 1])])
    return np.vstack(out) if out else np.zeros((0, 2))


def _footpaths(B, S, net):
    """concrete footpaths in the band outside the kerb along the town streets (they follow the corners), asphalt ones
    right at the kerb along the main streets"""
    for key, main, mat, tile in (("walk", False, "det_concrete", 2.0), ("walk_a", True, "det_paver", 2.0)):
        _footpath_band(B, S, net, key, main, mat, tile)


def _patch_area(F, V):
    """per triangle: the area of the connected patch it belongs to"""
    F = np.asarray(F, np.int64)
    lab = np.arange(len(V))
    while True:
        r = lab[F]
        m = r.min(1)
        l2 = lab.copy()
        np.minimum.at(l2, r.ravel(), np.repeat(m, 3))         # (hook the roots, then jump to them: a few rounds, however long a patch is)
        while (l2[l2] != l2).any():
            l2 = l2[l2]
        if (l2 == lab).all():
            break
        lab = l2
    a, b = V[F[:, 1], :2] - V[F[:, 0], :2], V[F[:, 2], :2] - V[F[:, 0], :2]
    ar = np.bincount(lab[F[:, 0]], np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) / 2, len(V))
    return ar[lab[F[:, 0]]]


def _footpath_band(B, S, net, key, main, mat, tile):
    import roundabouts as RB
    if key not in net:
        return
    Vw, Fw = net[key]
    if not len(Fw):
        return
    zb = float(B.c.get("base", 0.0))
    cen = Vw[Fw].mean(1)
    own, C = _owner(S, cen)
    ways = S["ways"]
    ok = own >= 0
    walk = np.array([bool(w.get("town")) and w["cls"] in TOWN_CLASSES and not w.get("ring") and
                     (w["cls"] in MAIN_CLASSES) == main for w in ways] + [False])
    ok &= walk[np.where(own >= 0, own, len(ways))]
    hw_of = np.array([w["w"] / 2 for w in ways] + [0.0])
    ok &= np.hypot(*(cen - C).T) - hw_of[own] < 5.0          # beside its street, not round the far side of a car park
    ok &= np.array([B.nearest(float(a), float(b))[1] > B.hw + 2.5 for a, b in cen])
    dl_ = np.array([bool(w.get("dual")) for w in ways] + [False])
    if dl_.any():
        import dual as DU
        da_, sp_ = DU.across(cen)
        ok &= ~(dl_[np.where(own >= 0, own, len(ways))] & (da_ < sp_ / 2 + 1.0))
    if S.get("rbs"):
        ok &= ~RB.in_outline(S, cen, margin=1.5)
        for rb in S["rbs"]:
            ok &= np.hypot(cen[:, 0] - rb["c"][0], cen[:, 1] - rb["c"][1]) > rb["r_out"] + 1.0
    if S.get("decks"):
        import bridges_auto as BA_
        i_ = np.nonzero(ok)[0]
        off_ = i_[BA_.past_end(S, cen[i_], lambda q: surface(S, q))]
        ok[off_] = False
        B.notes["footpath_off_decks"] = B.notes.get("footpath_off_decks", 0) + len(off_)
    # the band's triangles alternate between the kerb's side and the outer side: cut one by one they left a saw blade
    # beside the roundabouts. Single teeth and scraps go
    E_ = np.sort(np.vstack([Fw[:, [0, 1]], Fw[:, [1, 2]], Fw[:, [2, 0]]]).astype(np.int64), axis=1)
    _, inv_ = np.unique(E_[:, 0] * (int(Fw.max()) + 1) + E_[:, 1], return_inverse=True)
    inv_ = inv_.ravel().reshape(3, -1)
    for _ in range(3):
        cnt_ = np.bincount(inv_[:, ok].ravel(), minlength=int(inv_.max()) + 1)
        ok &= (cnt_[inv_] >= 2).any(0)
    if TC.T.get("main_roads") and ok.any():                  # v102: no scraps of pavement on the islands and corners of a junction
        small = _patch_area(Fw[ok], Vw) < 16.0
        B.notes["pavement_scraps_left_out"] = B.notes.get("pavement_scraps_left_out", 0) + int(small.sum())
        ok[np.nonzero(ok)[0][small]] = False
    Fw = Fw[ok]
    if not len(Fw):
        return
    used, loc = np.unique(Fw, return_inverse=True)
    P = Vw[used]
    zs = surface(S, P) - zb + RAISE
    # (over the ground all round each corner: between the ground's own points it may stand a little higher)
    zg = np.max([[B.ground(float(a) + dx, float(b) + dy) for a, b in P]
                 for dx, dy in ((0, 0), (0.6, 0), (-0.6, 0), (0, 0.6), (0, -0.6))], axis=0)
    zg = np.minimum(zg, zs + 0.25)
    z = np.maximum(zg, zs - 0.05) + 0.04                 # (the ground behind the kerb is raised with it)
    if main:
        z = z - 0.015
    V = np.c_[P, z]
    F = loc.reshape(-1, 3)
    P3 = V[F]
    cr = (P3[:, 1, 0] - P3[:, 0, 0]) * (P3[:, 2, 1] - P3[:, 0, 1]) - (P3[:, 2, 0] - P3[:, 0, 0]) * (P3[:, 1, 1] - P3[:, 0, 1])
    F[cr < 0] = F[cr < 0][:, [0, 2, 1]]
    B.g.add(mat, V, F, P / tile, "vis")
    _path_sides(B, V, F, mat, tile)
    B.notes["footpath_m2" if not main else "footpath_main_m2"] = int(0.5 * np.abs(cr).sum())


def _path_sides(B, V, F, mat, tile, gap=0.05, deep=0.35):
    """the side of the footpath slab where it stands clear of the ground (v99: a sheet floating at its ends in Papa)"""
    E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]).astype(np.int64)
    k = np.minimum(E[:, 0], E[:, 1]) * (len(V) + 1) + np.maximum(E[:, 0], E[:, 1])
    _, inv, cnt = np.unique(k, return_inverse=True, return_counts=True)
    E = E[cnt[inv.ravel()] == 1]                              # directed: the slab on the left
    if not len(E):
        return
    u = np.unique(E)
    g = np.full(len(V), np.inf)
    g[u] = [B.ground(float(a), float(b)) for a, b in V[u, :2]]
    E = E[(V[E, 2] - g[E]).max(1) > gap]
    if not len(E):
        return
    a, b = V[E[:, 0]], V[E[:, 1]]
    n = len(E)
    dn = np.array([0.0, 0.0, deep])
    Q = np.vstack([a, b, b - dn, a - dn])
    i = np.arange(n)
    s = np.hypot(*(b - a)[:, :2].T) / tile
    U = np.vstack([np.c_[np.zeros(n), np.zeros(n)], np.c_[s, np.zeros(n)], np.c_[s, np.full(n, deep / tile)], np.c_[np.zeros(n), np.full(n, deep / tile)]])
    B.g.add(mat, Q, np.vstack([np.c_[i, i + 2 * n, i + n], np.c_[i, i + 3 * n, i + 2 * n]]), U, "vis")
    B.notes["footpath_side_m"] = int(B.notes.get("footpath_side_m", 0) + s.sum() * tile)


def road_cells(S):
    """(points, scene heights) of the network surface for detail_build's nothing-on-the-road cut"""
    net = S.get("net")
    if not net or "V3" not in net:
        return []
    V = net["V3"]
    F = net["F"]
    cen = V[F].mean(1)
    P = np.vstack([V, cen])
    P = P[field_at(S, P[:, :2]) < -0.8]          # 1 m cells: none reaching out to the footpaths
    for lt in S.get("lots") or ():               # (cars, lamps and trolley shelters stand on a car park)
        if lt["tags"].get("bakony:fuel"):        # ... but nothing on a fuel station's forecourt (its own: fuel.py)
            continue
        x0, y0 = lt["P"].min(0) - 1.0
        x1, y1 = lt["P"].max(0) + 1.0
        k = np.nonzero((P[:, 0] > x0) & (P[:, 0] < x1) & (P[:, 1] > y0) & (P[:, 1] < y1))[0]
        if len(k):
            bad = k[poly_sdf(P[k, 0], P[k, 1], lt["P"]) < 0.5]
            P = np.delete(P, bad, axis=0)
    return [(P[:, :2], P[:, 2])]


# ------------------------------------------------------------------------------------------------ car parks
NO_CUT = ("roof", "carport", "canopy", "garage", "garages", "shed", "kiosk")


def find_lots(S, elements, to_local, L, log=print):
    """S["lots"]: every mapped car park / forecourt / bus station area on or beside the open-world streets or the
    loop road: dict(id, P (ring, n x 2), bld (building rings on it), tags)"""
    sx, sy, shw = S["sx"], S["sy"], S["shw"]
    lx, ly, lhw = L["x"], L["y"], L["hw"]
    out, blds = [], []
    seen = set()
    def nodes_(kind):
        seen_, o_ = set(), []
        for e in elements:
            if e["type"] == "node" and e.get("tags", {}).get("highway") == kind and e["id"] not in seen_:
                seen_.add(e["id"])
                o_.append(tuple(float(v) for v in np.ravel(to_local(np.array([e["lon"]]), np.array([e["lat"]])))) + (e["tags"],))
        return o_
    S["cross_nodes"] = [(x_, y_, t_.get("crossing") not in ("unmarked", "no")) for x_, y_, t_ in nodes_("crossing")]
    S["cross_pts"] = [(x_, y_) for x_, y_, _ in S["cross_nodes"]]
    S["signal_pts"] = [(x_, y_) for x_, y_, _ in nodes_("traffic_signals")]

    def ring(e):
        g = [p for p in (e.get("geometry") or []) if p]
        if len(g) < 4 or g[0] != g[-1]:
            return None
        X, Y = to_local(np.array([p["lon"] for p in g[:-1]]), np.array([p["lat"] for p in g[:-1]]))
        P = np.c_[X, Y]
        P = P[np.hypot(*(P - np.roll(P, 1, axis=0)).T) > 0.05]
        return P if len(P) >= 3 else None
    for e in elements:
        t = e.get("tags", {})
        if e["type"] != "way" or e["id"] in seen:
            continue
        if "building" in t:
            if t["building"] not in NO_CUT:
                blds.append(e)
            continue
        if t.get("amenity") not in ("parking", "fuel", "bus_station") or t.get("parking") in (
                "underground", "multi-storey", "rooftop"):
            continue
        seen.add(e["id"])
        P = ring(e)
        if P is None:
            continue
        area = 0.5 * abs(float(np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])))
        if area < 25.0:
            continue
        x0, y0 = P.min(0) - 70.0
        x1, y1 = P.max(0) + 70.0
        k = np.nonzero((sx > x0) & (sx < x1) & (sy > y0) & (sy < y1))[0]
        near = len(k) and (poly_sdf(sx[k], sy[k], P) < shw[k] + 60.0).any()      # (yards set back from the street too)
        kl = np.nonzero((lx > x0) & (lx < x1) & (ly > y0) & (ly < y1))[0]
        near = near or (len(kl) and (poly_sdf(lx[kl], ly[kl], P) < lhw[kl] + 6.0).any())
        if near:
            out.append(dict(id=int(e["id"]), P=P, bld=[], tags=t, area=area))
    for e in blds:
        g = [p for p in (e.get("geometry") or []) if p]
        if len(g) < 4:
            continue
        P = None
        for lt in out:
            if P is None:
                P = ring(e)
                if P is None:
                    break
            if (P.max(0) < lt["P"].min(0) - 1).any() or (P.min(0) > lt["P"].max(0) + 1).any():
                continue
            if poly_sdf(P[:, 0], P[:, 1], lt["P"]).min() < 0.5 or poly_sdf(*lt["P"].T, P).min() < 0.5:
                lt["bld"].append(P)
    for lt in out:                                           # the planted islands on a fuel station's forecourt
        if lt["tags"].get("bakony:fuel"):
            import fuel as FU
            lt["bld"] += FU.holes(lt["id"])
    S["lots"] = out
    S["lot_ids"] = {lt["id"] for lt in out}
    log("car parks: %d (%.1f ha) as one surface with the streets" % (len(out), sum(lt["area"] for lt in out) / 1e4))
    return out


def _group_sdf(gr, X, Y):
    d = np.full(len(X), np.inf)
    for P in gr["polys"]:
        d = np.minimum(d, poly_sdf(X, Y, P))
    return d


def fit_lots(S, L, zr, zfun, log=print):
    """one smooth height sheet per car park (adjacent ones together), after a first street solve: an even slope
    (least squares) plus the least bending that brings it onto the streets around it and the loop road beside it. The
    aisles inside only weigh in weakly, the elevation data hardly. -> S["lot_groups"]; returns (mask, z): the street
    samples lying on a car park and their heights, pinned in the second solve"""
    lots = S.get("lots") or []
    sx, sy, sz = S["sx"], S["sy"], S["sz"]
    n = len(sx)
    pin, zpin = np.zeros(n, bool), np.zeros(n)
    S["lot_groups"] = []
    if not lots:
        return pin, zpin
    ways = S["ways"]
    minor = np.array([w["cls"] in ("service", "pedestrian", "living_street", "cycleway") for w in ways])[S["swid"]]
    # groups: car parks within 6 m of each other, or joined by an aisle running on both
    par = list(range(len(lots)))

    def find(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    on_way = {}
    for j, lt in enumerate(lots):
        P = lt["P"]
        x0, y0 = P.min(0) - 6.0
        x1, y1 = P.max(0) + 6.0
        for j2 in range(j):
            q = lots[j2]["P"]
            if (q.min(0) < (x1, y1)).all() and (q.max(0) > (x0, y0)).all() and \
                    min(poly_sdf(*q.T, P).min(), poly_sdf(*P.T, q).min()) < 6.0:
                par[find(j)] = find(j2)
        k = np.nonzero(minor & (sx > x0) & (sx < x1) & (sy > y0) & (sy < y1))[0]
        if len(k):
            k = k[poly_sdf(sx[k], sy[k], P) < 0.0]
            for w in set(int(v) for v in S["swid"][k]):
                if ways[w].get("service") == "parking_aisle":
                    if w in on_way:
                        par[find(j)] = find(on_way[w])
                    on_way[w] = j
    groups = {}
    for j in range(len(lots)):
        groups.setdefault(find(j), []).append(j)
    lx, ly, lhw = L["x"], L["y"], L["hw"]
    worst, steep = [], []
    for js in groups.values():
        gr = dict(polys=[lots[j]["P"] for j in js], ids=[lots[j]["id"] for j in js])
        allP = np.vstack(gr["polys"])
        lo, hi = allP.min(0) - 16.0, allP.max(0) + 16.0
        h = float(np.clip(math.sqrt(float(np.prod(hi - lo))) / 48.0, 2.0, 6.0))
        gx = lo[0] + h * np.arange(int(math.ceil((hi[0] - lo[0]) / h)) + 1)
        gy = lo[1] + h * np.arange(int(math.ceil((hi[1] - lo[1]) / h)) + 1)
        X, Y = np.meshgrid(gx, gy)
        act = (_group_sdf(gr, X.ravel(), Y.ravel()) < 14.0 + h).reshape(X.shape)
        idn = np.full(X.shape, -1)
        idn[act] = np.arange(int(act.sum()))
        m = int(act.sum())
        # data: through streets within 12 m (strong), aisles on it (weak), loop samples beside it (strong)
        k = np.nonzero((sx > lo[0] + h) & (sx < hi[0] - h) & (sy > lo[1] + h) & (sy < hi[1] - h))[0]
        d = _group_sdf(gr, sx[k], sy[k]) if len(k) else np.zeros(0)
        sel = d < 12.0
        k, d = k[sel], d[sel]
        use = ~minor[k] | (d < 0.5)
        k, d = k[use], d[use]
        Dx, Dy, Dz = sx[k], sy[k], sz[k]
        Dw = np.where(minor[k], 0.05, 1.0)
        kl = np.nonzero((lx > lo[0] + h) & (lx < hi[0] - h) & (ly > lo[1] + h) & (ly < hi[1] - h))[0]
        if len(kl):
            dl = _group_sdf(gr, lx[kl], ly[kl])
            kl = kl[dl < lhw[kl] + 6.0]
            Dx, Dy, Dz = np.r_[Dx, lx[kl]], np.r_[Dy, ly[kl]], np.r_[Dz, zr[kl]]
            Dw = np.r_[Dw, np.full(len(kl), 1.0)]
        nd = np.nonzero((act & (_group_sdf(gr, X.ravel(), Y.ravel()).reshape(X.shape) < 2.0)).ravel())[0]
        nd = nd[::max(1, len(nd) // 400)]
        if len(nd):
            # the elevation data only as a hint, put on the level of the streets around (it counts blocks and trees)
            Qn = np.c_[X.ravel()[nd], Y.ravel()[nd]]
            zn = zfun(Qn)
            ks = np.nonzero((sx > lo[0] - 30) & (sx < hi[0] + 30) & (sy > lo[1] - 30) & (sy < hi[1] + 30))[0]
            ks = ks[::max(1, len(ks) // 400)]
            if len(ks):
                df = sz[ks] - zfun(np.c_[sx[ks], sy[ks]])
                wn = 1.0 / np.maximum((Qn[:, None, 0] - sx[None, ks]) ** 2 + (Qn[:, None, 1] - sy[None, ks]) ** 2, 9.0)
                zn = zn + (wn * df[None]).sum(1) / wn.sum(1)
            Dx, Dy = np.r_[Dx, Qn[:, 0]], np.r_[Dy, Qn[:, 1]]
            Dz = np.r_[Dz, zn]
            Dw = np.r_[Dw, np.full(len(nd), 2e-4)]
        if len(Dx) < 3:
            continue
        # even slope: robust plane, a slope of 3 % costs as much as 0.3 m of misfit at one strong sample
        cx, cy = allP.mean(0)
        A = np.c_[Dx - cx, Dy - cy, np.ones(len(Dx))]
        w = Dw.copy()
        for _ in range(4):
            AtA = (A * w[:, None]).T @ A + np.diag([100.0, 100.0, 1e-9])
            pl = np.linalg.solve(AtA, (A * w[:, None]).T @ Dz)
            r = Dz - A @ pl
            w = Dw / (1.0 + (r / 1.0) ** 2)
        pl[:2] *= min(1.0, 0.07 / max(math.hypot(pl[0], pl[1]), 1e-9))
        r = Dz - A @ pl
        pl[2] += float(np.sum(Dw * r) / np.sum(Dw))
        r = Dz - A @ pl
        # least bending onto the data
        fx, fy = (Dx - gx[0]) / h, (Dy - gy[0]) / h
        i, jn = np.clip(fx.astype(int), 0, len(gx) - 2), np.clip(fy.astype(int), 0, len(gy) - 2)
        u, v = fx - i, fy - jn
        cor = [(jn, i, (1 - u) * (1 - v)), (jn, i + 1, u * (1 - v)), (jn + 1, i, (1 - u) * v), (jn + 1, i + 1, u * v)]
        good = np.all([idn[a, b] >= 0 for a, b, _ in cor], axis=0)
        N = np.zeros((m, m))
        rhs = np.zeros(m)
        for a1, b1, c1 in cor:
            p1 = idn[a1, b1][good]
            np.add.at(rhs, p1, (Dw * c1 * r)[good])
            for a2, b2, c2 in cor:
                np.add.at(N, (p1, idn[a2, b2][good]), (Dw * c1 * c2)[good])

        def bend(rows, co):
            okb = np.all([q_ >= 0 for q_ in rows], axis=0)
            for q1, c1 in zip(rows, co):
                for q2, c2 in zip(rows, co):
                    np.add.at(N, (q1[okb], q2[okb]), 1.0 * c1 * c2)
        bend((idn[:, :-2], idn[:, 1:-1], idn[:, 2:]), (1.0, -2.0, 1.0))
        bend((idn[:-2], idn[1:-1], idn[2:]), (1.0, -2.0, 1.0))
        sq = math.sqrt(2.0)
        bend((idn[:-1, :-1], idn[:-1, 1:], idn[1:, :-1], idn[1:, 1:]), (sq, -sq, -sq, sq))
        N[np.arange(m), np.arange(m)] += 1e-5
        sol = np.linalg.solve(N, rhs)
        Z = np.full(X.shape, np.nan)
        Z[act] = sol
        Z = Z + pl[0] * (X - cx) + pl[1] * (Y - cy) + pl[2]
        Zp = pl[0] * (X - cx) + pl[1] * (Y - cy) + pl[2]
        Z = np.where(np.isfinite(Z), Z, Zp)
        gr.update(gx=gx, gy=gy, h=h, Z=Z, lo=lo, hi=hi)
        S["lot_groups"].append(gr)
        strong = Dw >= 1.0
        if strong.any():
            worst.append(float(np.abs(_group_z(gr, Dx[strong], Dy[strong]) - Dz[strong]).max()))
        ins = _group_sdf(gr, X.ravel(), Y.ravel()).reshape(X.shape) < 0
        if ins.sum() > 3:
            g0, g1 = np.gradient(Z, h)
            steep.append(float(np.percentile(np.hypot(g0, g1)[ins], 95)))
        # street samples on it
        k = np.nonzero(minor & (sx > lo[0]) & (sx < hi[0]) & (sy > lo[1]) & (sy < hi[1]))[0]
        if len(k):
            k = k[_group_sdf(gr, sx[k], sy[k]) < 0.5]
            pin[k] = True
            zpin[k] = _group_z(gr, sx[k], sy[k])
    log("car parks: %d smooth sheets; off the streets beside them by at most %.2f m (median %.3f), slopes inside up to "
        "%.1f %% (median %.1f %%), %d aisle samples on them" % (
            len(S["lot_groups"]), max(worst or [0]), float(np.median(worst or [0])), 100 * max(steep or [0]),
            100 * float(np.median(steep or [0])), int(pin.sum())))
    return pin, zpin


def _group_z(gr, X, Y):
    """bicubic (Catmull-Rom) height of a car park's sheet: no creases at the grid lines"""
    gx, gy, h, Z = gr["gx"], gr["gy"], gr["h"], gr["Z"]
    fx = np.clip((np.asarray(X) - gx[0]) / h, 0, len(gx) - 1 - 1e-9)
    fy = np.clip((np.asarray(Y) - gy[0]) / h, 0, len(gy) - 1 - 1e-9)
    i, j = fx.astype(int), fy.astype(int)
    u, v = fx - i, fy - j

    def wts(t):
        return (-0.5 * t + t * t - 0.5 * t ** 3, 1 - 2.5 * t * t + 1.5 * t ** 3, 0.5 * t + 2 * t * t - 1.5 * t ** 3,
                -0.5 * t * t + 0.5 * t ** 3)
    wx, wy = wts(u), wts(v)
    out = np.zeros(len(fx))
    for b in range(4):
        jj = np.clip(j + b - 1, 0, len(gy) - 1)
        row = sum(wx[a] * Z[jj, np.clip(i + a - 1, 0, len(gx) - 1)] for a in range(4))
        out += wy[b] * row
    return out


def lots_override(S, Q, H):
    """street surface heights H at Q with the car parks' sheets put in (fading out over LOT_BLEND m around them)"""
    Q = np.asarray(Q, float).reshape(-1, 2)
    H = np.array(H, float)
    for gr in S.get("lot_groups") or ():
        k = np.nonzero((Q[:, 0] > gr["lo"][0]) & (Q[:, 0] < gr["hi"][0]) & (Q[:, 1] > gr["lo"][1]) &
                       (Q[:, 1] < gr["hi"][1]))[0]
        if not len(k):
            continue
        d = _group_sdf(gr, Q[k, 0], Q[k, 1])
        near = d < LOT_BLEND
        k, d = k[near], d[near]
        if not len(k):
            continue
        t = np.clip(1.0 - d / LOT_BLEND, 0.0, 1.0)
        al = t * t * (3 - 2 * t)
        z = _group_z(gr, Q[k, 0], Q[k, 1])
        h = H[k]
        H[k] = np.where(np.isfinite(h), al * z + (1 - al) * h, np.where(d < 2.5, z, np.nan))
    return H


# ------------------------------------------------------------------------------------------------ parking bays
BAY_W, BAY_L = 2.5, 5.0
AISLE_HALF = 2.9               # a bay starts this far from the centre line of the aisle it is entered from
MIN_ROW = 3                    # no rows shorter than this


def _straight_runs(P, turn=math.radians(7.0)):
    """straight pieces of a polyline: [(start point, end point)]"""
    d = np.diff(P, axis=0)
    h = np.arctan2(d[:, 1], d[:, 0])
    out, a = [], 0
    for k in range(1, len(d) + 1):
        if k < len(d):
            t = abs((h[k] - h[a] + math.pi) % (2 * math.pi) - math.pi)
            if t < turn:
                continue
        if math.hypot(*(P[k] - P[a])) >= 3 * BAY_W:
            out.append((P[a], P[k]))
        a = k
    return out


def bays(S):
    """parking bays of every car park (2D): [dict(lot index, c (centre), u (along the row), v (into the bay))] in
    S["bays"]. Rows along the aisles (the main direction of a car park's aisles first), both sides, nose-in; a car park
    without aisles gets rows along its long edges. A bay lies whole on the car park's asphalt, off every carriageway
    and building, over no other bay, with room in front of it to drive in."""
    if "bays" in S:
        return S["bays"]
    import streets as ST
    out = S["bays"] = []
    ST.tables(S)
    lots, ways = S.get("lots") or [], S["ways"]
    if not lots or S.get("net") is None:
        return out
    sx, sy, shw, swid = S["sx"], S["sy"], S["shw"], S["swid"]
    for li, lt in enumerate(lots):
        t = lt["tags"]
        if t.get("amenity") != "parking" or lt["area"] < 60.0:
            continue
        P = lt["P"]
        lo, hi = P.min(0) - 14.0, P.max(0) + 14.0
        k = np.nonzero((sx > lo[0]) & (sx < hi[0]) & (sy > lo[1]) & (sy < hi[1]))[0]
        near_w = sorted(set(int(v) for v in swid[k]))
        Dk = poly_sdf(sx[k], sy[k], P) if len(k) else np.zeros(0)
        ins_len = {n: int((Dk[swid[k] == n] < -0.5).sum()) for n in near_w}
        ais = [n for n in near_w if ways[n].get("service") == "parking_aisle" and ins_len[n] >= 3]
        if not ais:
            ais = [n for n in near_w if ways[n]["cls"] == "service" and ins_len[n] >= 5]
        # centre lines a bay must keep off (dense points): every way near, aisles as 5.8 m wide carriageways
        Cx, Ch = [], []
        for n in near_w:
            W = ways[n]["P"]
            m = max(1, int(math.ceil(3.0 / 0.75)))
            f = np.arange(m) / m
            Q = np.vstack([(W[:-1, None] + (W[1:] - W[:-1])[:, None] * f[None, :, None]).reshape(-1, 2), W[-1:]])
            q = Q[(Q > lo).all(1) & (Q < hi).all(1)]
            Cx.append(q)
            Ch.append(np.full(len(q), (AISLE_HALF if ways[n]["cls"] == "service" else ways[n]["w"] / 2 + 0.3) - 0.15))
        Cx = np.vstack(Cx) if Cx else np.zeros((0, 2))
        Ch = np.concatenate(Ch) if Ch else np.zeros(0)
        rects = []                                     # accepted: (c, u, v)

        def ok_bay(c, u, v, w, l, front, edge=False):
            if edge:                                   # only along the rim (or a building): its nose at the edge
                q = c + v * (l / 2 + 1.6)
                if field_at(S, q[None])[0] < -0.3 and poly_sdf([q[0]], [q[1]], P)[0] < -0.3:
                    return False
            a, b = np.meshgrid(np.linspace(-w / 2 + 0.05, w / 2 - 0.05, 3), np.linspace(-l / 2, l / 2, 5))
            Q = c + a.ravel()[:, None] * u + b.ravel()[:, None] * v
            if (poly_sdf(Q[:, 0], Q[:, 1], P) > -0.1).any() or (field_at(S, Q) > -0.15).any():
                return False
            for Pb in lt["bld"]:
                if (poly_sdf(Q[:, 0], Q[:, 1], Pb) < 1.0).any():
                    return False
            if len(Cx):
                d = np.hypot(Cx[:, None, 0] - Q[None, :, 0], Cx[:, None, 1] - Q[None, :, 1]).min(1)
                if (d < Ch).any():
                    return False
            # room to drive in: 4.5 m of asphalt in front (v points into the bay)
            Fq = c - v * (l / 2 + np.array([1.0, 2.5, front]))[:, None]
            if (field_at(S, Fq) > -0.2).any():
                return False
            for c2, u2, v2, w2, l2 in rects:
                if abs(c2[0] - c[0]) > 8.0 or abs(c2[1] - c[1]) > 8.0:
                    continue
                d = c2 - c
                sep = False
                for ax in (u, v, u2, v2):
                    ra = w / 2 * abs(float(ax @ u)) + l / 2 * abs(float(ax @ v))
                    rb = w2 / 2 * abs(float(ax @ u2)) + l2 / 2 * abs(float(ax @ v2))
                    if abs(float(ax @ d)) > ra + rb - 0.06:
                        sep = True
                        break
                if not sep:
                    return False
                # nor right in front of another bay (its way in)
            for c2, u2, v2, w2, l2 in rects:
                if abs(c2[0] - c[0]) > 12.0 or abs(c2[1] - c[1]) > 12.0:
                    continue
                fr = c2 - v2 * (l2 / 2 + 2.6)
                r = c - fr
                if abs(float(r @ u2)) < (w2 / 2 + (w / 2 * abs(float(u2 @ u)) + l / 2 * abs(float(u2 @ v)))) - 0.1 and \
                        abs(float(r @ v2)) < 2.4 + (w / 2 * abs(float(v2 @ u)) + l / 2 * abs(float(v2 @ v))) - 0.1:
                    return False
            return True

        def row(a, b, side_v, start, w=BAY_W, l=BAY_L, front=4.5, edge=False):
            """bays along a -> b on the side side_v, starting `start` m off the line"""
            L = math.hypot(*(b - a))
            u = (b - a) / L
            n = int(L // w)
            o = (L - n * w) / 2 + w / 2
            cur = []

            def flush():
                if len(cur) >= MIN_ROW:
                    for c_ in cur:
                        out.append(dict(lot=li, c=c_, u=u, v=side_v, w=w, l=l))
                else:
                    for c_ in cur:
                        rects[:] = [r_ for r_ in rects if r_[0] is not c_]
                cur.clear()
            for q in range(n):
                c = a + u * (o + q * w) + side_v * (start + l / 2)
                if ok_bay(c, u, side_v, w, l, front, edge):
                    rects.append((c, u, side_v, w, l))
                    cur.append(c)
                else:
                    flush()
            flush()
        runs = []
        for n in ais:
            W = ways[n]["P"]
            for a, b in _straight_runs(W):
                runs.append((a, b))
        if runs:
            # the direction most metres of aisle run in comes first
            hd = np.array([math.atan2(b[1] - a[1], b[0] - a[0]) % math.pi for a, b in runs])
            ln = np.array([math.hypot(*(b - a)) for a, b in runs])
            tot = [float(ln[np.abs((hd - h + math.pi / 2) % math.pi - math.pi / 2) < 0.2].sum()) for h in hd]
            h0 = hd[int(np.argmax(tot))]
            for j in sorted(range(len(runs)), key=lambda j: (-round(tot[j]), -ln[j])):
                a, b = runs[j]
                u = (b - a) / ln[j]
                v = np.array([-u[1], u[0]])
                main = abs((hd[j] - h0 + math.pi / 2) % math.pi - math.pi / 2) < 0.2
                for sg in (1.0, -1.0):
                    row(a, b, v * sg, AISLE_HALF, edge=not main)     # (across the main rows: only along the rim)
            if sum(1 for b_ in out if b_["lot"] == li) * 130.0 > lt["area"]:
                continue                               # well filled; else (only a stub of an aisle mapped) its edges too
        # no aisle mapped: rows along the long edges, the longest first
        sgn = 1.0 if float(np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])) > 0 else -1.0
        E = [(P[i], P[(i + 1) % len(P)]) for i in range(len(P))]
        E = sorted([e for e in E if math.hypot(*(e[1] - e[0])) >= 3 * BAY_W + 1], key=lambda e: -math.hypot(*(e[1] - e[0])))
        for a, b in E[:6]:
            u = (b - a) / math.hypot(*(b - a))
            inw = np.array([-u[1], u[0]]) * sgn            # into the car park
            mid = (a + b) / 2
            # a narrow strip is entered from the street beside it: bays across it if it is deep enough, else lengthwise
            dep = next((x for x in np.arange(1.0, 40.0, 0.5) if poly_sdf([(mid + inw * x)[0]], [(mid + inw * x)[1]], P)[0] > 0), 40.0)
            if t.get("orientation") == "parallel" or dep < BAY_L + 0.8:
                if dep >= 2.9:
                    row(a, b, inw, 0.4, w=6.0, l=2.1, front=2.5)
            else:
                # (the cars drive in from the car park's middle, i.e. the bay's nose is at the edge)
                row(b, a, -inw, -(BAY_L + 0.4), front=4.5)
    return out


def _paint_bays(B, S):
    """the bays' side lines (0.12 m, white)"""
    bs = bays(S)
    if not bs:
        return
    seen, A, Bv, N = set(), [], [], []
    for b in bs:
        for sg in (-1.0, 1.0):
            m = b["c"] + b["u"] * sg * b["w"] / 2
            key = (round(float(m[0]), 1), round(float(m[1]), 1))
            if any((round(key[0] + dx, 1), round(key[1] + dy, 1)) in seen for dx in (-0.1, 0.0, 0.1) for dy in (-0.1, 0.0, 0.1)):
                continue
            seen.add(key)
            A.append(m - b["v"] * (b["l"] / 2 - 0.1)); Bv.append(m + b["v"] * (b["l"] / 2 - 0.05)); N.append(b["u"])
    A, Bv, N = np.array(A), np.array(Bv), np.array(N)
    f = np.linspace(0.0, 1.0, 5)
    C = (A[:, None] + (Bv - A)[:, None] * f[None, :, None])
    Lf, Rt = C - N[:, None] * 0.06, C + N[:, None] * 0.06
    Q = np.stack([Lf, Rt], 2).reshape(-1, 2)
    z = height(B, S, Q) + 0.012
    V = np.c_[Q, z]
    m = len(A)
    b0 = (np.arange(m)[:, None] * 10 + np.arange(4)[None] * 2).reshape(-1)
    F = np.vstack([np.c_[b0, b0 + 2, b0 + 3], np.c_[b0, b0 + 3, b0 + 1]])
    P3 = V[F]
    cr = (P3[:, 1, 0] - P3[:, 0, 0]) * (P3[:, 2, 1] - P3[:, 0, 1]) - (P3[:, 2, 0] - P3[:, 0, 0]) * (P3[:, 1, 1] - P3[:, 0, 1])
    F[cr < 0] = F[cr < 0][:, [0, 2, 1]]
    UV = np.tile(np.array([[0.0, 0.0], [1.0, 0.0]]), (m * 5, 1))
    UV[:, 1] = np.repeat(np.tile(f * 5.0, m), 2)
    B.g.add("det_paint", V, F, UV, "vis")
    B.notes["parking_bays"] = len(bs)
    B.notes["parking_bay_lines"] = m
