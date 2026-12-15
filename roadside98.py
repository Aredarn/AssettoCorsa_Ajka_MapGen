"""
roadside98.py - v98: more kinds of things beside the open world's roads (the driver: "tobb fele objektum az utak melle").

At their real places (OpenStreetMap nodes): wayside crosses and memorials off the loop road (until now only those within
80 m of the loop were built: 46 of some 240), picture pillars (shrines), hunting stands, wells, fire hydrants, notice
boards, picnic tables, game feeders, recycling bins, barriers of the forest roads (open).
Placed by the land use: straw bales and bale stacks on stubble, wrapped bales on alfalfa, log piles on the edge of
forest roads, beehives on the edge of the woods.

Everything is in one picture (det_rs, 8 x 4 cells), so a chunk of land costs one more draw call. Drawn to ~1.8 km
(ac_package.MID). Nothing stands closer than 1.2 m to a carriageway.
"""
import math

import numpy as np

MATERIALS = ("det_rs",)
NC, NR = 8, 4
CELLS = ["straw", "strawend", "wrapw", "wrapg", "wood", "wooddark", "bark", "logs",
         "stone", "plaster", "tile", "red", "yellow", "blue", "green", "board",
         "redwhite", "steel", "niche", "hive1", "hive2", "hive3", "concrete", "corpus",
         "black", "white", "arrow", "hay", "roofwood", "gold", "logend", "rust"]


def uv(cell, m=0.02):
    k = CELLS.index(cell)
    c, r = k % NC, k // NC
    return (c + m) / NC, (c + 1 - m) / NC, 1 - (r + 1 - m) / NR, 1 - (r + m) / NR


class Out:
    """one object's triangles; flushed with its place"""

    def __init__(self, g):
        self.g = g
        self.V, self.F, self.T = [], [], []

    def poly(self, cell, pts):
        u0, u1, v0, v1 = uv(cell)
        n = len(self.V)
        self.V += [tuple(map(float, p)) for p in pts]
        self.T += [(u0, v0), (u1, v0), (u1, v1), (u0, v1)][:len(pts)]
        self.F.append((n, n + 1, n + 2))
        if len(pts) == 4:
            self.F.append((n, n + 2, n + 3))

    def box(self, cell, c, size, yaw=0.0, top=None, ends=None):
        """c = (x, y, z of the bottom); size along yaw, across, up"""
        x, y, z = c
        a, b, h = size[0] / 2, size[1] / 2, size[2]
        cs, sn = math.cos(yaw), math.sin(yaw)
        P = lambda u, v, w: (x + u * cs - v * sn, y + u * sn + v * cs, z + w)      # noqa: E731
        self.poly(cell, [P(-a, -b, 0), P(a, -b, 0), P(a, -b, h), P(-a, -b, h)])
        self.poly(cell, [P(a, b, 0), P(-a, b, 0), P(-a, b, h), P(a, b, h)])
        self.poly(ends or cell, [P(a, -b, 0), P(a, b, 0), P(a, b, h), P(a, -b, h)])
        self.poly(ends or cell, [P(-a, b, 0), P(-a, -b, 0), P(-a, -b, h), P(-a, b, h)])
        self.poly(top or cell, [P(-a, -b, h), P(a, -b, h), P(a, b, h), P(-a, b, h)])

    def roof(self, cell, c, size, yaw, rise):
        """a gable roof, ridge along yaw; size along, across"""
        x, y, z = c
        a, b = size[0] / 2, size[1] / 2
        cs, sn = math.cos(yaw), math.sin(yaw)
        P = lambda u, v, w: (x + u * cs - v * sn, y + u * sn + v * cs, z + w)      # noqa: E731
        for s in (1, -1):
            q = [P(-a * s, -b * s, 0), P(a * s, -b * s, 0), P(a * s, 0, rise), P(-a * s, 0, rise)]
            self.poly(cell, q)
            self.poly(cell, q[::-1])
        self.poly(cell, [P(a, -b, 0), P(a, b, 0), P(a, 0, rise)])
        self.poly(cell, [P(-a, b, 0), P(-a, -b, 0), P(-a, 0, rise)])

    def pyramid(self, cell, c, side, yaw, rise):
        x, y, z = c
        a = side / 2
        cs, sn = math.cos(yaw), math.sin(yaw)
        P = lambda u, v, w: (x + u * cs - v * sn, y + u * sn + v * cs, z + w)      # noqa: E731
        Q = [P(-a, -a, 0), P(a, -a, 0), P(a, a, 0), P(-a, a, 0)]
        for k in range(4):
            self.poly(cell, [Q[k], Q[(k + 1) % 4], P(0, 0, rise)])

    def drum(self, side, end, c, r, w, yaw, n=10):
        """a cylinder lying on its side (a round bale), axis along yaw; c = the point on the ground"""
        x, y, z = c
        cs, sn = math.cos(yaw), math.sin(yaw)
        u0, u1, v0, v1 = uv(side)
        e0, e1, f0, f1 = uv(end)
        ring = [(r * math.cos(2 * math.pi * k / n), r + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
        P = lambda u, q: (x + u * cs - q[0] * sn, y + u * sn + q[0] * cs, z + q[1])  # noqa: E731
        for k in range(n):
            q0, q1 = ring[k], ring[(k + 1) % n]
            i = len(self.V)
            self.V += [P(w / 2, q0), P(w / 2, q1), P(-w / 2, q1), P(-w / 2, q0)]
            t0, t1 = v0 + (v1 - v0) * (k % 5) / 5, v0 + (v1 - v0) * (k % 5 + 1) / 5
            self.T += [(u1, t0), (u1, t1), (u0, t1), (u0, t0)]
            self.F += [(i, i + 2, i + 1), (i, i + 3, i + 2)]
        for s in (1, -1):
            i = len(self.V)
            self.V.append(P(s * w / 2, (0.0, r)))
            self.T.append(((e0 + e1) / 2, (f0 + f1) / 2))
            for q in ring:
                self.V.append(P(s * w / 2, q))
                self.T.append(((e0 + e1) / 2 + q[0] / r * (e1 - e0) * 0.48, (f0 + f1) / 2 + (q[1] - r) / r * (f1 - f0) * 0.48))
            for k in range(n):
                a, b = i + 1 + k, i + 1 + (k + 1) % n
                self.F.append((i, a, b) if s > 0 else (i, b, a))

    def flush(self, group="vis"):
        if self.F:
            self.g.add("det_rs", self.V, self.F, self.T, group)
        self.V, self.F, self.T = [], [], []


def build(B, elements, to_local, lu, items=()):
    """after the houses, fences and signs. elements: the whole area's OSM elements; lu: the land use raster or None"""
    rng = np.random.default_rng(9898)
    S = B.S
    if S is None or not S.get("ways"):
        return
    o = Out(B.g)
    cnt = {}
    taken = {}                                            # 4 m grid: nothing inside something else

    def free(x, y, r=2.0):
        for a in range(int((x - r) // 4), int((x + r) // 4) + 1):
            for b in range(int((y - r) // 4), int((y + r) // 4) + 1):
                if (a, b) in taken:
                    return False
        return True

    def take(x, y, r=2.0):
        for a in range(int((x - r) // 4), int((x + r) // 4) + 1):
            for b in range(int((y - r) // 4), int((y + r) // 4) + 1):
                taken[(a, b)] = 1

    cen = getattr(B, "_bld_cen", np.zeros((0, 2)))
    bcell = {}
    for k, (a, b) in enumerate(cen):
        bcell.setdefault((int(a // 40), int(b // 40)), []).append(k)

    def house_near(x, y, r):
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                for k in bcell.get((int(x // 40) + a, int(y // 40) + b), ()):
                    if math.hypot(cen[k][0] - x, cen[k][1] - y) < r:
                        return True
        return False

    def clear(x, y):                                      # metres from the nearest carriageway's edge
        return B.road_dist(x, y) - B.hw

    def level(x, y, r):
        z = [B.ground(x + a * r, y + b * r) for a, b in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))]
        return min(z), max(z) - min(z)

    def add(kind, x, y, r=1.5, group="vis"):
        o.flush(group)
        take(x, y, r)
        cnt[kind] = cnt.get(kind, 0) + 1

    # ------------------------------------------------ the real places
    def facing(x, y):
        """yaw whose +across side looks at the nearest road; (yaw along the road)"""
        cx, cy, tx, ty, nx, ny, hw = B.road_frame(x, y)
        return math.atan2(y - cy, x - cx) if math.hypot(x - cx, y - cy) > 0.5 else math.atan2(ny, nx)

    nodes = []
    for e in elements:
        t = e.get("tags") or {}
        if not t:
            continue
        if e.get("type") == "node" and "lon" in e:
            lo, la = e["lon"], e["lat"]
        elif e.get("type") == "way" and t.get("historic") == "wayside_shrine" and e.get("geometry"):
            g = [p for p in e["geometry"] if p]
            if not g:
                continue
            lo, la = sum(p["lon"] for p in g) / len(g), sum(p["lat"] for p in g) / len(g)
        else:
            continue
        am, hi, mm, to = t.get("amenity"), t.get("historic"), t.get("man_made"), t.get("tourism")
        k = None
        if hi == "wayside_cross" or mm == "cross":
            k = "cross"
        elif hi == "memorial" and t.get("memorial") not in ("plaque", "blue_plaque", "stolperstein", "bust"):
            k = "memorial"
        elif hi == "wayside_shrine":
            k = "shrine"
        elif am == "hunting_stand":
            k = "stand"
        elif am == "game_feeding":
            k = "feeder"
        elif am == "recycling":
            k = "bins"
        elif mm == "water_well":
            k = "well"
        elif t.get("emergency") == "fire_hydrant":
            k = "hydrant"
        elif to == "information" and t.get("information") in ("board", "map"):
            k = "board"
        elif to == "information" and t.get("information") == "guidepost":
            k = "guidepost"
        elif to == "picnic_site" or t.get("leisure") == "picnic_table":
            k = "picnic"
        elif t.get("barrier") in ("lift_gate", "swing_gate"):
            k = "barrier"
        if k:
            nodes.append((k, lo, la))
    if nodes:
        X, Y = to_local(np.array([q[1] for q in nodes]), np.array([q[2] for q in nodes]))
        X, Y = np.ravel(X), np.ravel(Y)
    reach = dict(cross=180, memorial=140, shrine=180, stand=320, feeder=200, bins=60, well=120, hydrant=40, board=80, guidepost=60,
                 picnic=100, barrier=40)
    gap = dict(hydrant=0.6, guidepost=0.8, barrier=0.9)
    old = [(q[1], q[2]) for q in items]
    for i, (k, _, _) in enumerate(nodes):
        x, y = float(X[i]), float(Y[i])
        c = clear(x, y)
        if c > reach[k]:
            continue
        if k in ("cross", "memorial") and any(math.hypot(x - a, y - b) < 6.0 for a, b in old) and B.nearest(x, y)[1] <= 80:
            continue                                      # (DetailBuilder.crosses_memorials has it)
        need = gap.get(k, 1.8)
        if c < need:
            x, y = B.off_asphalt(x, y, need)
            if clear(x, y) < need - 0.15:
                continue
        if k in ("stand", "feeder", "bins", "well", "picnic") and house_near(x, y, 7.0):
            continue
        if not free(x, y, 0.5):
            continue
        z, dz = level(x, y, 0.8)
        yaw = facing(x, y)                                # +u = away from the road
        u = np.array([math.cos(yaw), math.sin(yaw)])
        v = np.array([-u[1], u[0]])
        Q = lambda a, b: (x + u[0] * a + v[0] * b, y + u[1] * a + v[1] * b)       # noqa: E731
        if k == "cross":
            o.box("stone", (x, y, z - 0.3), (1.3, 1.5, 0.55), yaw)
            o.box("stone", (x, y, z + 0.25), (0.75, 0.75, 1.15), yaw)
            o.box("stone", (x, y, z + 1.4), (0.2, 0.24, 2.5), yaw)
            o.box("stone", (x, y, z + 3.0), (0.2, 1.35, 0.24), yaw)
            q = Q(-0.14, 0)
            o.box("corpus", (q[0], q[1], z + 2.1), (0.08, 0.2, 1.1), yaw)
            o.box("corpus", (q[0], q[1], z + 3.05), (0.08, 0.95, 0.12), yaw)
            add(k, x, y, 1.0, "phys" if c < 12 else "vis")
        elif k == "memorial":
            o.box("stone", (x, y, z - 0.3), (1.2, 1.7, 0.5), yaw)
            o.box("stone", (x, y, z + 0.2), (0.45, 1.05, 1.75), yaw)
            q = Q(-0.24, 0)
            o.box("black", (q[0], q[1], z + 0.75), (0.03, 0.75, 0.85), yaw)
            add(k, x, y, 1.0, "phys" if c < 12 else "vis")
        elif k == "shrine":
            o.box("plaster", (x, y, z - 0.3), (1.0, 1.0, 1.4), yaw)
            o.box("plaster", (x, y, z + 1.1), (0.8, 0.8, 1.25), yaw)
            q = Q(-0.42, 0)
            o.box("niche", (q[0], q[1], z + 1.25), (0.04, 0.56, 0.9), yaw)
            o.pyramid("tile", (x, y, z + 2.35), 1.15, yaw, 0.65)
            o.box("black", (x, y, z + 2.95), (0.05, 0.05, 0.5), yaw)
            o.box("black", (x, y, z + 3.2), (0.05, 0.3, 0.05), yaw)
            add(k, x, y, 1.0, "phys" if c < 12 else "vis")
        elif k == "stand":
            for a in (-0.75, 0.75):
                for b in (-0.75, 0.75):
                    q = Q(a, b)
                    o.box("wooddark", (q[0], q[1], z - 0.4), (0.13, 0.13, 5.9), yaw)
            o.box("wood", (x, y, z + 3.4), (1.7, 1.7, 0.1), yaw)
            for a, b, s in ((-0.8, 0, (0.06, 1.7, 1.0)), (0.8, 0, (0.06, 1.7, 1.0)), (0, -0.8, (1.7, 0.06, 1.0)), (0, 0.8, (1.7, 0.06, 1.0))):
                q = Q(a, b)
                o.box("wood", (q[0], q[1], z + 3.5), s, yaw)
            o.box("wooddark", (x, y, z + 5.4), (2.1, 2.1, 0.1), yaw)
            for s in (-0.28, 0.28):                        # the ladder
                q0, q1 = Q(1.9, s), Q(0.85, s)
                w = np.array([v[0], v[1]]) * 0.05
                f = [(q0[0] - w[0], q0[1] - w[1], z - 0.1), (q0[0] + w[0], q0[1] + w[1], z - 0.1), (q1[0] + w[0], q1[1] + w[1], z + 3.6), (q1[0] - w[0], q1[1] - w[1], z + 3.6)]
                o.poly("wooddark", f)
                o.poly("wooddark", f[::-1])
            for s in range(1, 9):
                q = Q(1.9 - 1.05 * s / 9, 0)
                o.box("wooddark", (q[0], q[1], z - 0.1 + 3.7 * s / 9), (0.05, 0.6, 0.05), yaw)
            add(k, x, y, 1.5)
        elif k == "feeder":
            for a in (-1.0, 1.0):
                for b in (-0.5, 0.5):
                    q = Q(b, a)
                    o.box("wooddark", (q[0], q[1], z - 0.3), (0.1, 0.1, 2.1), yaw)
            o.box("hay", (x, y, z + 0.75), (0.7, 1.9, 0.7), yaw)
            o.roof("roofwood", (x, y, z + 1.75), (2.6, 1.7), yaw + math.pi / 2, 0.6)
            add(k, x, y, 1.5)
        elif k == "bins":
            for n_, (col, b) in enumerate((("yellow", -1.9), ("blue", 0.0), ("green", 1.9))):
                q = Q(0.3, b)
                if clear(*q) < 1.0:
                    continue
                o.box(col, (q[0], q[1], z - 0.05), (1.2, 1.5, 1.25), yaw)
                o.box(col, (q[0], q[1], z + 1.2), (0.85, 1.2, 0.25), yaw)
                p = Q(0.3 - 0.61, b)
                o.box("black", (p[0], p[1], z + 0.85), (0.04, 0.6, 0.16), yaw)
            add(k, x, y, 2.5, "phys")
        elif k == "well":
            n = 10
            for a in range(n):
                p0, p1 = 2 * math.pi * a / n, 2 * math.pi * (a + 1) / n
                A_, B_ = (x + 0.65 * math.cos(p0), y + 0.65 * math.sin(p0)), (x + 0.65 * math.cos(p1), y + 0.65 * math.sin(p1))
                o.poly("concrete", [(*A_, z - 0.4), (*B_, z - 0.4), (*B_, z + 0.85), (*A_, z + 0.85)])
                o.poly("wood", [(*A_, z + 0.85), (*B_, z + 0.85), (x, y, z + 0.9)])
            for b in (-0.75, 0.75):
                q = Q(0, b)
                o.box("wooddark", (q[0], q[1], z - 0.2), (0.1, 0.1, 2.2), yaw)
            o.box("wooddark", (x, y, z + 1.45), (0.16, 1.5, 0.16), yaw)
            o.roof("roofwood", (x, y, z + 1.95), (2.0, 1.5), yaw + math.pi / 2, 0.55)
            add(k, x, y, 1.0, "phys" if c < 12 else "vis")
        elif k == "hydrant":
            o.box("red", (x, y, z - 0.1), (0.16, 0.16, 0.85), yaw)
            o.box("red", (x, y, z + 0.5), (0.14, 0.36, 0.12), yaw)
            o.box("steel", (x, y, z + 0.75), (0.2, 0.2, 0.1), yaw)
            add(k, x, y, 0.5)
        elif k == "board":
            for b in (-0.75, 0.75):
                q = Q(0, b)
                o.box("wooddark", (q[0], q[1], z - 0.3), (0.12, 0.12, 2.5), yaw)
            o.box("board", (x, y, z + 0.85), (0.06, 1.4, 1.0), yaw)
            o.roof("roofwood", (x, y, z + 2.1), (2.0, 0.8), yaw + math.pi / 2, 0.3)
            add(k, x, y, 1.0)
        elif k == "guidepost":
            o.box("wooddark", (x, y, z - 0.3), (0.12, 0.12, 2.7), yaw)
            for j, (a, s) in enumerate(((0.35, 1), (-0.35, -1), (0.35, 1))):
                q = Q(0, a)
                o.box("arrow", (q[0], q[1], z + 1.65 + 0.24 * j), (0.04, 0.75, 0.18), yaw)
            add(k, x, y, 0.5)
        elif k == "picnic":
            if dz > 0.6:
                continue
            o.box("wood", (x, y, z + 0.7), (0.8, 1.9, 0.07), yaw)
            for b in (-0.7, 0.7):
                q = Q(0, b)
                o.box("wooddark", (q[0], q[1], z - 0.2), (0.6, 0.1, 0.9), yaw)
            for a in (-0.75, 0.75):
                q = Q(a, 0)
                o.box("wood", (q[0], q[1], z + 0.4), (0.3, 1.9, 0.07), yaw)
                for b in (-0.7, 0.7):
                    p = Q(a, b)
                    o.box("wooddark", (p[0], p[1], z - 0.2), (0.25, 0.1, 0.6), yaw)
            add(k, x, y, 1.5)
        elif k == "barrier":                               # open: the bar stands up beside the road
            o.box("redwhite", (x, y, z - 0.2), (0.22, 0.22, 1.2), yaw)
            o.box("redwhite", (x, y, z + 0.9), (0.1, 0.1, 3.6), yaw)
            o.box("steel", (x, y, z + 0.6), (0.35, 0.2, 0.35), yaw)
            add(k, x, y, 0.6, "phys")

    # ------------------------------------------------ by the land use
    if lu is not None:
        import landuse as LU
        import landuse_build as LB
        crop = {}
        for n_, f in enumerate(lu["fields"]):
            crop[n_] = f["crop"]
        # (sample()'s field number is the index into fields, -1 = none; checked on the raster)
        lines = [(w["P"], w["w"] / 2, w) for w in S["ways"] if not w.get("ring") and w["cls"] != "cycleway"]
        k_ = max(1, int(round(3.0 / B.c["step"])))
        loop = np.c_[B.cx, B.cy][::k_]
        for a in range(0, len(loop) - 1, 100):
            q = loop[a:a + 101]
            if len(q) > 3:
                lines.append((q, B.hw, dict(cls="secondary")))
        seen = {}
        piles = hives = 0
        last_pile, last_hive = [], []
        for P, half, w in lines:
            if len(P) < 4:
                continue
            L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
            for sd in np.arange(10.0, L[-1] - 5.0, 30.0):
                i = int(np.clip(np.searchsorted(L, sd), 1, len(P) - 1))
                t = P[i] - P[i - 1]
                t = t / (math.hypot(*t) or 1.0)
                n = np.array([-t[1], t[0]])
                c0 = P[i - 1] + t * (sd - L[i - 1])
                for side in (1.0, -1.0):
                    p = c0 + n * side * (half + 45.0)
                    cl, fi = LB.sample(lu, np.array([p[0]]), np.array([p[1]]))
                    cl, fi = int(cl[0]), int(fi[0])
                    if cl == LU.FIELD and fi in crop and crop[fi] in ("stubble", "alfalfa") and fi not in seen:
                        seen[fi] = (p, t, n * side, crop[fi])
                    near = c0 + n * side * (half + 4.0)
                    cn = int(LB.sample(lu, np.array([near[0] + n[0] * side * 5]), np.array([near[1] + n[1] * side * 5]))[0][0])
                    if cn == LU.FOREST and rng.random() < 0.16 and (w.get("forest") or w["cls"] in ("unclassified", "service", "tertiary", "secondary")):
                        q = c0 + n * side * (half + (4.6 if not w.get("forest") else 3.4))
                        if any(math.hypot(q[0] - a, q[1] - b) < 450.0 for a, b in last_pile) or not free(q[0], q[1], 4.0):
                            continue
                        ends_ = [q + t * s for s in (-3.2, 0, 3.2)]
                        if min(clear(*e) for e in ends_) < 1.4 or house_near(q[0], q[1], 60.0):
                            continue
                        z = [B.ground(*e) for e in ends_]
                        _, dz = level(q[0], q[1], 1.4)
                        if max(z) - min(z) > 0.6 or dz > 0.8:
                            continue
                        yaw = math.atan2(t[1], t[0])
                        for m in range(1 + int(rng.random() < 0.45)):
                            c = q + t * (m * 4.9 - 1.2)
                            if clear(c[0] + t[0] * 2, c[1] + t[1] * 2) < 1.4 or clear(c[0] - t[0] * 2, c[1] - t[1] * 2) < 1.4:
                                continue
                            zg = B.ground(*c) - 0.15
                            h = 0.0
                            for wd, hh in ((2.5, 0.75), (1.9, 0.5), (1.1, 0.35)):
                                o.box("bark", (c[0], c[1], zg + h), (4.0, wd, hh), yaw, ends="logs")
                                h += hh
                            add("log pile", c[0], c[1], 2.5, "phys")
                        last_pile.append((q[0], q[1]))
                        piles += 1
                    elif cl == LU.MEADOW and cn != LU.FOREST and rng.random() < 0.02:
                        q = c0 + n * side * (half + 16.0)
                        if any(math.hypot(q[0] - a, q[1] - b) < 3500.0 for a, b in last_hive) or house_near(q[0], q[1], 80.0) or clear(*q) < 10:
                            continue
                        _, dz = level(q[0], q[1], 3.0)
                        if dz > 0.9:
                            continue
                        yaw = math.atan2(t[1], t[0])
                        for m in range(int(rng.integers(8, 15))):
                            c = q + t * (m * 0.95 - 5.0) + n * side * (0.4 * float(rng.random()))
                            if clear(*c) < 6.0:
                                continue
                            zg = B.ground(*c)
                            col = ["hive1", "hive2", "hive3"][int(rng.integers(3))]
                            o.box("wooddark", (c[0], c[1], zg - 0.05), (0.5, 0.5, 0.2), yaw)
                            o.box(col, (c[0], c[1], zg + 0.15), (0.48, 0.5, 0.75), yaw, top="steel")
                        add("beehives", q[0], q[1], 5.0)
                        last_hive.append((q[0], q[1]))
                        hives += 1
        for fi, (p, t, n, cr) in seen.items():
            if cr == "alfalfa" and rng.random() > 0.25:
                continue
            kind = "wrap" if cr == "alfalfa" else ("round" if rng.random() < 0.68 else "square")
            yaw0 = math.atan2(t[1], t[0])
            placed = 0
            want = int(rng.integers(8, 22))
            du, dv = float(rng.uniform(24, 34)), float(rng.uniform(17, 24))
            spots = [(a, b) for b in range(0, 7) for a in range(-4, 5)]
            for a, b in spots:
                if placed >= want:
                    break
                c = p - n * 22.0 + t * (a * du + float(rng.normal(0, 3.5))) + n * (b * dv + float(rng.normal(0, 1.5)))
                if int(LB.sample(lu, np.array([c[0]]), np.array([c[1]]))[1][0]) != fi or clear(*c) < 9.0 or not free(c[0], c[1], 2.0):
                    continue
                zg = B.ground(*c)
                _, dz = level(c[0], c[1], 0.8)
                if dz > 0.5 or house_near(c[0], c[1], 25.0):
                    continue
                yw = yaw0 + float(rng.normal(0, 0.35)) + (math.pi / 2 if rng.random() < 0.15 else 0.0)
                if kind == "square":
                    o.box("straw", (c[0], c[1], zg - 0.05), (2.3, 1.2, 0.95), yw)
                else:
                    o.drum("straw" if kind == "round" else "wrapw", "strawend" if kind == "round" else "wrapw",
                           (c[0], c[1], zg - 0.05), 0.68, 1.22, yw)
                add("bales", c[0], c[1], 1.5, "phys" if clear(*c) < 30 else "vis")
                placed += 1
            if cr == "stubble" and rng.random() < 0.22:       # a stack at the field's edge, like a wall
                c = p - n * 26.0
                if clear(*c) > 9.0 and free(c[0], c[1], 8.0) and level(c[0], c[1], 5.0)[1] < 0.8 and \
                        int(LB.sample(lu, np.array([c[0]]), np.array([c[1]]))[1][0]) == fi:
                    zg = level(c[0], c[1], 5.0)[0] - 0.1
                    for h in range(4):
                        for a in range(6 - h // 2):
                            for b in (-0.65, 0.65):
                                q = c + t * ((a - 2.5 + h // 2 * 0.5) * 2.35) + n * b
                                o.box("straw", (q[0], q[1], zg + h * 0.95), (2.3, 1.25, 0.94), yaw0)
                    add("bale stack", c[0], c[1], 8.0, "phys")
    for k, n in cnt.items():
        B.notes["rs98_" + k.replace(" ", "_")] = n
    print("[track] roadside98: " + ", ".join("%s %d" % q for q in sorted(cnt.items(), key=lambda q: -q[1])))


def make_textures(tex_dir):
    """the det_rs atlas, all drawn here"""
    import os
    from PIL import Image, ImageDraw
    rng = np.random.default_rng(98)
    S = 128
    im = Image.new("RGB", (S * NC, S * NR), (128, 128, 128))

    def noise(col, amp=10, sx=1, sy=1):
        a = rng.normal(0, amp, (S // sy + 1, S // sx + 1))
        a = np.kron(a, np.ones((sy, sx)))[:S, :S]
        return Image.fromarray(np.clip(np.array(col, float)[None, None] + a[..., None], 0, 255).astype(np.uint8))

    def put(cell, p):
        k = CELLS.index(cell)
        im.paste(p, ((k % NC) * S, (k // NC) * S))

    def lines(p, col, n, horizontal=True, var=25, w=1):
        d = ImageDraw.Draw(p)
        for _ in range(n):
            a, b, L = int(rng.integers(S)), int(rng.integers(S)), int(rng.integers(8, 40))
            c = tuple(int(np.clip(v + rng.integers(-var, var), 0, 255)) for v in col)
            d.line((a, b, a + L, b + int(rng.integers(-3, 4))) if horizontal else (a, b, a + int(rng.integers(-3, 4)), b + L), fill=c, width=w)
        return p
    put("straw", lines(noise((204, 172, 104), 12), (214, 184, 116), 420))
    p = noise((196, 164, 98), 12)
    d = ImageDraw.Draw(p)
    for r in range(62, 2, -5):
        c = int(rng.integers(-22, 12))
        d.ellipse((64 - r, 64 - r, 64 + r, 64 + r), outline=(186 + c, 154 + c, 92 + c), width=2)
    put("strawend", p)
    put("hay", lines(noise((164, 158, 96), 12), (174, 166, 100), 400))
    put("wrapw", lines(noise((226, 230, 226), 4), (206, 212, 208), 60))
    put("wrapg", lines(noise((126, 160, 120), 4), (110, 146, 106), 60))
    for k, c in (("wood", (158, 122, 80)), ("wooddark", (98, 76, 54)), ("roofwood", (112, 84, 58))):
        p = lines(noise(c, 7), c, 130, False, 18)
        d = ImageDraw.Draw(p)
        for x in range(0, S, 21):
            d.line((x, 0, x, S), fill=tuple(int(v * 0.6) for v in c), width=2)
        put(k, p)
    p = lines(noise((104, 88, 70), 12), (88, 74, 60), 200, True, 22, 2)
    d = ImageDraw.Draw(p)
    for y in range(0, S, 26):
        d.line((0, y, S, y), fill=(48, 40, 32), width=4)
    put("bark", p)
    p = noise((52, 44, 36), 6)
    d = ImageDraw.Draw(p)
    for y in range(13, S + 13, 24):
        for x in range(0 if (y // 24) % 2 else 13, S + 13, 26):
            r = int(rng.integers(9, 14))
            c = int(rng.integers(-18, 14))
            d.ellipse((x - r, y - r, x + r, y + r), fill=(206 + c, 168 + c, 116 + c), outline=(84, 66, 48), width=2)
            d.ellipse((x - r // 2, y - r // 2, x + r // 2, y + r // 2), outline=(176 + c, 136 + c, 88 + c))
    put("logs", p)
    put("logend", p)
    for k, c, a in (("stone", (176, 170, 156), 13), ("plaster", (232, 228, 216), 6), ("red", (196, 30, 28), 4), ("yellow", (232, 190, 36), 4),
                    ("blue", (38, 84, 160), 4), ("green", (48, 116, 62), 4), ("steel", (150, 154, 156), 5), ("concrete", (160, 158, 152), 10),
                    ("black", (34, 34, 36), 4), ("white", (236, 236, 232), 4), ("gold", (196, 160, 60), 4), ("corpus", (196, 190, 172), 8),
                    ("rust", (128, 78, 52), 12), ("hive1", (212, 176, 60), 5), ("hive2", (92, 138, 178), 5), ("hive3", (196, 196, 186), 5)):
        p = noise(c, a)
        if k.startswith("hive"):
            d = ImageDraw.Draw(p)
            d.line((0, 64, S, 64), fill=tuple(int(v * 0.6) for v in c), width=4)
            d.rectangle((44, 108, 84, 114), fill=(40, 34, 28))
        put(k, p)
    p = noise((168, 84, 58), 8)
    d = ImageDraw.Draw(p)
    for y in range(0, S, 12):
        d.line((0, y, S, y), fill=(112, 54, 40), width=2)
        for x in range((y // 12 % 2) * 8, S, 16):
            d.line((x, y, x, y + 12), fill=(132, 64, 46), width=1)
    put("tile", p)
    p = noise((232, 226, 208), 4)                          # a notice board: a map and lines of text, nothing readable
    d = ImageDraw.Draw(p)
    d.rectangle((0, 0, S - 1, S - 1), outline=(96, 70, 46), width=7)
    d.rectangle((14, 34, 76, 112), fill=(170, 196, 140))
    d.line((18, 100, 40, 70, 52, 76, 72, 42), fill=(196, 60, 40), width=3)
    d.line((20, 44, 46, 60, 70, 96), fill=(90, 130, 190), width=3)
    d.rectangle((14, 14, 112, 26), fill=(60, 96, 62))
    for y in range(38, 112, 7):
        d.line((84, y, 84 + int(rng.integers(16, 30)), y), fill=(90, 86, 78), width=2)
    put("board", p)
    p = noise((236, 236, 232), 4)
    d = ImageDraw.Draw(p)
    for y in range(0, S, 32):
        d.rectangle((0, y, S, y + 15), fill=(200, 28, 28))
    put("redwhite", p)
    p = noise((216, 206, 186), 5)                           # the shrine's niche: an arch, a painted figure
    d = ImageDraw.Draw(p)
    d.pieslice((18, 8, 110, 100), 180, 360, fill=(58, 72, 104))
    d.rectangle((18, 54, 110, 122), fill=(58, 72, 104))
    d.ellipse((54, 34, 74, 54), fill=(214, 178, 146))
    d.polygon([(64, 50), (40, 118), (88, 118)], fill=(150, 44, 48))
    d.polygon([(64, 54), (76, 118), (92, 118)], fill=(48, 84, 150))
    put("niche", p)
    p = noise((222, 190, 60), 5)
    d = ImageDraw.Draw(p)
    d.rectangle((0, 0, S - 1, S - 1), outline=(90, 74, 30), width=6)
    for y in (40, 66, 90):
        d.line((20, y, 104, y), fill=(60, 52, 34), width=7)
    put("arrow", p)
    im.save(os.path.join(tex_dir, "det_rs_diff.png"))
