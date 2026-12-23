"""
detail_build.py - village and roadside detail for one stretch of the track, from OpenStreetMap.

Everything is built as plain numpy geometry in the track's local metres (Blender axes: x east, y north, z up):
  houses       real OSM footprints: plinth, plastered walls, windows, a door on the street side, gable or hip
               roofs (red/brown/grey tiles, corrugated iron on sheds), chimneys; churches get a tower and spire
  power lines  OSM minor_line poles (concrete) with cross arms and three sagging wires; lamps on village poles
  signs        village name / end-of-village signs where the road enters or leaves a village (OSM landuse),
               bus-stop signs at OSM bus stops, priority-road signs after junctions
  road side    Hungarian delineator posts every 50 m outside villages, guardrails on bridges and high
               embankments, bus shelters, wayside crosses, memorials, OSM fences
  side roads   the first metres of every OSM side road / track joining the main road (asphalt or dirt)
  trees        garden trees behind houses and OSM tree rows (handed back to the tree sprite system)

build(ctx) returns (parts, extra_trees, materials). No Blender imports.
"""
import math
import re
import numpy as np

import trackcfg as TC

import detail_textures as DT

TILE = dict(DT.SIZES)            # metres per texture repeat for the scanned materials
TILE["asphalt_w"], TILE["asphalt_l"] = 2.52, 12.0


# =========================================================================================== small geometry kit

def _hv(t):
    """a power=line of 100 kV and more (or one OSM gives no voltage: in this area those are the 132 kV lines on pylons)"""
    v = str(t.get("voltage") or "").split(";")[0].strip()
    try:
        return float(v) >= 100000 if v else True
    except ValueError:
        return True

class Geo:
    """collects triangles per (material, group); group 'phys' becomes collision (walls), others are visual"""

    def __init__(self):
        self.buf = {}
        self.far = False              # True while something tall is built (towers, churches, pylons): drawn at any distance

    def add(self, mat, V, F, UV, group="vis"):
        V = np.asarray(V, float).reshape(-1, 3)
        F = np.asarray(F, np.int32).reshape(-1, 3)
        UV = np.asarray(UV, float).reshape(-1, 2)
        if self.far and group == "vis":
            group = "far"
        b = self.buf.setdefault((mat, group), [[], [], [], 0, {}])
        b[0].append(V)
        b[1].append(F + np.int32(b[3]))
        b[2].append(UV)
        b[3] += len(V)
        n = b[4].get("n", 0) + 1                               # (millions of tiny arrays cost GBs: packed now and then)
        if n >= 4000:
            k = b[4].get("k", 0)
            for j in (0, 1, 2):
                b[j][k:] = [np.vstack(b[j][k:])]
            b[4]["k"], n = k + 1, 0
        b[4]["n"] = n

    def quad(self, mat, p0, p1, p2, p3, uv=((0, 0), (1, 0), (1, 1), (0, 1)), group="vis", double=False):
        """p0..p3 counter-clockwise seen from the front"""
        self.add(mat, [p0, p1, p2, p3], [[0, 1, 2], [0, 2, 3]], uv, group)
        if double:
            self.add(mat, [p0, p1, p2, p3], [[0, 2, 1], [0, 3, 2]], uv, group)

    def tri(self, mat, p0, p1, p2, uv, group="vis"):
        self.add(mat, [p0, p1, p2], [[0, 1, 2]], uv, group)

    def box(self, mat, c, size, yaw=0.0, tile=None, group="vis", uv_full=False, bottom=False):
        """box centred on c=(x,y,z_bottom) with size (sx, sy, sz), rotated by yaw about z"""
        sx, sy, sz = size
        cx, cy, cz = c
        cyw, syw = math.cos(yaw), math.sin(yaw)

        def P(u, v, w):
            return (cx + u * cyw - v * syw, cy + u * syw + v * cyw, cz + w)
        hx, hy = sx / 2, sy / 2
        faces = [  # (corners in local u,v,w) counter-clockwise from outside, face width, face height
            ([(-hx, -hy, 0), (hx, -hy, 0), (hx, -hy, sz), (-hx, -hy, sz)], sx, sz),
            ([(hx, -hy, 0), (hx, hy, 0), (hx, hy, sz), (hx, -hy, sz)], sy, sz),
            ([(hx, hy, 0), (-hx, hy, 0), (-hx, hy, sz), (hx, hy, sz)], sx, sz),
            ([(-hx, hy, 0), (-hx, -hy, 0), (-hx, -hy, sz), (-hx, hy, sz)], sy, sz),
            ([(-hx, -hy, sz), (hx, -hy, sz), (hx, hy, sz), (-hx, hy, sz)], sx, sy),
        ]
        if bottom:
            faces.append(([(-hx, hy, 0), (hx, hy, 0), (hx, -hy, 0), (-hx, -hy, 0)], sx, sy))
        for corners, fw, fh in faces:
            pts = [P(*q) for q in corners]
            if uv_full or not tile:
                uv = ((0, 0), (1, 0), (1, 1), (0, 1))
            else:
                uv = ((0, 0), (fw / tile, 0), (fw / tile, fh / tile), (0, fh / tile))
            self.quad(mat, *pts, uv=uv, group=group)

    def tube(self, mat, pts, r, group="vis", sides=4):
        """thin closed tube along a polyline (wires)"""
        pts = np.asarray(pts, float)
        n = len(pts)
        d = np.gradient(pts, axis=0)
        d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
        up = np.array([0.0, 0.0, 1.0])
        s1 = np.cross(d, up)
        s1 /= np.maximum(np.linalg.norm(s1, axis=1, keepdims=True), 1e-9)
        s2 = np.cross(s1, d)
        ang = np.linspace(0, 2 * math.pi, sides, endpoint=False)
        V = (pts[:, None, :] + r * (np.cos(ang)[None, :, None] * s1[:, None, :] + np.sin(ang)[None, :, None] * s2[:, None, :])).reshape(-1, 3)
        F = []
        for i in range(n - 1):
            for k in range(sides):
                a, b = i * sides + k, i * sides + (k + 1) % sides
                c, e = a + sides, b + sides
                F += [[a, b, e], [a, e, c]]
        self.add(mat, V, F, np.zeros((len(V), 2)), group)


# =========================================================================================== 2-D helpers
def convex_hull(P):
    P = sorted(set(map(tuple, np.round(P, 4))))
    if len(P) < 3:
        return np.array(P)
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for p in P:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(P):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return np.array(lo[:-1] + hi[:-1])


def min_rect(P):
    """minimum-area oriented rectangle: centre, half sizes (a >= b), angle of the long axis"""
    H = convex_hull(P)
    best = None
    for i in range(len(H)):
        e = H[(i + 1) % len(H)] - H[i]
        th = math.atan2(e[1], e[0])
        c, s = math.cos(th), math.sin(th)
        R = np.array([[c, s], [-s, c]])
        Q = H @ R.T
        lo, hi = Q.min(0), Q.max(0)
        area = (hi[0] - lo[0]) * (hi[1] - lo[1])
        if best is None or area < best[0]:
            mid = (lo + hi) / 2
            centre = mid @ R
            best = (area, centre, (hi - lo) / 2, th)
    area, centre, half, th = best
    if half[1] > half[0]:
        half = half[::-1]
        th += math.pi / 2
    return centre, float(half[0]), float(half[1]), th


def rect_parts(P, tol_deg=12.0):
    """an L-, T-, U-shaped (right-angled) footprint as rectangles, so every wing gets its own walls and roof
    (one bounding-rectangle roof filled the courtyard, or reached over the street in the corner and the whole
    block was dropped: the L-shaped blocks behind the OMV). -> [rectangle (4, 2)] or [] (not right-angled)"""
    P = np.asarray(P, float)
    if len(P) > 2 and np.hypot(*(P[0] - P[-1])) < 1e-6:
        P = P[:-1]
    if len(P) < 5 or len(P) > 24:
        return []
    # the frame of the walls: their length-weighted direction (mod 90 deg), not the bounding rectangle's (a
    # zig-zag block's smallest rectangle lies across its walls)
    E0 = np.roll(P, -1, axis=0) - P
    L0 = np.hypot(E0[:, 0], E0[:, 1])
    a4 = 4.0 * np.arctan2(E0[:, 1], E0[:, 0])
    th = math.atan2(float((L0 * np.sin(a4)).sum()), float((L0 * np.cos(a4)).sum())) / 4.0
    c = P.mean(0)
    ct, st = math.cos(th), math.sin(th)
    R = np.array([[ct, st], [-st, ct]])
    Q = (P - c) @ R.T                                      # in the walls' frame
    E = np.roll(Q, -1, axis=0) - Q
    ang = np.degrees(np.arctan2(E[:, 1], E[:, 0])) % 90.0
    if (np.minimum(ang, 90.0 - ang) > tol_deg).any():
        return []
    xs = np.unique(np.round(Q[:, 0] / 0.5) * 0.5)
    ys = np.unique(np.round(Q[:, 1] / 0.5) * 0.5)
    # merge grid lines closer than 1.5 m
    def merge(v):
        out = [v[0]]
        for t in v[1:]:
            if t - out[-1] < 1.5:
                out[-1] = (out[-1] + t) / 2
            else:
                out.append(t)
        return np.array(out)
    xs, ys = merge(xs), merge(ys)
    if len(xs) < 2 or len(ys) < 2 or len(xs) * len(ys) > 200:
        return []
    import matplotlib.path as mpath
    poly = mpath.Path(Q)
    inside = np.zeros((len(xs) - 1, len(ys) - 1), bool)
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            inside[i, j] = poly.contains_point(((xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2))
    if inside.all() or not inside.any():
        return []
    rects, used = [], np.zeros_like(inside)
    for j in range(inside.shape[1]):                       # greedy: widest run in x, then grow in y
        i = 0
        while i < inside.shape[0]:
            if not inside[i, j] or used[i, j]:
                i += 1
                continue
            i2 = i
            while i2 + 1 < inside.shape[0] and inside[i2 + 1, j] and not used[i2 + 1, j]:
                i2 += 1
            j2 = j
            while j2 + 1 < inside.shape[1] and inside[i:i2 + 1, j2 + 1].all() and not used[i:i2 + 1, j2 + 1].any():
                j2 += 1
            used[i:i2 + 1, j:j2 + 1] = True
            x0, x1, y0, y1 = xs[i], xs[i2 + 1], ys[j], ys[j2 + 1]
            if (x1 - x0) > 2.0 and (y1 - y0) > 2.0:
                rects.append(np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]]) @ R + c)
            i = i2 + 1
    return rects if len(rects) >= 2 else []


def poly_area(P):
    x, y = P[:, 0], P[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def points_in_poly(px, py, P):
    """vectorised even-odd test of many points against one polygon"""
    inside = np.zeros(len(px), bool)
    x0, y0 = P[:, 0], P[:, 1]
    x1, y1 = np.roll(x0, -1), np.roll(y0, -1)
    for a, b, c, d in zip(x0, y0, x1, y1):
        cond = ((b > py) != (d > py)) & (px < (c - a) * (py - b) / (d - b + 1e-12) + a)
        inside ^= cond
    return inside


def point_in_poly(x, y, P):
    return bool(points_in_poly(np.array([float(x)]), np.array([float(y)]), np.asarray(P, float))[0])


def _seg_dist(P, x, y):
    """distance from (x, y) to the outline P (closed)"""
    A = np.asarray(P, float)
    B = np.roll(A, -1, axis=0)
    d = B - A
    L2 = np.maximum((d * d).sum(1), 1e-12)
    t = np.clip(((x - A[:, 0]) * d[:, 0] + (y - A[:, 1]) * d[:, 1]) / L2, 0, 1)
    return float(np.min(np.hypot(A[:, 0] + t * d[:, 0] - x, A[:, 1] + t * d[:, 1] - y)))


# =========================================================================================== the builder
class DetailBuilder:
    def __init__(self, ctx):
        self.c = ctx
        self.g = Geo()
        self.rng = np.random.default_rng(1234)
        self.extra_trees = []
        self.notes = {}
        x, y = ctx["x"], ctx["y"]
        self.cx, self.cy, self.cz = x, y, ctx["z"]
        self.tx, self.ty, self.nx, self.ny = ctx["tx"], ctx["ty"], ctx["nx"], ctx["ny"]
        self.hw = ctx["hw"]
        self.kd = ctx["kd"]                    # KD tree over the centre line (mathutils-like .find)
        self.stretch = ctx["stretch_mask"]     # bool per centre-line sample: inside the detailed stretch
        self.N = len(x)
        self.pole_xy = []
        self.sign_offset = self.hw + 1.6          # signs stand on the shoulder, in front of the ditch (Street View)
        self.hwv = ctx.get("hwv")                 # per-sample half width of the carriageway (narrower roads)
        self.mly = {}                             # Mapillary detections by kind -> centre-line sample indices
        self.house_colors = ctx.get("house_colors") or {}   # OSM way id -> wall / roof palette index (Mapillary photos)
        self.S = ctx.get("streets") if ctx.get("streets") and ctx["streets"].get("ways") else None
        self.sidx = None
        if self.S is not None:
            import streets as ST
            self.sidx = ST.Index(self.S)

    def road_dist(self, px, py):
        """distance to the nearest road EDGE (loop or open-world street) + the loop half width, i.e. comparable
        with the old loop-centre distance thresholds"""
        i, d = self.nearest(px, py)
        d = d - self.hw_at(i) + self.hw
        if self.sidx is not None:
            d = min(d, self.sidx.edge_dist(px, py) + self.hw)
        return d

    def wall_seen(self, p0, p1, d):
        """does a road run within some 40 m in front of this wall (d: along it, the outside on its right)"""
        m, n = (np.asarray(p0, float) + np.asarray(p1, float)) / 2, np.array([d[1], -d[0]], float)
        for q, r in ((8.0, 7.0), (20.0, 10.0), (34.0, 10.0)):
            for s in (-0.6, 0.0, 0.6):
                p = m + n * q + np.asarray(d, float) * s * q
                if self.road_dist(float(p[0]), float(p[1])) - self.hw < r:
                    return True
        return False

    def road_frame(self, px, py):
        """(cx, cy, tx, ty, nx, ny, hw) of the nearest road: the loop or a side street"""
        i, d = self.nearest(px, py)
        best = (d - self.hw_at(i), (self.cx[i], self.cy[i], self.tx[i], self.ty[i], self.nx[i], self.ny[i], self.hw))
        if self.sidx is not None:
            k, ds = self.sidx.query(px, py, 2)
            if k is not None and ds - self.S["shw"][k] < best[0]:
                S = self.S
                k0, k1 = max(k - 1, 0), min(k + 1, len(S["sx"]) - 1)
                if S["swid"][k0] != S["swid"][k]:
                    k0 = k
                if S["swid"][k1] != S["swid"][k]:
                    k1 = k
                tx, ty = S["sx"][k1] - S["sx"][k0], S["sy"][k1] - S["sy"][k0]
                L = math.hypot(tx, ty) or 1.0
                tx, ty = tx / L, ty / L
                best = (ds - S["shw"][k], (S["sx"][k], S["sy"][k], tx, ty, -ty, tx, float(S["shw"][k])))
        return best[1]

    def off_asphalt(self, px, py, clear=0.9):
        """a post / sign foot that would stand on a road surface (the loop or any street, also where a street
        joins the loop): moved straight out of it, `clear` m past its edge (the driver, v79: signs on the asphalt)"""
        for _ in range(3):
            if self.road_dist(px, py) - self.hw >= clear - 0.05:
                break
            cx, cy, tx, ty, nx, ny, hw = self.road_frame(px, py)
            s = (px - cx) * nx + (py - cy) * ny
            u = (px - cx) * tx + (py - cy) * ty
            sg = 1.0 if s >= 0 else -1.0
            px, py = cx + tx * u + nx * sg * (hw + clear), cy + ty * u + ny * sg * (hw + clear)
        # v101 (the driver: lamps and poles on the road at Ajka's junctions): the street strips do not know the
        # junctions' widened corners, turn lanes and pads - the network's own field does (< 0 on its asphalt)
        if self.S is not None and self.S.get("net"):
            import roadnet as RN_
            e = 0.6
            for _ in range(5):
                f = float(RN_.field_at(self.S, np.array([[px, py]]))[0])
                if f >= clear - 0.05:
                    break
                F = RN_.field_at(self.S, np.array([[px + e, py], [px - e, py], [px, py + e], [px, py - e]]))
                gx, gy = (F[0] - F[1]) / (2 * e), (F[2] - F[3]) / (2 * e)
                gn = math.hypot(gx, gy)
                if gn < 1e-3:
                    break
                mv = min((clear - f) / max(gn, 0.5) + 0.1, 15.0)
                px, py = px + gx / gn * mv, py + gy / gn * mv
                self.notes["posts_off_junction_asphalt"] = self.notes.get("posts_off_junction_asphalt", 0) + (1 if _ == 0 else 0)
        zd = self.on_a_deck(px, py, 0.85 + 0.3)                    # v101: at a deck's end the bank is as high as the deck
        if zd is not None and self.ground(px, py) > zd - 4.0:
            D = self._decks()
            k = int(np.argmin(np.hypot(D[:, 0] - px, D[:, 1] - py) - D[:, 3]))
            sg = 1.0 if (px - D[k, 0]) * D[k, 4] + (py - D[k, 1]) * D[k, 5] >= 0 else -1.0
            m = D[k, 3] + 0.85 + clear
            px, py = float(D[k, 0] + D[k, 4] * sg * m), float(D[k, 1] + D[k, 5] * sg * m)
        return px, py

    # ------------------------------------------------------------ queries
    def nearest(self, px, py):
        _, i, d = self.kd.find((px, py, 0.0))
        return i, d

    def ground(self, px, py):
        return float(self.c["ground"](px, py))

    def hw_at(self, i):
        return float(self.hwv[i % self.N]) if self.hwv is not None else self.hw

    def mly_near(self, kind, i, dist_m):
        """is a Mapillary detection of this kind within dist_m (along the road) of sample i?"""
        a = self.mly.get(kind)
        if a is None or not len(a):
            return False
        d = np.abs(a - i)
        return bool((np.minimum(d, self.N - d) * self.c["step"]).min() < dist_m)

    def side_of_road(self, i, px, py):
        return 1.0 if (px - self.cx[i]) * self.nx[i] + (py - self.cy[i]) * self.ny[i] >= 0 else -1.0

    # ------------------------------------------------------------ houses
    def kerb_net(self):
        """v102: ask the one-piece road network's outline (its rounded corners are wider than the streets' own widths) for house fronts"""
        import mainroads as MRk_
        return MRk_.on() and self.S is not None and self.S.get("net") is not None

    def _margin(self, Q, mg):
        """smallest (distance to the road - (hw + mg)) over the outline Q, sampled every 1 m, and its point"""
        best, bp = 1e9, None
        if self.kerb_net():
            import roadnet as NETm_
            A_ = np.vstack([Q[k_] + (Q[(k_ + 1) % len(Q)] - Q[k_]) * np.linspace(0, 1, max(2, int(np.hypot(*(Q[(k_ + 1) % len(Q)] - Q[k_])))))[:, None] for k_ in range(len(Q))])
            f_ = np.asarray(NETm_.field_at(self.S, A_)) - mg
            best, bp = float(f_.min()), A_[int(f_.argmin())]
        n = len(Q)
        for k_ in range(n):
            a_, b_ = Q[k_], Q[(k_ + 1) % n]
            L_ = float(np.hypot(*(b_ - a_)))
            for f_ in np.arange(0.0, max(L_, 1e-6), 1.0) / max(L_, 1e-6):
                q_ = a_ + (b_ - a_) * f_
                m_ = self.road_dist(float(q_[0]), float(q_[1])) - (self.hw + mg)
                if m_ < best:
                    best, bp = m_, q_
        return best, bp

    def _own_idx(self, P):
        """the indexed outlines that are this building itself (same corners)"""
        c = np.asarray(P, float).mean(0)
        out = set()
        for k in getattr(self, "_bld_grid", {}).get((int(c[0] // 25), int(c[1] // 25)), ()):
            Q = self._bld_polys[k]
            if len(Q) == len(P) and np.allclose(Q.mean(0), c, atol=0.05):
                out.add(k)
        return out

    def _index_buildings(self, polys):
        """v101: every building outline in a 25 m grid (in_building / overlaps_building)"""
        self._bld_polys = polys
        self._bld_grid = {}
        for k, P in enumerate(polys):
            lo, hi = P.min(0), P.max(0)
            for gx in range(int(lo[0] // 25), int(hi[0] // 25) + 1):
                for gy in range(int(lo[1] // 25), int(hi[1] // 25) + 1):
                    self._bld_grid.setdefault((gx, gy), []).append(k)

    def in_building(self, x, y, margin=0.5, skip=None):
        """index of a building whose outline (grown by `margin`) holds (x, y), or None"""
        for k in getattr(self, "_bld_grid", {}).get((int(x // 25), int(y // 25)), ()):
            if k == skip:
                continue
            P = self._bld_polys[k]
            lo, hi = P.min(0) - margin, P.max(0) + margin
            if not (lo[0] < x < hi[0] and lo[1] < y < hi[1]):
                continue
            if point_in_poly(x, y, P) or (margin > 0 and _seg_dist(P, x, y) < margin):
                return k
        return None

    def out_of_buildings(self, x, y, margin=0.5, reach=3.0):
        """a post / sign / lamp foot inside a building: moved to the nearest free point within `reach` m, else None"""
        if self.in_building(x, y, margin) is None:
            return x, y
        for r in np.arange(0.5, reach + 0.01, 0.5):
            for a in np.linspace(0, 2 * math.pi, 16, endpoint=False):
                q = (x + r * math.cos(a), y + r * math.sin(a))
                if self.in_building(q[0], q[1], margin) is None and self.road_dist(q[0], q[1]) - self.hw >= 0.6:
                    return q
        return None

    def overlaps_building(self, Q, own=None, area=2.0):
        """does outline Q cover more than `area` m2 of another building (own: the outlines it may cover)?"""
        lo, hi = Q.min(0), Q.max(0)
        xs = np.arange(lo[0] + 0.5, hi[0], 1.0)
        ys = np.arange(lo[1] + 0.5, hi[1], 1.0)
        n = 0
        for x in xs:
            for y in ys:
                if point_in_poly(x, y, Q):
                    k = self.in_building(x, y, 0.0)
                    if k is not None and (own is None or k not in own):
                        n += 1
                        if n > area:
                            return True
        return False

    def _trim_rect(self, rc, ra, rb, rt, min_area):
        """v101b: a house's rectangle (centre rc, half sides ra, rb, angle rt) with the side(s) over a street moved back,
        0.5 m at a time, until no point of it is within 0.2 m of a carriageway; None if less than min_area is left"""
        ct, st = math.cos(rt), math.sin(rt)
        lo, hi = np.array([-ra, -rb]), np.array([ra, rb])
        for _ in range(60):
            if (hi[0] - lo[0]) * (hi[1] - lo[1]) < min_area or (hi - lo).min() < 3.0:
                return None
            bad = []
            if self.kerb_net():
                import roadnet as NETt_
                G_ = np.array([(u, v) for u in np.linspace(lo[0], hi[0], 13) for v in np.linspace(lo[1], hi[1], 9)])
                f_ = np.asarray(NETt_.field_at(self.S, np.c_[rc[0] + G_[:, 0] * ct - G_[:, 1] * st, rc[1] + G_[:, 0] * st + G_[:, 1] * ct]))
                bad = [tuple(q) for q in G_[f_ < 0.25]]
            for u in np.linspace(lo[0], hi[0], 11):
                for v in np.linspace(lo[1], hi[1], 7):
                    if self.road_dist(float(rc[0] + u * ct - v * st), float(rc[1] + u * st + v * ct)) < self.hw + 0.2:
                        bad.append((u, v))
            if not bad:
                C = [(lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1])]
                return np.array([(rc[0] + u * ct - v * st, rc[1] + u * st + v * ct) for u, v in C])
            m = np.mean(bad, 0)
            c, h = (lo + hi) / 2, (hi - lo) / 2
            k = int(np.argmax(np.abs(m - c) / h))          # the side the street lies over
            if m[k] > c[k]:
                hi[k] -= 0.5
            else:
                lo[k] += 0.5
        return None

    def _push_off(self, P, mg):
        """a building that stands on a street: first pushed away from it (up to 6 m), then shrunk to 88 / 75 % about its
        centre and pushed again; None if it still touches a carriageway"""
        P = np.asarray(P, float)
        cen = P.mean(0)
        for scale in (1.0, 0.88, 0.75):
            Q = cen + (P - cen) * scale
            moved = 0.0
            for _ in range(5):
                m_, bp = self._margin(Q, mg)
                if m_ >= 0.3:
                    return Q
                cx, cy = self.road_frame(float(bp[0]), float(bp[1]))[:2]
                v = np.array([bp[0] - cx, bp[1] - cy])
                nv = float(np.hypot(*v))
                if nv < 1e-6:
                    v, nv = Q.mean(0) - bp, 1.0
                    nv = float(np.hypot(*v)) or 1.0
                step = min(-m_ + 0.5, 6.0 - moved)
                if step <= 0.05:
                    break
                Q = Q + v / nv * step
                moved += step
        return None

    def houses(self, buildings):
        n_house = n_church = 0
        self._fence_houses = []
        cen_all = np.array([np.asarray(b["poly"]).mean(0) for b in buildings]) if buildings else np.zeros((0, 2))
        self._bld_cen = cen_all
        exp_ = []
        n_split_ = 0
        for b in buildings:                                  # right-angled L / T / U blocks: one piece per wing
            P0_ = np.asarray(b["poly"], float)
            tg0_ = b.get("tags", {})
            parts_ = []
            if len(P0_) >= 5 and tg0_.get("building") not in ("roof", "church", "chapel") and                     tg0_.get("amenity") != "place_of_worship" and not tg0_.get("bakony:place") and                     not tg0_.get("brand") and not tg0_.get("shop") and not tg0_.get("historic") and                     not __import__("ajka_landmarks").handles(b.get("id")) and not __import__("landmarks_v100").handles(b.get("id")) and not __import__("landmarks_bakony").handles(b.get("id")):
                a0_ = abs(poly_area(P0_))
                c0_, ra0_, rb0_, _ = min_rect(P0_)
                if a0_ > 60.0 and a0_ < 0.85 * 4 * ra0_ * rb0_:
                    parts_ = rect_parts(P0_)
            if parts_:
                n_split_ += 1
                tw_ = dict(tg0_)
                tw_["_wing_of"] = str(b.get("id"))             # (v101: the wings share height, colours, roof)
                for q_ in parts_:
                    exp_.append(dict(b, poly=q_, tags=tw_, wing=True))
            else:
                exp_.append(b)
        if n_split_:
            self.notes["blocks_split_in_wings"] = n_split_
        buildings = exp_
        self._index_buildings([np.asarray(b["poly"], float) for b in buildings if len(b["poly"]) >= 3])
        for b in buildings:
            P = b["poly"]
            if len(P) < 3:
                continue
            if poly_area(P) < 0:
                P = P[::-1]
            area = poly_area(P)
            if area < 6.0:
                continue
            tags = b["tags"]
            kind = tags.get("building", "yes")
            import places as PL_
            import ajka_landmarks as AL_
            import landmarks_v100 as LV_
            tags = AL_.tags(b.get("id"), tags)
            b["tags"] = tags                             # (read again further down)
            if AL_.handles(b.get("id")):                 # Ajka's landmarks as they stand (ajka_landmarks.py)
                try:
                    self.g.far = True
                    ok_ = AL_.build_building(self, b.get("id"), P, tags)
                    self.g.far = False
                    if ok_:
                        n_house += 1
                        continue
                except Exception as e_:  # noqa
                    import traceback
                    self.g.far = False
                    print("[track] landmark %s failed: %s" % (b.get("id"), e_))
                    traceback.print_exc()
            import landmarks_bakony as LB_
            if LB_.handles(b.get("id")):
                LV_ = LB_                                # Nagyvazsony's keep, Herend's Porcelanium: built the same way
            if LV_.handles(b.get("id")):                 # Papa's mansion, Veszprem's castle (landmarks_v100.py)
                try:
                    self.g.far = True
                    ok_ = LV_.build_building(self, b.get("id"), P, tags)
                    if ok_:
                        n_house += 1
                        continue
                except Exception as e_:  # noqa
                    import traceback
                    print("[track] landmark %s failed: %s" % (b.get("id"), e_))
                    traceback.print_exc()
                finally:
                    self.g.far = False
            if PL_.custom(tags):                         # Szent Istvan u. 59, Kele u. 15 / 15A (places.py)
                if PL_.build_building(self, PL_.custom(tags), P):
                    n_house += 1
                continue
            import works as WK
            if len(P) >= 4:
                rc_, ra_, rb_, _ = min_rect(P)
                try:
                    layer_ = int(float(tags.get("layer", 0)))
                except Exception:  # noqa
                    layer_ = 0
                if layer_ >= 1 and kind in ("industrial", "bridge", "yes") and ra_ > 4.0 * rb_ and ra_ > 12.0:
                    WK.gallery(self, P)                  # a conveyor bridge over the road (it stood across Bartok Bela utca as a hall)
                    n_house += 1
                    continue
                if kind == "roof" and self.S is not None and area > 12.0:
                    WK.open_roof(self, P)
                    n_house += 1
                    continue
            dmin = min(self.road_dist(px, py) for px, py in P)
            # the walls between the corners may cross a street (long buildings, bends): test every 1 m, whatever the corners
            # say (a 370 m long hall with both ends 150 m away stood right across a street)
            # (eaves reach 0.5 m out; the outlines traced from aerial pictures are good to a metre)
            mg_ = 1.3 if tags.get("source") == "microsoft" else 0.4
            if PL_.keep(tags):
                mg_ = -0.6                                # its street is put where it is (places.patch)
            is_church = kind in ("church", "chapel") or tags.get("amenity") == "place_of_worship"
            if is_church:
                mg_ = -0.6                                # v98: a church stays where it stands, the street goes round it
            hit = dmin < self.hw + mg_
            if not hit and self.kerb_net():
                import roadnet as NETh_
                A_ = np.vstack([P[k_] + (P[(k_ + 1) % len(P)] - P[k_]) * np.linspace(0, 1, max(2, int(np.hypot(*(P[(k_ + 1) % len(P)] - P[k_])) / 0.7)))[:, None] for k_ in range(len(P))])
                hit = float(np.asarray(NETh_.field_at(self.S, A_)).min()) < mg_
            for k_ in range(len(P)):
                if hit:
                    break
                a_, b_ = P[k_], P[(k_ + 1) % len(P)]
                L_ = float(np.hypot(*(b_ - a_)))
                if min(self.road_dist(float(a_[0]), float(a_[1])), self.road_dist(float(b_[0]), float(b_[1]))) > self.hw + 25.0 + 0.5 * L_:
                    continue
                st_ = 1.0 if L_ < 60.0 else 2.0
                for f_ in np.arange(0.5, L_, st_) / max(L_, 1e-6):
                    q_ = a_ + (b_ - a_) * f_
                    rd_ = self.road_dist(float(q_[0]), float(q_[1]))
                    dmin = min(dmin, rd_)
                    if rd_ < self.hw + mg_:
                        hit = True
                        break
            if hit:
                pieces = []
                fc_ = False
                if area > 160.0 and self.S is not None and self.S.get("net") is not None:
                    pieces = [q_ for q_ in WK.clip_off_roads(self, P) if poly_area(q_) > 0.35 * area or poly_area(q_) > 250.0]
                if not pieces:
                    Q95_ = self._push_off(P, mg_)             # v95: shrunk / pushed off the carriageway instead of dropped
                    if Q95_ is not None and (b.get("wing") or self.overlaps_building(Q95_, own=self._own_idx(P))):
                        Q95_ = None                           # v101: not into the neighbour (nor a wing out of its block)
                        self.notes["pushed_into_neighbour"] = self.notes.get("pushed_into_neighbour", 0) + 1
                    if Q95_ is not None:
                        pieces = [Q95_]
                        self.notes["buildings_pushed_off"] = self.notes.get("buildings_pushed_off", 0) + 1
                if not pieces and self.S is not None and self.S.get("net") is not None:
                    # v101b: not dropped (real OSM houses went missing in Veszprem's centre, box city1: 189 pushed into
                    # the neighbour + 204 on streets - section-builder): the part off the carriageway stays where OSM
                    # has it (its front clipped at the street; a wing within its own outline), if that is most of it
                    try:
                        pieces = [q_ for q_ in WK.clip_off_roads(self, P, margin=0.3) if poly_area(q_) > 0.45 * area]
                    except Exception:  # noqa
                        pieces = []
                    if pieces:
                        self.notes["buildings_front_clipped"] = self.notes.get("buildings_front_clipped", 0) + 1
                        fc_ = True
                if not pieces:
                    self.notes["buildings_on_streets_skipped"] = self.notes.get("buildings_on_streets_skipped", 0) + 1
                    continue
                self.notes["buildings_clipped"] = self.notes.get("buildings_clipped", 0) + 1
                for q_ in pieces:                        # the part of it beside the street
                    rc_, ra_, rb_, rt_ = min_rect(q_)
                    ct_, st2_ = math.cos(rt_), math.sin(rt_)
                    # (its roof is the piece's bounding rectangle: not where that reaches over the street)
                    over_ = False
                    if self.kerb_net():
                        import roadnet as NETr_
                        over_ = float(np.asarray(NETr_.field_at(self.S, np.array([(rc_[0] + u_ * ra_ * ct_ - v_ * rb_ * st2_, rc_[1] + u_ * ra_ * st2_ + v_ * rb_ * ct_)
                                                                                  for u_ in np.linspace(-1, 1, 13) for v_ in np.linspace(-1, 1, 9)]))).min()) < 0.25
                    if over_ or min(self.road_dist(float(rc_[0] + u_ * ra_ * ct_ - v_ * rb_ * st2_), float(rc_[1] + u_ * ra_ * st2_ + v_ * rb_ * ct_))
                           for u_ in np.linspace(-1, 1, 13) for v_ in np.linspace(-1, 1, 9)) < self.hw + 0.2:
                        tr_ = self._trim_rect(rc_, ra_, rb_, rt_, 0.45 * area) if fc_ else None
                        if tr_ is None:
                            self.notes["roofs_over_streets_skipped"] = self.notes.get("roofs_over_streets_skipped", 0) + 1
                            continue
                        q_ = tr_                         # v101b: its rectangle, the street side trimmed back
                        self.notes["buildings_front_trimmed"] = self.notes.get("buildings_front_trimmed", 0) + 1
                    church = kind in ("church", "chapel") or tags.get("amenity") == "place_of_worship"
                    d_ = min(self.road_dist(px, py) for px, py in q_)
                    self.house(q_, poly_area(q_), tags, church, False, d_, b.get("id"))
                    n_house += 1
                continue
            tags = b["tags"]
            kind = tags.get("building", "yes")
            # the roof of an L-shaped house is its bounding rectangle: not over a street lying in the L's corner
            rc_, ra_, rb_, rt_ = min_rect(P)
            if dmin < self.hw + 14.0 and area < 0.93 * 4 * ra_ * rb_ and area < 600.0 and not is_church:
                ct_, st2_ = math.cos(rt_), math.sin(rt_)
                over_ = min(self.road_dist(float(rc_[0] + u_ * ra_ * ct_ - v_ * rb_ * st2_), float(rc_[1] + u_ * ra_ * st2_ + v_ * rb_ * ct_))
                            for u_ in np.linspace(-1, 1, 11) for v_ in np.linspace(-1, 1, 9))
                if over_ < self.hw + 0.2:
                    self.notes["roofs_over_streets_skipped"] = self.notes.get("roofs_over_streets_skipped", 0) + 1
                    continue
            church = kind in ("church", "chapel") or tags.get("amenity") == "place_of_worship"
            import landmarks as LM
            if LM.special_building(self, P, area, tags, dmin):        # Tesco, abbey church, bus station...
                n_house += 1
                continue
            shed = (not church) and (kind in ("shed", "barn", "garage", "garages", "farm_auxiliary", "roof",
                                               "carport", "stable", "hut") or area < 35.0)
            self.house(P, area, tags, church, shed, dmin, b.get("id"))
            n_church += church
            n_house += 1
        self.notes["buildings"] = n_house
        try:
            import fences as FN                       # the street fences, plot by plot
            FN.plot_fences(self, self._fence_houses, [np.asarray(b["poly"], float) for b in buildings if len(b["poly"]) >= 3])
        except Exception as e:  # noqa
            import traceback
            print("[track] plot fences failed:", e)
            traceback.print_exc()
        self.notes["churches"] = n_church

    def _hall(self, P, area, tags, dmin, rng, floor, z_ground_lo, levels):
        """factory hall / warehouse (Ajka's works: the power station, the alumina plant): tall metal cladding, a band
        of high windows, roller doors on the side facing the street, flat roof. (Out of the detail they were plain
        white skyline boxes - in the open world a 'white wall' next to the service roads.)"""
        try:
            h = float(re.match(r"[\d.]+", str(tags.get("height", ""))).group(0))
        except Exception:
            h = levels * 4.5 if levels else float(np.clip(6.0 + math.sqrt(area) * 0.09, 7.0, 16.0))
        top = floor + h
        group = "phys" if dmin < 40.0 else "vis"
        clad = str(rng.choice(["det_clad_grey", "det_clad_blue", "det_clad_red"], p=[0.6, 0.25, 0.15]))
        n = len(P)
        import bld as BD
        A_ = BD.Acc()
        r2_ = np.random.default_rng(int(rng.integers(2 ** 31)))
        mids = (P + np.roll(P, -1, axis=0)) / 2
        front = int(np.argmin([self.road_dist(float(mx), float(my)) for mx, my in mids]))
        per = 0.0
        for i in range(n):
            p0, p1 = P[i], P[(i + 1) % n]
            L = float(np.hypot(*(p1 - p0)))
            if L < 0.05:
                continue
            zs = floor + 0.8
            self.g.quad("det_concrete", (p0[0], p0[1], z_ground_lo), (p1[0], p1[1], z_ground_lo), (p1[0], p1[1], zs),
                        (p0[0], p0[1], zs), uv=((per / 2.7, 0), ((per + L) / 2.7, 0), ((per + L) / 2.7, (zs - z_ground_lo) / 2.7),
                                                (per / 2.7, (zs - z_ground_lo) / 2.7)), group=group)
            self.g.quad(clad, (p0[0], p0[1], zs), (p1[0], p1[1], zs), (p1[0], p1[1], top), (p0[0], p0[1], top),
                        uv=((per / 4.0, 0), ((per + L) / 4.0, 0), ((per + L) / 4.0, (top - zs) / 4.0),
                            (per / 4.0, (top - zs) / 4.0)), group=group)
            per += L
            BD.hall_wall(A_, p0, (p1 - p0) / L, L, floor, top, i == front, dmin < 60.0, dmin < 250.0, r2_, clad, h)
            # (v92: bld.hall_wall does the windows, doors and flashings)
        # flat roof with a low parapet
        zt = top + 0.4
        for i in range(n):
            p0, p1 = P[i], P[(i + 1) % n]
            self.g.quad(clad, (p0[0], p0[1], top), (p1[0], p1[1], top), (p1[0], p1[1], zt), (p0[0], p0[1], zt),
                        uv=((0, 0), (1, 0), (1, 0.1), (0, 0.1)), group=group)
        if not BD.hall_roof(self, A_, P, top, clad, dmin < 60.0, dmin < 250.0, group):
            BD.flat_roof(self, A_, P, zt - 0.15, zt, "det_roof_grey", dmin < 60.0, dmin < 250.0, r2_)
        A_.flush(self.g)
        self.notes["industrial_halls"] = self.notes.get("industrial_halls", 0) + 1

    def _block_wall(self, p0, p1, L, d, floor, zs, top, wall_mat, accent, rail_mat, entrances, long_side, dmin, rng, gable=False):
        """one wall of a block of flats: storey joints, windows in 3 m panels, staircases (stripe, landing windows, door
        with a canopy), balconies; a gable end has only a stripe"""
        g = self.g
        out = np.array([d[1], -d[0]])
        n_fl = max(2, int(round((top - floor) / 2.9)))
        fh = (top - floor) / n_fl

        def wq(mat, t0, t1, z0, z1, o=0.03, uv=((0, 0), (1, 0), (1, 1), (0, 1))):
            a, b = p0 + d * t0 + out * o, p0 + d * t1 + out * o
            g.quad(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1), uv=uv)
        detail = dmin < 260.0
        import bld as BD
        fr_, win1 = BD.Fr(p0, d), str(rng.choice(["w_roll", "w_mod", "w_attic"]))

        def aq(cell, t0, t1, z0, z1, o=0.03, lit=False):
            fr_.q(self._acc, cell, t0, t1, z0, z1, o, "det_bldlit" if lit else "det_bld")
        if detail:
            for fl in range(1, n_fl):
                z = floor + fl * fh
                wq("det_concrete", 0.0, L, z - 0.02, z + 0.02, 0.012, ((0, 0), (L / 2.7, 0), (L / 2.7, 0.02), (0, 0.02)))
        if gable:
            if L > 5.0 and detail:
                w = min(2.2, L * 0.22)
                t = L * 0.5
                wq(accent, t - w / 2, t + w / 2, zs, top, 0.02, ((0, 0), (w / 1.4, 0), (w / 1.4, (top - zs) / 1.4), (0, (top - zs) / 1.4)))
            return
        m = max(1, int((L - 0.6) // 3.0))
        pan = L / m
        if dmin < 120.0:                                        # the upright joints of the panels
            for k in range(1, m):
                wq("det_concrete", k * pan - 0.02, k * pan + 0.02, zs, top, 0.011, ((0, 0), (0.02, 0), (0.02, (top - zs) / 2.7), (0, (top - zs) / 2.7)))
        for k in range(m):
            t = (k + 0.5) * pan
            stair = entrances and m >= 4 and k % 6 == 2
            balc = long_side and not stair and ((entrances and k % 6 in (1, 3)) or (not entrances and k % 4 in (1, 2))) and m >= 3
            if stair:
                if detail:
                    wq(accent, t - 1.25, t + 1.25, zs, top, 0.02,
                       ((0, 0), (2.5 / 1.4, 0), (2.5 / 1.4, (top - zs) / 1.4), (0, (top - zs) / 1.4)))
                aq("d_block", t - 0.9, t + 0.9, floor - 0.02, floor + 2.35, 0.05)
                if detail:
                    a, b = p0 + d * (t - 1.35), p0 + d * (t + 1.35)            # canopy slab, step
                    a2, b2 = a + out * 1.25, b + out * 1.25
                    z = floor + 2.5
                    g.quad("det_concrete", (a2[0], a2[1], z), (b2[0], b2[1], z), (b2[0], b2[1], z + 0.16), (a2[0], a2[1], z + 0.16))
                    g.quad("det_concrete", (a2[0], a2[1], z + 0.16), (b2[0], b2[1], z + 0.16), (b[0], b[1], z + 0.16), (a[0], a[1], z + 0.16))
                    g.quad("det_concrete", (a[0], a[1], z), (b[0], b[1], z), (b2[0], b2[1], z), (a2[0], a2[1], z))
                    g.box("det_concrete", tuple(p0 + d * t + out * 0.7) + (floor - 0.75,), (2.2, 1.3, 0.72),
                          yaw=math.atan2(d[1], d[0]), tile=2.7)
                for fl in range(1, n_fl):
                    z = floor + fl * fh - 0.25
                    aq("w_stair", t - 0.8, t + 0.8, z - 0.1, z + 1.35, 0.04, rng.random() < 0.5)
                continue
            for fl in range(n_fl):
                z = floor + fl * fh
                lit = rng.random() < 0.3
                if balc and fl >= 1:
                    aq("w_balc", t - 1.2, t + 1.2, z + 0.03, z + 2.25, 0.03, lit)     # balcony door, window beside it
                    hw, dp = min(1.45, pan / 2 - 0.05), 1.15
                    a, b = p0 + d * (t - hw), p0 + d * (t + hw)
                    a2, b2 = a + out * dp, b + out * dp
                    zb = z - 0.06
                    c = lambda q, zz: (q[0], q[1], zz)                             # noqa: E731
                    g.quad("det_concrete", c(a, zb - 0.14), c(b, zb - 0.14), c(b2, zb - 0.14), c(a2, zb - 0.14), double=True)
                    g.quad("det_concrete", c(a, zb), c(b, zb), c(b2, zb), c(a2, zb), double=True)
                    g.quad("det_concrete", c(a2, zb - 0.14), c(b2, zb - 0.14), c(b2, zb), c(a2, zb))
                    g.quad(rail_mat, c(a2, zb), c(b2, zb), c(b2, zb + 1.0), c(a2, zb + 1.0), uv=((0, 0), (2, 0), (2, 0.7), (0, 0.7)), double=True)
                    if detail:
                        g.quad(rail_mat, c(a, zb), c(a2, zb), c(a2, zb + 1.0), c(a, zb + 1.0), uv=((0, 0), (0.8, 0), (0.8, 0.7), (0, 0.7)), double=True)
                        g.quad(rail_mat, c(b, zb), c(b2, zb), c(b2, zb + 1.0), c(b, zb + 1.0), uv=((0, 0), (0.8, 0), (0.8, 0.7), (0, 0.7)), double=True)
                    continue
                w, h = (1.75, 1.45) if pan > 2.6 else (1.1, 1.35)
                aq("w_pan" if w > 1.5 else win1, t - w / 2, t + w / 2, z + 0.85, z + 0.85 + h, 0.03, lit)

    def house(self, P, area, tags, church, shed, dmin, bid=None):
        if tags.get("_wing_of"):                               # v101: one block, one look (no wing taller than its neighbour wing)
            rng = np.random.default_rng(int(__import__("zlib").crc32(tags["_wing_of"].encode())))
        else:
            rng = np.random.default_rng(abs(hash((round(P[0, 0], 1), round(P[0, 1], 1)))) % (2 ** 32))
        gz = np.array([self.ground(px, py) for px, py in P])
        cen = P.mean(0)
        gz_c = self.ground(*cen)
        z_ground_lo = min(gz.min(), gz_c) - 0.35
        # floor from the median ground, not the highest corner: on a slope the house sits into the hill on the
        # uphill side instead of standing on a 1-2 m concrete box on the downhill side (it looked like floating)
        floor = float(np.median(np.r_[gz, gz_c])) + (0.12 if shed else 0.28)
        try:
            levels = float(re.match(r"[\d.]+", tags.get("building:levels", "")).group(0))
        except Exception:
            levels = 0.0
        if not levels and not shed and not church and area > 120.0:
            # town centre (Zirc, Street View): 2-4 storey blocks, offices and flats when OSM has no level count
            i_n, d_n = self.nearest(*cen)
            twn = self.c.get("town")
            if twn is not None and twn[i_n] and d_n < 45.0:        # the main street itself, not the side streets
                levels = 2.0 if area < 260 else (3.0 if area < 600 else 4.0)
            if tags.get("building") == "apartments":
                # housing-estate blocks without a level count (Ajka: the 1960s-80s panel estates): four storeys,
                # the long / big ones five
                c_, a_, b_, _ = min_rect(P)
                levels = max(levels, 5.0 if (area > 700.0 or max(a_, b_) > 35.0) else 4.0)
            for (ccx, ccy, cr) in self.c.get("city_centres") or ():
                # the town centre (Ajka Belvaros): no single-storey houses among the 2-4 storey blocks
                if not levels and math.hypot(cen[0] - ccx, cen[1] - ccy) < cr and area > 220.0 and \
                        tags.get("building") in ("yes", "commercial", "retail", "office", "residential", "public"):
                    levels = 2.0 if area < 400 else (3.0 if area < 900 else 4.0)
        kind_b = tags.get("building", "yes")
        in_centre = any(math.hypot(cen[0] - ccx, cen[1] - ccy) < cr for (ccx, ccy, cr) in (self.c.get("city_centres") or ()))
        if not church and not shed and (kind_b in ("industrial", "warehouse", "manufacture", "hangar") or
                                         (kind_b == "yes" and area > 1500.0 and not in_centre)):
            return self._hall(P, area, tags, dmin, rng, floor, z_ground_lo, levels)
        if church:
            wall_h = 9.0
        elif shed:
            wall_h = 2.5 + rng.uniform(-0.2, 0.4) + (1.5 if area > 300 else 0.0)
        else:
            wall_h = (levels * 2.9 if levels else 2.9) + rng.uniform(-0.15, 0.25)
        top = floor + wall_h
        group = "phys" if dmin < 40.0 else "vis"

        wall_mat = "det_wall_" + rng.choice(["white", "beige", "yellow"], p=[0.5, 0.32, 0.18])
        if church:
            wall_mat = "det_wall_white"
        if shed and rng.random() < 0.35:
            wall_mat = "det_wood"
        roof_mat = "det_roof_" + rng.choice(["clay", "clay2", "grey"], p=[0.55, 0.27, 0.18])
        if shed and rng.random() < 0.5:
            roof_mat = "det_roof_iron"
        if church:
            roof_mat = "det_roof_grey"
        hc = self.house_colors.get(str(bid)) if bid is not None else None
        if not church and wall_mat != "det_wood":
            # the plaster colours of these villages (Street View / Mapillary photos): mostly white and cream, then
            # yellow, peach, beige, grey, a few stronger ones. 12 instead of 3, so streets are not uniform.
            wall_mat = "det_wall_c%d" % int(rng.choice(12, p=[.22, .20, .12, .05, .10, .04, .03, .02, .08, .10, .02, .02]))
        if hc and not church:
            if hc.get("wall", -1) >= 0 and wall_mat != "det_wood":
                wall_mat = "det_wall_c%d" % hc["wall"]            # the colour seen in the street photos
                self.notes["real_wall_colours"] = self.notes.get("real_wall_colours", 0) + 1
        # blocks of flats (Ajka's estates, Street View): pastel panels, a darker stripe at every staircase, stacked
        # balconies, entrances with a canopy, joints between the storeys, windowless gable ends
        block = not church and not shed and levels >= 3 and area > 150.0 and \
            (kind_b in ("apartments", "residential", "dormitory") or (kind_b == "yes" and area < 1400.0))
        accent, rail_mat = None, None
        if block:
            if not hc:
                wall_mat = "det_wall_c%d" % int(rng.choice([0, 1, 2, 4, 6, 7, 8, 9], p=[.16, .22, .16, .16, .08, .06, .06, .10]))
            accent = "det_wall_c%d" % int(rng.choice([3, 11, 10, 4, 8, 0], p=[.24, .20, .14, .16, .14, .12]))
            if accent == wall_mat:
                accent = "det_wall_c3"
            rail_mat = str(rng.choice(["det_wall_white", "det_concrete", "det_wood", accent], p=[.3, .25, .15, .3]))
            self.notes["blocks_of_flats"] = self.notes.get("blocks_of_flats", 0) + 1
        tile_w = TILE[wall_mat[4:]] * (0.5 if block else 1.0)
        import bld as BD                                   # v92: windows, doors, gutters, chimneys, roof furniture
        A_ = BD.Acc()
        r2_ = np.random.default_rng(int(rng.integers(2 ** 31)))
        sty_ = BD.style(r2_)
        near_, mid_ = dmin < 34.0, dmin < 90.0
        self._acc = A_

        # walls: concrete plinth up to floor + 0.3, plaster above
        n = len(P)
        per = 0.0
        door_edge = None
        if not shed and not church:
            mids = (P + np.roll(P, -1, axis=0)) / 2
            dd = [self.road_dist(mx, my) for mx, my in mids]
            door_edge = int(np.argmin(dd))
        elen = [float(np.hypot(*(P[(i_ + 1) % n] - P[i_]))) for i_ in range(n)]
        if block:
            # the entrances are on the long side nearer to the road
            longs_ = [i_ for i_ in range(n) if elen[i_] > 0.55 * max(elen)]
            door_edge = min(longs_, key=lambda i_: dd[i_])
        for i in range(n):
            p0, p1 = P[i], P[(i + 1) % n]
            L = float(np.hypot(*(p1 - p0)))
            if L < 0.05:
                continue
            zs = floor + (0.55 if not shed else 0.25)
            self.g.quad("det_socle" if not shed else "det_concrete", (p0[0], p0[1], z_ground_lo), (p1[0], p1[1], z_ground_lo), (p1[0], p1[1], zs),
                        (p0[0], p0[1], zs), uv=((per / 2.7, 0), ((per + L) / 2.7, 0), ((per + L) / 2.7, (zs - z_ground_lo) / 2.7),
                                                (per / 2.7, (zs - z_ground_lo) / 2.7)), group=group)
            self.g.quad(wall_mat, (p0[0], p0[1], zs), (p1[0], p1[1], zs), (p1[0], p1[1], top), (p0[0], p0[1], top),
                        uv=((per / tile_w, 0), ((per + L) / tile_w, 0), ((per + L) / tile_w, (top - zs) / tile_w),
                            (per / tile_w, (top - zs) / tile_w)), group=group)
            per += L
            if shed or L < 2.6:
                continue
            # openings: windows every ~2.8 m, the street-facing edge gets the door in the middle
            d = (p1 - p0) / L
            nrm = np.array([d[1], -d[0]]) * 0.03            # outward
            if block:
                # a gable end: a short wall with a real corner at both ends (a step in a long front is not one)
                pv, nx_ = P[i] - P[i - 1], P[(i + 2) % n] - p1
                cr = [abs(float(q[0] * d[1] - q[1] * d[0])) / max(float(np.hypot(*q)), 1e-9) for q in (pv, nx_)]
                gable = L < 14.0 and L < 0.55 * max(elen) and min(cr) > 0.7 and min(elen[i - 1], elen[(i + 1) % n]) > 1.2 * L
                self._block_wall(p0, p1, L, d, floor, zs, top, wall_mat, accent, rail_mat, i == door_edge,
                                 L > 0.55 * max(elen), dmin, rng, gable)
                BD.block_trim(A_, BD.Fr(p0, d), L, floor, top, dmin < 120.0, dmin < 400.0, gable)
                continue
            if church:
                BD.church_wall(A_, p0, d, L, floor, top, dmin < 150.0)
                continue
            n_fl = max(1, int(round((top - floor) / 2.9)))
            # v103: sills and lintels only on walls that face a road; a quarter of all house points were on walls nobody drives past
            see_ = near_ and (i == door_edge or self.wall_seen(p0, p1, d))
            self.notes["walls_seen" if see_ else "walls_plain"] = self.notes.get("walls_seen" if see_ else "walls_plain", 0) + 1
            BD.house_wall(A_, sty_, p0, d, L, floor, top, n_fl, i == door_edge, see_, mid_, r2_)

        # roof over the oriented rectangle
        c, a, b, th = min_rect(P)
        rect_area = 4 * a * b
        kind_ = tags.get("building", "yes")
        commercial = kind_ in ("industrial", "warehouse", "retail", "commercial", "supermarket", "apartments", "office") \
            or (levels >= 3 and area > 250.0)
        squarish_big = area > 450.0 and a / max(b, 0.1) < 1.6          # a hip roof here would be a huge pyramid
        if not church and ((area > 450.0 and commercial) or squarish_big or (area / rect_area < (0.88 if (block or levels >= 3 or kind_ in ("apartments", "commercial", "retail", "industrial")) else 0.72) and area > 120.0)):
            # big halls, farm complexes, L / U shapes: a flat roof over the real outline (a hip roof over the whole
            # bounding rectangle made orange "pyramids" bigger than the building)
            zt = top + (0.45 if block or area > 450.0 else 0.25)
            for i in range(n):                                   # parapet
                p0, p1 = P[i], P[(i + 1) % n]
                self.g.quad(wall_mat, (p0[0], p0[1], top), (p1[0], p1[1], top), (p1[0], p1[1], zt), (p0[0], p0[1], zt),
                            uv=((0, 0), (1, 0), (1, 0.1), (0, 0.1)), group=group)
            rm = "det_roof_grey" if rng.random() < 0.7 else "det_roof_iron"
            BD.flat_roof(self, A_, P, zt - 0.3 if zt - top > 0.3 else zt - 0.05, zt, rm, dmin < 60.0, dmin < 250.0, r2_, block)
            A_.flush(self.g)
            return
        # Bakonykoppany / Bakonybel (Street View 2024): mostly low hip roofs on the single-storey houses
        hip = (a / max(b, 0.1) < 1.3) or (area / rect_area < 0.78) or (not shed and not church and rng.random() < 0.65)
        if area > 300.0 and not church:
            hip = False                                  # long halls / barns (Lovagvolgy, farms): gable roofs
            roof_mat = "det_roof_grey" if rng.random() < 0.6 else "det_roof_clay2"
        pitch = math.radians(28 if shed else (45 if church else rng.uniform(30, 38)))
        kind_ = tags.get("building", "yes")
        if not church and (area > 250.0 or kind_ in ("industrial", "warehouse", "retail", "commercial", "supermarket",
                                                     "apartments", "school", "public", "office")):
            pitch = math.radians(rng.uniform(12, 20))                  # halls, shops, blocks: low roofs
        o = 0.35 if not shed else 0.2
        rise = b * math.tan(pitch)
        z_eave = top - o * math.tan(pitch)
        z_ridge = top + rise
        ct, st = math.cos(th), math.sin(th)

        def W(u, v, z):
            return (c[0] + u * ct - v * st, c[1] + u * st + v * ct, z)
        A, B = a + o, b + o
        if not church and roof_mat.startswith(("det_roof_clay", "det_roof_grey")):
            # orange and red-brown clay tiles dominate, some brown concrete tiles and grey slate / eternit
            roof_mat = "det_roof_c%d" % int(rng.choice(6, p=[.38, .20, .14, .16, .08, .04]))
        if hc and not church and hc.get("roof", -1) >= 0:
            roof_mat = "det_roof_c%d" % hc["roof"]
            self.notes["real_roof_colours"] = self.notes.get("real_roof_colours", 0) + 1
        tr = TILE[roof_mat[4:]]
        slope_len = math.hypot(B, z_ridge - z_eave)
        if not hip:
            for sgn in (1, -1):
                q = [W(-A, sgn * B, z_eave), W(A, sgn * B, z_eave), W(A, 0, z_ridge), W(-A, 0, z_ridge)]
                if sgn < 0:
                    q = [W(A, -B, z_eave), W(-A, -B, z_eave), W(-A, 0, z_ridge), W(A, 0, z_ridge)]
                uv = ((0, 0), (2 * A / tr, 0), (2 * A / tr, slope_len / tr), (0, slope_len / tr))
                self.g.quad(roof_mat, *q, uv=uv, double=True)
            for sgn in (1, -1):                              # gable walls
                p = [W(sgn * a, -sgn * b, top), W(sgn * a, sgn * b, top), W(sgn * a, 0, z_ridge)]
                self.g.tri(wall_mat, *p, uv=((0, 0), (2 * b / tile_w, 0), (b / tile_w, rise / tile_w)), group=group)
        else:
            r = max(a - b, 0.0)
            ridge = [W(-r, 0, z_ridge), W(r, 0, z_ridge)]
            corners = [W(-A, -B, z_eave), W(A, -B, z_eave), W(A, B, z_eave), W(-A, B, z_eave)]
            # long sides (trapezoids) and ends (triangles), counter-clockwise from outside
            self.g.quad(roof_mat, corners[0], corners[1], ridge[1], ridge[0],
                        uv=((0, 0), (2 * A / tr, 0), ((A + r) / tr, slope_len / tr), ((A - r) / tr, slope_len / tr)), double=True)
            self.g.quad(roof_mat, corners[2], corners[3], ridge[0], ridge[1],
                        uv=((0, 0), (2 * A / tr, 0), ((A + r) / tr, slope_len / tr), ((A - r) / tr, slope_len / tr)), double=True)
            end_len = math.hypot(A - r, z_ridge - z_eave)
            self.g.tri(roof_mat, corners[1], corners[2], ridge[1], uv=((0, 0), (2 * B / tr, 0), (B / tr, end_len / tr)))
            self.g.tri(roof_mat, corners[3], corners[0], ridge[0], uv=((0, 0), (2 * B / tr, 0), (B / tr, end_len / tr)))
            self.g.tri(roof_mat, corners[1], ridge[1], corners[2], uv=((0, 0), (B / tr, end_len / tr), (2 * B / tr, 0)))
            self.g.tri(roof_mat, corners[3], ridge[0], corners[0], uv=((0, 0), (B / tr, end_len / tr), (2 * B / tr, 0)))
            # the flat top inside the eaves would show from below on tall roofs; close it with the wall top
        if not church:
            ci_ = roof_mat[len("det_roof_c"):]
            rsw_ = "ridge%s" % ci_ if ci_.isdigit() and int(ci_) < 6 else {"det_roof_clay": "ridge0", "det_roof_clay2": "ridge1", "det_roof_iron": "steel"}.get(roof_mat, "ridge3")
            BD.roof(A_, sty_, W, a, b, o, hip, z_eave, z_ridge, top, pitch, rsw_, near_, mid_, r2_, shed,
                    area / rect_area > 0.9, floor - 0.3)
        if church:
            self.church_tower(W, a, b, top, floor, th)
        A_.flush(self.g)
        if not shed and not church and levels <= 2 and area < 400.0 and tags.get("building", "yes") in (
                "house", "residential", "yes", "detached", "semidetached_house", "farm", "bungalow", "terrace"):
            self._fence_houses.append((P, tags, levels))    # the plot fences come after all the houses (fences.py)

    def street_fence(self, P, cen, rng):
        """the street fence of a village plot (Street View, Bakonykoppany Petofi u.): a low concrete / stone base,
        posts and rails, running along the road from the street-side corner of the house across the yard"""
        rcx, rcy, tx, ty, nx, ny, rhw = self.road_frame(*cen)
        side = 1.0 if (cen[0] - rcx) * nx + (cen[1] - rcy) * ny >= 0 else -1.0
        # lateral distance and along-road extent of the footprint
        lat = (P[:, 0] - rcx) * nx + (P[:, 1] - rcy) * ny
        alo = (P[:, 0] - rcx) * tx + (P[:, 1] - rcy) * ty
        d_line = float(np.min(np.abs(lat)))
        if d_line < rhw + 2.5:
            return
        d_line = max(rhw + 3.0, d_line - rng.uniform(0.0, 1.2))
        # the yard is on the side of the house away from the neighbour: pick the longer free side at random
        go = 1.0 if rng.random() < 0.5 else -1.0
        a0 = float(alo.max() if go > 0 else alo.min())
        L = rng.uniform(7.0, 14.0)
        n_seg = max(2, int(L / 2.2))
        pts = []
        for k in range(n_seg + 1):
            t = a0 + go * L * k / n_seg
            px = rcx + tx * t + nx * side * d_line
            py = rcy + ty * t + ny * side * d_line
            pts.append((px, py, self.ground(px, py)))
        kind = rng.choice(["wood", "metal", "wall"], p=[0.5, 0.3, 0.2])
        yaw = math.atan2(ty, tx)
        gate_k = int(rng.integers(0, n_seg))
        for k in range(n_seg):
            (x0, y0, z0), (x1, y1, z1) = pts[k], pts[k + 1]
            mx, my, mz = (x0 + x1) / 2, (y0 + y1) / 2, min(z0, z1)
            seg = math.hypot(x1 - x0, y1 - y0)
            base_h = 0.35 if kind != "wall" else 1.5
            self.g.box("det_concrete", (mx, my, mz - 0.25), (seg, 0.22, base_h + 0.25), yaw=yaw, tile=1.0)
            if kind == "wall" or k == gate_k:
                continue
            top_z = mz + base_h
            mat = "det_wood" if kind == "wood" else "det_metal"
            for hz in (0.30, 0.75, 1.15):                          # rails: one double-sided strip each
                zr0, zr1 = top_z + hz - 0.04, top_z + hz + 0.04
                self.g.quad(mat, (x0, y0, zr0), (x1, y1, zr0), (x1, y1, zr1), (x0, y0, zr1),
                            uv=((0, 0), (seg, 0), (seg, 0.08), (0, 0.08)), double=True)
            self.g.box(mat, (x0, y0, top_z - 0.05), (0.10, 0.10, 1.35), yaw=yaw, tile=1.0)
        self.notes["street_fences"] = self.notes.get("street_fences", 0) + 1

    def church_tower(self, W, a, b, top, floor, th):
        side = min(5.0, 1.8 * b)
        # tower at the end of the nave that is closer to the road
        e1 = W(-(a - side / 2), 0, 0)
        e2 = W(a - side / 2, 0, 0)
        d1 = self.nearest(e1[0], e1[1])[1]
        d2 = self.nearest(e2[0], e2[1])[1]
        cxw, cyw, _ = e1 if d1 < d2 else e2
        h = 22.0
        self.g.box("det_wall_white", (cxw, cyw, floor - 0.3), (side, side, h + 0.3), yaw=th, tile=1.0, group="far")
        import bld as BD
        A2_ = BD.Acc()
        BD.church_tower(A2_, cxw, cyw, th, side, floor, h, np.random.default_rng(int(abs(cxw) * 7 + abs(cyw) * 13)))
        A2_.flush(self.g, "far")

    # ------------------------------------------------------------ villages (for signs, delineators, lamps)
    def village_runs(self, residential, places, building_polys):
        inside = np.zeros(self.N, bool)
        for P in residential:
            m = points_in_poly(self.cx, self.cy, P)
            inside |= m
        # at least 4 buildings within 60 m of the road counts as village, smoothed over 150 m
        if building_polys:
            C = np.array([np.asarray(P).mean(0) for P in building_polys])
            cnt = np.zeros(self.N)
            for a in range(0, self.N, 4000):
                bx, by = self.cx[a:a + 4000, None], self.cy[a:a + 4000, None]
                cnt[a:a + 4000] = ((bx - C[None, :, 0]) ** 2 + (by - C[None, :, 1]) ** 2 < 60.0 ** 2).sum(1)
            k = int(75.0 / self.c["step"])
            sm = np.convolve(np.r_[cnt[-k:], cnt, cnt[:k]], np.ones(2 * k + 1) / (2 * k + 1), mode="same")[k:-k]
            inside |= sm >= 4.0
        inside &= self.stretch
        self.inside_village = inside
        runs = []
        k = 0
        while k < self.N:
            if inside[k]:
                j = k
                while j + 1 < self.N and inside[j + 1]:
                    j += 1
                if (j - k) * self.c["step"] > 120:                     # ignore slivers
                    mid = (k + j) // 2
                    name = None
                    best = 1e18
                    for nm, (px, py) in places:
                        dd = math.hypot(px - self.cx[mid], py - self.cy[mid])
                        if dd < best:
                            best, name = dd, nm
                    runs.append((k, j, name))
                k = j + 1
            else:
                k += 1
        self.runs = runs
        return runs

    # ------------------------------------------------------------ signs
    def board(self, mat_front, mat_back, i, lateral, face, w, h, z_bottom, posts=2):
        """sign board at centre-line sample i, lateral offset, facing +t (face=1) or -t (face=-1)"""
        if self.on_deck(i):
            return
        lateral = lateral - math.copysign(self.hw - self.hw_at(i), lateral)     # follow the real road edge
        x0 = self.cx[i] + self.nx[i] * lateral
        y0 = self.cy[i] + self.ny[i] * lateral
        x0, y0 = self.off_asphalt(x0, y0)                     # (a side road's mouth: not on its asphalt)
        self.__dict__.setdefault("_boards", []).append((x0, y0, w, mat_front, face))
        zg = self.ground(x0, y0)
        zb = zg + z_bottom
        # board plane is perpendicular to the road; its front faces travel coming from direction `face`
        fx, fy = self.tx[i] * face, self.ty[i] * face          # front normal points towards approaching cars
        rx, ry = -fy, fx                                        # board's right-hand direction seen from the front
        hw_ = w / 2
        a = (x0 - rx * hw_ + fx * 0.02, y0 - ry * hw_ + fy * 0.02)
        b = (x0 + rx * hw_ + fx * 0.02, y0 + ry * hw_ + fy * 0.02)
        # front: counter-clockwise seen from the front (normal = +f)
        # (a is on the viewer's left, b on the right; winding a-b-b_top-a_top gives the normal +f, towards the viewer.
        #  The old b-a order made the normal point away: drivers saw the BACK face, mirrored - wrong sign, reversed text)
        self.g.quad(mat_front, (a[0], a[1], zb), (b[0], b[1], zb), (b[0], b[1], zb + h), (a[0], a[1], zb + h),
                    uv=((0, 0), (1, 0), (1, 1), (0, 1)))
        a2 = (x0 - rx * hw_ - fx * 0.02, y0 - ry * hw_ - fy * 0.02)
        b2 = (x0 + rx * hw_ - fx * 0.02, y0 + ry * hw_ - fy * 0.02)
        # back face: seen from behind, b2 is on the viewer's left
        self.g.quad(mat_back, (b2[0], b2[1], zb), (a2[0], a2[1], zb), (a2[0], a2[1], zb + h), (b2[0], b2[1], zb + h),
                    uv=((0, 0), (1, 0), (1, 1), (0, 1)))
        # edges
        self.g.quad("det_metal", (a[0], a[1], zb), (a2[0], a2[1], zb), (a2[0], a2[1], zb + h), (a[0], a[1], zb + h), double=True)
        self.g.quad("det_metal", (b2[0], b2[1], zb), (b[0], b[1], zb), (b[0], b[1], zb + h), (b2[0], b2[1], zb + h), double=True)
        for k in range(posts):
            t = 0.0 if posts == 1 else (-0.35 + 0.7 * k) * w
            px, py = x0 + rx * t - fx * 0.06, y0 + ry * t - fy * 0.06
            self.g.box("det_metal", (px, py, zg - 0.3), (0.07, 0.07, z_bottom + h + 0.35), yaw=math.atan2(fy, fx), uv_full=True)

    def on_deck(self, i):
        """v101: loop sample i lies on the loop's own bridge (nothing of the roadside stands there: it stood in the
        field under it)"""
        if getattr(self, "_deck_ix", None) is None:
            self._deck_ix = {int(k) for d in ((self.c.get("streets") or {}).get("loop_decks") or ()) for k in d["span"]}
        return int(i) in self._deck_ix

    def board_spot(self, mat, k, lateral, face, w):
        """v101: the loop sample nearest to k where a board does not stand in or right behind another one (the
        detections of several signs of one junction all land on the same few metres of verge: three boards on one
        post by Burger King); None if the same sign stands there already or there is no room within 24 m"""
        step = float(self.c["step"])
        old = self.__dict__.setdefault("_boards", [])
        chev = "chev" in mat

        def at(j):
            la = lateral - math.copysign(self.hw - self.hw_at(j), lateral)
            return self.off_asphalt(self.cx[j] + self.nx[j] * la, self.cy[j] + self.ny[j] * la)
        x, y = at(k)
        near = [b for b in old if abs(b[0] - x) < 60.0 and abs(b[1] - y) < 60.0]
        if not chev and any(b[3] == mat and b[4] == face and math.hypot(b[0] - x, b[1] - y) < 25.0 for b in near):
            return None
        for m in (0, -3, 3, -6, 6, -9, 9, -12, 12, -16, 16, -20, 20, -24, 24):
            j = (k + int(round(m / step))) % self.N
            if self.on_deck(j):
                continue
            x, y = at(j)
            if all(math.hypot(b[0] - x, b[1] - y) >= (3.0 if chev and "chev" in b[3] else 5.0 + 2.0 * max(b[2], w, 1.0) - 2.0)
                   for b in near):
                return j
        return None

    def village_signs(self):
        n = 0
        names = set()
        for k, j, name in self.runs:
            if not name:
                continue
            slug = DT.slugify(name)
            names.add(name)
            off = self.hw + 1.8
            # entering (our direction): right side, name towards incoming traffic; reverse = end sign
            # 2.3 m from the road edge (in front of the ditch / just behind a guardrail), not 8 m out in the field
            off = min(self.sign_offset, self.hw + 2.3)
            self.board("det_sign_" + slug, "det_signend_" + slug, k, -off, -1, 1.9, 0.72, 1.35)
            # leaving (our direction): left side, name towards traffic coming the other way
            self.board("det_sign_" + slug, "det_signend_" + slug, j, off, 1, 1.9, 0.72, 1.35)
            n += 2
        self.notes["village_signs"] = n
        self.sign_names = sorted(names)

    def bus_stops(self, stops, shelters):
        n = 0
        self._stops_done = []
        for px, py in stops:
            i, d = self.nearest(px, py)
            if d > 40:
                continue
            self._stops_done.append((px, py))
            side = self.side_of_road(i, px, py) if d > 1.0 else -1.0
            face = -1.0 if side < 0 else 1.0
            self.board("det_busstop", "det_signback", i, side * (self.hw + 1.6), face, 0.5, 0.5, 2.0, posts=1)
            n += 1
        ns = 0
        for px, py in shelters:
            i, d = self.nearest(px, py)
            if d > 30:
                continue
            side = self.side_of_road(i, px, py)
            lat = side * max(self.hw + 3.0, d)
            x0, y0 = self.cx[i] + self.nx[i] * lat, self.cy[i] + self.ny[i] * lat
            zg = self.ground(x0, y0)
            yaw = math.atan2(self.ty[i], self.tx[i])
            # back wall away from the road, two side walls, mono-pitch roof
            ox, oy = self.nx[i] * side, self.ny[i] * side
            back = (x0 + ox * 0.7, y0 + oy * 0.7)
            self.g.box("det_concrete", (x0, y0, zg - 0.2), (3.2, 1.6, 0.28), yaw=yaw, tile=2.7)
            self.g.box("det_wood", (back[0], back[1], zg + 0.08), (3.0, 0.1, 2.2), yaw=yaw, tile=1.0)
            for sgn in (-1, 1):
                sx_, sy_ = x0 + self.tx[i] * 1.45 * sgn, y0 + self.ty[i] * 1.45 * sgn
                self.g.box("det_wood", (sx_, sy_, zg + 0.08), (0.1, 1.5, 2.2), yaw=yaw, tile=1.0)
            self.g.box("det_roof_iron", (x0, y0, zg + 2.28), (3.4, 1.9, 0.08), yaw=yaw, tile=1.12)
            ns += 1
        self.notes["bus_stop_signs"] = n
        self.notes["shelters"] = ns

    def priority_signs(self, junctions):
        n = 0
        for i in junctions:
            for face, lat in ((-1.0, -(self.hw + 1.5)), (1.0, self.hw + 1.5)):
                k = (i + int(25.0 / self.c["step"]) * (1 if face < 0 else -1)) % self.N
                if not self.stretch[k] or self.mly_near("priority", k, 80.0):
                    continue
                import signplan as SP_
                if SP_.on():
                    import city as CTp_
                    la_ = math.copysign(self.sign_offset, lat)
                    CTp_.sign(self, np.array([self.cx[k] + self.nx[k] * la_, self.cy[k] + self.ny[k] * la_]), (self.tx[k] * face, self.ty[k] * face), ["det_priority"], h_top=2.5, size=0.6)
                    n += 1
                    continue
                self.board("det_priority", "det_signback", k, math.copysign(self.sign_offset, lat), face, 0.6, 0.6, 1.9, posts=1)
                n += 1
        self.notes["priority_signs"] = n

    # ------------------------------------------------------------ road side furniture
    def delineators(self, junction_idx):
        step = self.c["step"]
        every = int(50.0 / step)
        near_j = np.zeros(self.N, bool)
        for i in junction_idx:
            for o in range(-int(15 / step), int(15 / step) + 1):
                near_j[(i + o) % self.N] = True
        n = 0
        for i in range(0, self.N, every):
            if not self.stretch[i] or self.inside_village[i] or near_j[i] or self.on_deck(i):
                continue
            yaw = math.atan2(self.ty[i], self.tx[i])
            for side in (-1, 1):
                lat = side * (self.hw_at(i) + 0.8)
                px, py = self.cx[i] + self.nx[i] * lat, self.cy[i] + self.ny[i] * lat
                if self.over_road(px, py):                   # (v101: where a slip road or the other carriageway joins)
                    continue
                zg = min(self.ground(px, py), self.cz[i]) - 0.15
                self.g.box("det_delineator", (px, py, zg), (0.12, 0.1, 1.15), yaw=yaw, uv_full=True)
                n += 1
        self.notes["delineator_posts"] = n

    def castle(self, ring_xy, gate_xy=None, seed=3):
        """ruined castle on its rock (Csesznek): limestone curtain walls along the real outline with a ragged top,
        a tall keep at the highest corner, wall stumps between, and the gate house"""
        rng = np.random.default_rng(seed)
        P = np.asarray(ring_xy, float)
        if np.allclose(P[0], P[-1]):
            P = P[:-1]
        if poly_area(P) < 0:
            P = P[::-1]
        gz = np.array([self.ground(px, py) for px, py in P])
        n = len(P)
        per = 0.0
        for i in range(n):
            p0, p1 = P[i], P[(i + 1) % n]
            L = float(np.hypot(*(p1 - p0)))
            if L < 0.3:
                continue
            # split long walls so the broken top can vary
            k = max(1, int(L / 4.0))
            for j in range(k):
                a = p0 + (p1 - p0) * j / k
                b = p0 + (p1 - p0) * (j + 1) / k
                za = self.ground(*a) - 2.0
                zb = self.ground(*b) - 2.0
                h = rng.uniform(10.0, 19.0) if rng.random() > 0.2 else rng.uniform(3.0, 6.0)
                ta, tb = za + 2.0 + h, zb + 2.0 + h * rng.uniform(0.85, 1.1)
                l_ = float(np.hypot(*(b - a)))
                uv = ((per / 3.0, za / 3.0), ((per + l_) / 3.0, zb / 3.0), ((per + l_) / 3.0, tb / 3.0), (per / 3.0, ta / 3.0))
                self.g.quad("det_stone", (a[0], a[1], za), (b[0], b[1], zb), (b[0], b[1], tb), (a[0], a[1], ta),
                            uv=uv, double=True)
                # window openings in the tall palace walls
                if h > 9.0 and l_ > 2.5:
                    mid = (a + b) / 2
                    ang = math.atan2((b - a)[1], (b - a)[0])
                    for zz in (za + 2.0 + h * 0.45, za + 2.0 + h * 0.75):
                        self.g.box("det_wire", (mid[0], mid[1], zz), (0.9, 0.12, 1.6), yaw=ang, uv_full=True)
                # wall thickness: a top cap 1.6 m deep toward the inside
                d_ = (b - a) / max(l_, 1e-6)
                inn = np.array([-d_[1], d_[0]]) * 1.6
                self.g.quad("det_stone", (a[0], a[1], ta), (b[0], b[1], tb), (b[0] + inn[0], b[1] + inn[1], tb),
                            (a[0] + inn[0], a[1] + inn[1], ta), uv=((0, 0), (l_ / 3, 0), (l_ / 3, 0.5), (0, 0.5)), double=True)
                per += l_
        # the limestone crag under the walls: a ragged rock skirt from 2.5 m outside the walls down 10 m
        cen = P.mean(0)
        for i in range(n):
            p0, p1 = P[i], P[(i + 1) % n]
            o0 = p0 + (p0 - cen) / max(np.linalg.norm(p0 - cen), 1e-6) * rng.uniform(2.0, 4.0)
            o1 = p1 + (p1 - cen) / max(np.linalg.norm(p1 - cen), 1e-6) * rng.uniform(2.0, 4.0)
            z0a, z0b = self.ground(*p0) - 1.5, self.ground(*p1) - 1.5
            z1a, z1b = self.ground(*o0) - 9.0, self.ground(*o1) - 9.0
            L_ = float(np.hypot(*(p1 - p0)))
            self.g.quad("det_rock", (o0[0], o0[1], z1a), (o1[0], o1[1], z1b), (p1[0], p1[1], z0b), (p0[0], p0[1], z0a),
                        uv=((0, 0), (L_ / 4, 0), (L_ / 4, 2.2), (0, 2.2)), double=True)
        # the keep: on the highest ground of the outline, a tall square tower
        k = int(np.argmax(gz))
        c = P[k] + (P.mean(0) - P[k]) * 0.18
        z0 = self.ground(*c) - 2.0
        self.g.box("det_stone", (c[0], c[1], z0), (9.0, 8.0, 31.0), yaw=rng.uniform(0, 3.14), tile=3.0)
        for dz in (12.0, 18.0, 22.5, 27.0):                     # dark window slits on the keep
            for ang in (0.0, 1.57, 3.14, 4.71):
                ox, oy = math.cos(ang) * 5.05, math.sin(ang) * 4.55
                self.g.box("det_wire", (c[0] + ox, c[1] + oy, z0 + dz), (0.6, 0.6, 1.6), yaw=ang, uv_full=True)
        if gate_xy is not None and len(gate_xy) >= 3:
            G = np.asarray(gate_xy, float)
            gc = G.mean(0)
            self.g.box("det_stone", (gc[0], gc[1], self.ground(*gc) - 1.0), (6.0, 6.0, 12.0), tile=3.0)
        self.notes["castle"] = self.notes.get("castle", 0) + 1

    def curve_signs(self, r_chev=100.0, r_warn=100.0, r_60=80.0):
        """the furniture of the winding forest roads (Street View, 8301 Bakonybel - Penzesgyor - Akli):
        red chevron boards along the outside of every bend tighter than r_chev, a curve warning sign ~110 m
        before each bend in each direction and a 60 km/h plate with it on bends tighter than r_60.
        Not inside villages."""
        step = self.c["step"]
        tx, ty = self.tx, self.ty
        ang = np.unwrap(np.arctan2(ty, tx))
        k = np.gradient(ang) / step                              # + = turning left
        w = max(1, int(24.0 / step))
        ks = np.convolve(np.r_[k[-w:], k, k[:w]], np.ones(w) / w, mode="same")[w:-w]
        vill = getattr(self, "inside_village", np.zeros(self.N, bool))
        twn = self.c.get("town")
        if twn is not None:
            vill = vill | twn
        tight = (np.abs(ks) > 1.0 / r_chev) & ~vill
        n_chev = n_warn = n_60 = 0
        i = 0
        bends = []
        while i < self.N:
            if not tight[i]:
                i += 1
                continue
            j = i
            while j + 1 < self.N and tight[j + 1] and np.sign(ks[j + 1]) == np.sign(ks[i]):
                j += 1
            if (j - i) * step >= 8.0:
                bends.append((i, j, float(np.sign(ks[(i + j) // 2])), float(1.0 / max(np.abs(ks[i:j + 1]).max(), 1e-6))))
            i = j + 1
        last60 = {-1: -10 ** 9, 1: -10 ** 9}
        for i0, i1, turn, rmin in bends:
            # chevrons on the outside of the bend (outside = right of travel for a left bend)
            lat = -turn * (self.hw + 1.25)
            arc = (i1 - i0) * step
            nb = max(2, int(arc / 12.0) + 1)
            real_chev = self.mly_near("chevron", (i0 + i1) // 2, arc / 2 + 40.0)
            for q in ([] if real_chev else np.linspace(i0, i1, nb)):
                ii = int(round(q)) % self.N
                front = "det_chevron_l" if turn > 0 else "det_chevron_r"
                back = "det_chevron_r" if turn > 0 else "det_chevron_l"
                self.board(front, back, ii, lat, -1, 0.5, 0.65, 0.95, posts=1)
                n_chev += 1
            if rmin > r_warn:
                continue
            kk = int(110.0 / step)
            # our direction: before i0, right-hand side, facing us
            a = (i0 - kk) % self.N
            if not vill[a] and not self.mly_near("curve", a, 150.0):
                self.board("det_warn_curve_%s" % ("l" if turn > 0 else "r"), "det_signback", a, -(self.hw + 1.6), -1,
                           0.9, 0.8, 1.7, posts=1)
                n_warn += 1
                # one invented 60 plate per winding section and direction, and none where a real limit sign is known
                if rmin < r_60 and (a - last60[-1]) * step > 600.0 and not self.mly_near("limit", a, 400.0):
                    last60[-1] = a
                    self.board("det_limit60", "det_signback", (a + int(2.0 / step)) % self.N, -(self.hw + 1.6), -1,
                               0.7, 0.7, 1.7, posts=1)
                    n_60 += 1
            # the other direction: after i1, on our left, facing them; for them the bend turns the other way
            b = (i1 + kk) % self.N
            if not vill[b] and not self.mly_near("curve", b, 150.0):
                self.board("det_warn_curve_%s" % ("r" if turn > 0 else "l"), "det_signback", b, self.hw + 1.6, 1,
                           0.9, 0.8, 1.7, posts=1)
                n_warn += 1
                if rmin < r_60 and (b - last60[1]) * step > 600.0 and not self.mly_near("limit", b, 400.0):
                    last60[1] = b
                    self.board("det_limit60", "det_signback", (b - int(2.0 / step)) % self.N, self.hw + 1.6, 1,
                               0.7, 0.7, 1.7, posts=1)
                    n_60 += 1
        self.notes["curve_chevrons"] = n_chev
        self.notes["curve_warnings"] = n_warn
        self.notes["limit_60"] = n_60

    def street_lamps(self, town, every_m=35.0):
        """lamp posts along the main road through town (Zirc): 8 m galvanised pole with an arm over the road"""
        step = self.c["step"]
        k = int(every_m / step)
        n = 0
        for i in range(0, self.N, k):
            if not town[i] or self.mly_near("light", i, 30.0):
                continue
            side = 1.0 if (i // k) % 2 == 0 else -1.0
            lat = side * (self.hw_at(i) + 2.6)
            px, py = self.cx[i] + self.nx[i] * lat, self.cy[i] + self.ny[i] * lat
            px, py = self.off_asphalt(px, py, 1.0)                    # v101: not on a side street's mouth
            q_ = self.out_of_buildings(px, py)
            if q_ is None:
                continue
            px, py = q_
            if not self.lamp_room(px, py, 8.0):
                continue
            z = self.ground(px, py)
            yaw = math.atan2(self.ny[i], self.nx[i])
            self.g.box("det_metal", (px, py, z - 0.3), (0.16, 0.16, 8.3), yaw=yaw, uv_full=True)
            ax, ay = px - self.nx[i] * side * 0.9, py - self.ny[i] * side * 0.9
            self.g.box("det_metal", (ax, ay, z + 7.75), (1.9, 0.08, 0.08), yaw=yaw, uv_full=True)
            lx, ly = px - self.nx[i] * side * 1.7, py - self.ny[i] * side * 1.7
            self.g.box("det_lamp", (lx, ly, z + 7.55), (0.55, 0.25, 0.18), yaw=yaw, uv_full=True)
            n += 1
        self.notes["street_lamps"] = n

    def street_trees(self, town, every_m=15.0):
        """street trees along the main road through town (Zirc: limes / maples on both sides, between the kerb
        sidewalk and the buildings)"""
        step = self.c["step"]
        k = max(1, int(every_m / step))
        rng = np.random.default_rng(21)
        C = getattr(self, "_bld_cen", np.zeros((0, 2)))
        n = 0
        for i in range(0, self.N, k):
            if not town[i]:
                continue
            for side in (1.0, -1.0):
                if rng.random() < 0.25:
                    continue
                lat = side * (self.hw + rng.uniform(3.4, 4.6))
                px = self.cx[i] + self.nx[i] * lat + self.tx[i] * rng.uniform(-2, 2)
                py = self.cy[i] + self.ny[i] * lat + self.ty[i] * rng.uniform(-2, 2)
                if len(C) and np.hypot(C[:, 0] - px, C[:, 1] - py).min() < 7.0:
                    continue                                           # not inside / against a house
                self.extra_trees.append((px, py, rng.uniform(0.38, 0.55), "bkhorn_a"))
                n += 1
        self.notes["street_trees"] = n

    def guardrail(self, i0, i1, side):
        """W-beam guardrail along samples i0..i1 on one side: posts every 2 m, beam at 0.55-0.85 m"""
        step = self.c["step"]
        idx = [(i0 + k) % self.N for k in range(0, (i1 - i0) % self.N + 1)]
        lats = [side * (self.hw_at(i) + 0.95) for i in idx]       # at the outer edge of the gravel shoulder
        pts = np.array([(self.cx[i] + self.nx[i] * l_, self.cy[i] + self.ny[i] * l_, self.cz[i]) for i, l_ in zip(idx, lats)])
        if len(pts) < 3:
            return
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(pts[:, :2], axis=0).T))]
        # v101: open where a street's asphalt joins at the same height (a rail stood across a slip road's lane)
        mouth = np.zeros(len(pts), bool)
        if self.S is not None and self.S.get("net") is not None:
            import roadnet as NET_
            mouth = np.asarray(NET_.field_at(self.S, pts[:, :2])) < 0.15
            q_ = np.nonzero(mouth)[0]
            if len(q_):
                mouth[q_] = np.abs(np.asarray(NET_.surface(self.S, pts[q_, :2])) - float(self.c.get("base", 0.0)) - pts[q_, 2]) < 1.5
        # beam: two faces (front towards the road, back away), sampled every sample
        for k in range(len(pts) - 1):
            if mouth[k] or mouth[k + 1]:
                continue
            a, b = pts[k], pts[k + 1]
            za, zb = a[2] + 0.55, b[2] + 0.55
            ta, tb = a[2] + 0.88, b[2] + 0.88
            u0, u1 = L[k] / 4.0, L[k + 1] / 4.0
            if side < 0:
                self.g.quad("det_metal", (a[0], a[1], za), (b[0], b[1], zb), (b[0], b[1], tb), (a[0], a[1], ta),
                            uv=((u0, 0), (u1, 0), (u1, 1), (u0, 1)), double=True, group="phys")
            else:
                self.g.quad("det_metal", (b[0], b[1], zb), (a[0], a[1], za), (a[0], a[1], ta), (b[0], b[1], tb),
                            uv=((u1, 0), (u0, 0), (u0, 1), (u1, 1)), double=True, group="phys")
        nposts = int(L[-1] // 2.0)
        for k in range(nposts + 1):
            t = min(k * 2.0, L[-1])
            j = min(int(np.searchsorted(L, t)), len(pts) - 1)
            if mouth[j]:
                continue
            p = pts[j]
            i = idx[j]
            off = side * 0.12
            self.g.box("det_metal", (p[0] + self.nx[i] * off, p[1] + self.ny[i] * off, p[2] - 0.4), (0.1, 0.06, 1.2),
                       yaw=math.atan2(self.ty[i], self.tx[i]), uv_full=True)
        return L[-1]

    def guardrails(self, bridge_runs, streams=()):
        """guardrails (as on road 8301 in the Mapillary / Street View photos):
          * on bridges (OSM) and 12 m either side
          * where a stream runs within ~11 m of the road edge (the Gerence valley: rail on the stream side)
          * where the ground falls away just beside the road: > 2 m at 4.5 m out, or > 1.2 m on the outside of a
            bend tighter than 150 m - on the whole loop, not only the detailed stretch"""
        step = self.c["step"]
        total = 0.0
        done = np.zeros((self.N, 2), bool)
        for i0, i1 in bridge_runs:
            a, b = (i0 - int(12 / step)) % self.N, (i1 + int(12 / step)) % self.N
            for si, side in enumerate((-1, 1)):
                total += self.guardrail(a, b, side) or 0.0
                done[[(a + k) % self.N for k in range((b - a) % self.N + 1)], si] = True
        for i0, i1, sd in getattr(self, "survey_rails", ()):       # rails placed from the Street View survey
            done[[(i0 + k) % self.N for k in range((i1 - i0) % self.N + 1)], 0 if sd < 0 else 1] = True
        # embankments
        check = range(0, self.N, max(1, int(4.0 / step)))
        drop = np.zeros((self.N, 2))
        # stream points, densified every 3 m
        sp = []
        for L in streams:
            seg = np.r_[0, np.cumsum(np.hypot(*np.diff(L, axis=0).T))]
            t = np.arange(0, seg[-1] + 0.1, 3.0)
            sp.append(np.c_[np.interp(t, seg, L[:, 0]), np.interp(t, seg, L[:, 1])])
        kd_s = None
        if sp:
            from mathutils import kdtree
            sp = np.vstack(sp)
            kd_s = kdtree.KDTree(len(sp))
            for k, (a_, b_) in enumerate(sp):
                kd_s.insert((float(a_), float(b_), 0.0), k)
            kd_s.balance()
        # signed curvature: + = bending to the left (+n side is the inside)
        tx, ty = self.tx, self.ty
        dth = np.arctan2(np.roll(tx, -3) * ty - np.roll(ty, -3) * tx, np.roll(tx, -3) * tx + np.roll(ty, -3) * ty)
        curv = -dth / (3 * step)
        stream = np.zeros((self.N, 2), bool)
        bank_, none_ = np.zeros(self.N, bool), np.zeros(self.N, bool)
        import mainroads as MRg_
        if MRg_.on():                                          # v103: a road the photos have well above the ground model; no rail where photos show none
            import rails as RL_
            import road_heights as RH_
            bank_ = RH_.dz_line(np.c_[self.cx, self.cy])[0] > 2.0
            nn_ = RL_._Near(22.0)
            nn_.add(RL_.load()["none"])
            none_[::4] = nn_.hit(np.c_[self.cx, self.cy][::4])
            none_ |= np.roll(none_, 1) | np.roll(none_, 2) | np.roll(none_, 3)
        for i in check:
            for si, side in enumerate((-1, 1)):
                lat = side * (self.hw + 4.5)
                gz = self.ground(self.cx[i] + self.nx[i] * lat, self.cy[i] + self.ny[i] * lat)
                drop[i, si] = self.cz[i] - gz
                if kd_s is not None and self.stretch[i]:
                    for d_ in (3.5, 7.5):
                        la = side * (self.hw + d_)
                        if kd_s.find((self.cx[i] + self.nx[i] * la, self.cy[i] + self.ny[i] * la, 0.0))[2] < 4.0:
                            stream[i, si] = True
        n_stream = 0
        for si, side in enumerate((-1, 1)):
            flag = np.zeros(self.N, bool)
            for i in check:
                outside = (curv[i] * side) < -1.0 / 150.0          # this side is the outside of a bend
                tight = (curv[i] * side) < -1.0 / 120.0            # Csesznek valley on road 82: rails on nearly
                vill = bool(getattr(self, "inside_village", np.zeros(self.N, bool))[i])   # every tight bend
                tw = bool(self.c.get("twisty")[i]) if self.c.get("twisty") is not None else False
                flag[i] = (drop[i, si] > 2.0 or (outside and drop[i, si] > 1.2) or stream[i, si]
                           or (tight and not vill) or (tw and not vill and drop[i, si] > 0.5))
                if bank_[i] and drop[i, si] > 0.6:
                    flag[i] = True
                elif none_[i] and drop[i, si] < 3.0:
                    flag[i] = False
                n_stream += int(stream[i, si])
            # spread to neighbours and keep runs longer than 30 m
            idx = np.where(flag)[0]
            full = np.zeros(self.N, bool)
            for i in idx:
                full[i:i + int(4.0 / step) + 1] = True
            if getattr(self, "survey_rails", None):
                full &= ~done[:, si]
            k = 0
            while k < self.N:
                if full[k] and not done[k, si]:
                    j = k
                    while j + 1 < self.N and full[j + 1]:
                        j += 1
                    if (j - k) * step > 30:
                        a, b = max(0, k - int(10 / step)), min(self.N - 1, j + int(10 / step))
                        total += self.guardrail(a, b, side) or 0.0
                    k = j + 1
                else:
                    k += 1
        self.notes["guardrail_m"] = int(total)
        self.notes["guardrail_stream_samples"] = n_stream

    # ------------------------------------------------------------ power lines
    def power_lines(self, lines):
        """OSM minor_line (and power=line under 100 kV) on concrete poles, three sagging wires between every two poles.
        v101 (the driver: "the poles are still not joined up in many places"): every pole on this region's own ground
        is kept (it was dropped more than 160 m from a road, and its two spans with it), spans up to 320 m get wires
        (they stopped at 120 m), a pole shared by two OSM ways is built once, a pole on any road surface is moved off it."""
        has_g = self.c.get("has_ground") if isinstance(self.c, dict) else None
        if not hasattr(self, "_pw_at"):
            self._pw_at = {}                                            # (x, y) rounded -> pole (x, y, z)
            self._pw_spans = set()
        n_poles = n_spans = 0
        for line in lines:
            P = np.asarray(line, float)
            if len(P) < 2:
                continue
            poles, keys, fresh = [], [], []
            for px, py in P:
                key = (int(round(px)), int(round(py)))
                keys.append(key)
                if key in self._pw_at:
                    poles.append(self._pw_at[key])
                    fresh.append(False)
                    continue
                if has_g is not None and not has_g(float(px), float(py)):
                    poles.append(None)                                  # (another region's ground: its pole)
                    fresh.append(False)
                    continue
                if self.road_dist(px, py) - self.hw < 1.2:              # never on a carriageway or a street
                    px, py = self.off_asphalt(px, py, 1.5)
                    if self.in_median(px, py):                          # (v101: moved out of the asphalt into the median)
                        px, py = self.out_of_median(px, py) or (px, py)
                        self.notes["power_poles_out_of_a_median"] = self.notes.get("power_poles_out_of_a_median", 0) + 1
                p = (float(px), float(py), float(self.ground(px, py)))
                self._pw_at[key] = p
                poles.append(p)
                fresh.append(True)
            for k in range(len(poles)):
                p = poles[k]
                if p is None or not fresh[k]:
                    continue
                a = poles[k - 1] if k > 0 and poles[k - 1] else p
                b = poles[k + 1] if k + 1 < len(poles) and poles[k + 1] else p
                yaw = math.atan2(b[1] - a[1], b[0] - a[0]) if (a is not b) else 0.0
                self.pole(p, yaw)
                n_poles += 1
            for k in range(len(poles) - 1):
                a, b = poles[k], poles[k + 1]
                if (a is None) != (b is None) and has_g is not None:
                    # v101: a span over a region seam was left out by both regions (a pole without its wire at the
                    # seam); the region with the smaller end key builds it, to the other region's pole where it stands
                    mine_k, other_k = (k, k + 1) if a is not None else (k + 1, k)
                    if keys[mine_k] < keys[other_k]:
                        ox, oy = map(float, P[other_k])
                        if a is None:
                            a = (ox, oy, float(self.ground(ox, oy)))
                        else:
                            b = (ox, oy, float(self.ground(ox, oy)))
                        self.notes["power_spans_over_a_seam"] = self.notes.get("power_spans_over_a_seam", 0) + 1
                if a is None or b is None:
                    continue
                sk = (min(keys[k], keys[k + 1]), max(keys[k], keys[k + 1]))
                if sk in self._pw_spans:
                    continue
                if self.wire_span(a, b, 8.55, (-0.7, 0.0, 0.7), 320.0):
                    self._pw_spans.add(sk)
                    n_spans += 1
        self.notes["power_poles"] = self.notes.get("power_poles", 0) + n_poles
        self.notes["power_spans"] = self.notes.get("power_spans", 0) + n_spans

    def in_median(self, x, y):
        """v101: True between the two carriageways of a divided road (a one-way street on either side, run the opposite
        way, the loop road may be one of them; or a corridor of dual.json). No power pole stands there in reality (Street
        View on road 8 before Veszprem): the photo detections scatter by metres"""
        M = getattr(self, "_oneway_pts", None)
        if M is None:
            rows = []
            for w in ((self.S or {}).get("ways") or ()):
                P = np.asarray(w["P"], float)
                if w.get("oneway") and not w.get("ring") and len(P) > 1 and w.get("cls") not in ("service", "cycleway", "footway", "path"):
                    t = np.gradient(P, axis=0)
                    t /= np.maximum(np.hypot(*t.T), 1e-9)[:, None]
                    rows.append(np.c_[P, t, np.zeros(len(P))])
            if rows:
                rows.append(np.c_[self.cx, self.cy, self.tx, self.ty, np.ones(self.N)])
            M = self._oneway_pts = np.vstack(rows) if rows else np.zeros((0, 5))
        import dual as DU_
        a, sep = DU_.across([(x, y)])
        if a[0] < sep[0] / 2:
            return True
        if not len(M):
            return False
        v = M[:, :2] - (x, y)
        d = np.hypot(v[:, 0], v[:, 1])
        k = np.nonzero((d < 24.0) & (np.abs((v * M[:, 2:4]).sum(1)) < 0.4 * d + 1.5))[0]    # (abreast of the point)
        if len(k) < 2:
            return False
        i = k[np.argmin(d[k])]
        dt = M[k, 2:4] @ M[i, 2:4]
        opp = np.where((M[k, 4] > 0) | (M[i, 4] > 0), np.abs(dt) > 0.85, dt < -0.85)
        side = (v[k] @ v[i]) < -0.5 * d[k] * d[i]
        return bool((opp & side & (d[k] + d[i] < 30.0) & (M[k, 4] + M[i, 4] < 2)).any())

    def out_of_median(self, x, y):
        """the nearest spot on an outer verge, straight across the road (None if there is none within 32 m)"""
        _, _, _, _, nx, ny, _ = self.road_frame(x, y)
        for m in np.arange(2.0, 32.0, 1.0):
            for sg in (1.0, -1.0):
                q = (x + nx * sg * m, y + ny * sg * m)
                if self.road_dist(*q) - self.hw >= 1.5 and not self.in_median(*q):
                    return float(q[0]), float(q[1])
        return None

    def _decks(self):
        """(x, y, height, half width, normal) along every bridge deck that carries a road: the loop's own and the streets'"""
        D = getattr(self, "_deck_pts", None)
        if D is None:
            rows = []
            hwa = np.asarray(self.hwv if self.hwv is not None else np.full(self.N, self.hw), float)
            for d in ((self.c.get("streets") or {}).get("loop_decks") or ()):
                for i in np.asarray(d["span"], int):
                    rows.append((self.cx[i], self.cy[i], self.cz[i], hwa[i], self.nx[i], self.ny[i]))
            zb = float(self.c.get("base", 0.0))
            for d in (self.S or {}).get("decks") or ():
                if d.get("z") is None:
                    continue
                P = np.asarray(d["P"], float)
                L = np.r_[0.0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
                t = np.linspace(0.0, L[-1], int(L[-1]) + 2)
                Q = np.c_[np.interp(t, L, P[:, 0]), np.interp(t, L, P[:, 1])]
                T = np.gradient(Q, axis=0)
                T /= np.maximum(np.hypot(*T.T), 1e-9)[:, None]
                rows += list(zip(Q[:, 0], Q[:, 1], np.interp(t, L, d["z"]) - zb, np.full(len(t), d["w"] / 2), -T[:, 1], T[:, 0]))
            D = self._deck_pts = np.array(rows, float).reshape(-1, 6)
        return D

    def on_a_deck(self, x, y, margin=0.9):
        """v101: the height of the bridge deck over (or at) this spot, None if there is none"""
        D = self._decks()
        if not len(D):
            return None
        m = np.hypot(D[:, 0] - x, D[:, 1] - y) < D[:, 3] + margin
        return float(D[m, 2].max()) if m.any() else None

    def post_room(self, x, y, top):
        """v101: can a post `top` m high stand here? Not under a bridge it would poke through, not at a deck's end, not on
        the asphalt of the loop or a street"""
        zd = self.on_a_deck(x, y)
        if zd is not None and self.ground(x, y) + top > zd - 1.4:
            return False
        if self.road_dist(x, y) - self.hw < 0.15:
            return False
        if self.S is not None and self.S.get("net"):
            import roadnet as RN_
            return float(RN_.field_at(self.S, np.array([[x, y]]))[0]) > 0.15
        return True

    def over_road(self, x, y):
        """v101: True on the asphalt of the loop or of the street network (a track's or path's strip dips under it there)"""
        if self.road_dist(x, y) - self.hw < 0.05:
            return True
        if self.S is not None and self.S.get("net"):
            import roadnet as RN_
            return float(RN_.field_at(self.S, np.array([[x, y]]))[0]) < 0.05
        return False

    def lamp_room(self, x, y, top=7.0):
        """v101: post_room, not between two carriageways (Street View 2026: road 8 at road 73's bridge has them on the outer
        sides only), and no other lamp within 6 m (the photo detections see one lamp twice)"""
        old = self.__dict__.setdefault("_lamps", [])
        if not self.post_room(x, y, top) or self.in_median(x, y) or any(abs(a - x) < 6.0 and math.hypot(a - x, b - y) < 6.0 for a, b in old):
            self.notes["lamps_on_road_or_double_dropped"] = self.notes.get("lamps_on_road_or_double_dropped", 0) + 1
            return False
        old.append((x, y))
        return True

    def wire_blocked(self, pts, over=4.6):
        """v101: True if a wire through these points passes less than 5 m over a deck (the loop's own bridge, a street's
        bridge) or less than `over` m over any other carriageway (a road raised on its bank)"""
        P = np.asarray(pts, float).reshape(-1, 3)
        D = self._decks()
        if len(D):
            m = np.hypot(D[None, :, 0] - P[:, None, 0], D[None, :, 1] - P[:, None, 1]) < D[None, :, 3] + 2.0
            if (m & (P[:, None, 2] < D[None, :, 2] + 5.0)).any():
                return True
        G = getattr(self, "_street_cells", None)
        if G is None:
            zb = float(self.c.get("base", 0.0))
            hwa = np.asarray(self.hwv if self.hwv is not None else np.full(self.N, self.hw), float)
            R = [np.c_[self.cx, self.cy, self.cz, hwa]]
            for w in ((self.S or {}).get("ways") or ()):
                if w.get("z") is not None and len(w["P"]) > 1:
                    lo_ = 1.1 if w.get("cls") in ("cycleway", "footway", "path", "pedestrian", "track") else 0.0    # (3.5 m is enough there)
                    R.append(np.c_[np.asarray(w["P"], float), np.asarray(w["z"], float) - zb - lo_, np.full(len(w["P"]), w["w"] / 2)])
            R = np.vstack(R)
            c = np.floor(R[:, :2] / 12.0).astype(np.int64)
            o = np.lexsort((c[:, 1], c[:, 0]))
            R, c = R[o], c[o]
            br = np.r_[0, np.nonzero(np.any(np.diff(c, axis=0) != 0, axis=1))[0] + 1, len(c)]
            G = self._street_cells = {(int(c[i, 0]), int(c[i, 1])): R[i:j] for i, j in zip(br[:-1], br[1:])}
        for x, y, z in P:
            cx, cy = int(x // 12.0), int(y // 12.0)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    R = G.get((cx + dx, cy + dy))
                    if R is not None and ((np.hypot(R[:, 0] - x, R[:, 1] - y) < R[:, 3] + 0.3) & (R[:, 2] + over > z)).any():
                        return True
        return False

    def wire_span(self, a, b, h, offs, max_span):
        """sagging wires from pole a to pole b (x, y, ground z), `h` m up, `offs` across the line; False if not drawn"""
        span = math.hypot(b[0] - a[0], b[1] - a[1])
        if span < 5 or span > max_span:
            return False
        yaw = math.atan2(b[1] - a[1], b[0] - a[0])
        px_, py_ = -math.sin(yaw), math.cos(yaw)
        sag = min(0.00025 * span * span + 0.15, 0.025 * span, 3.8)      # (22 kV: ~0.5 m at 40 m, ~2.5 m at 100 m)
        if self.wire_blocked([(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t,
                               (a[2] + h) * (1 - t) + (b[2] + h) * t - 4 * sag * t * (1 - t)) for t in np.linspace(0, 1, max(17, int(span / 1.5)))]):
            self.notes["wire_spans_under_a_deck_dropped"] = self.notes.get("wire_spans_under_a_deck_dropped", 0) + 1
            return False
        for off in offs:
            pts = []
            for t in np.linspace(0, 1, 9):
                pts.append((a[0] + (b[0] - a[0]) * t + px_ * off, a[1] + (b[1] - a[1]) * t + py_ * off,
                            (a[2] + h) * (1 - t) + (b[2] + h) * t - 4 * sag * t * (1 - t)))
            self.g.tube("det_wire", pts, 0.012, sides=3)
        return True

    def mly_pole(self, x, y, yaw):
        """a Mapillary utility pole: kept back, joined into lines at the end (mly_pole_lines)"""
        if not hasattr(self, "_mly_poles"):
            self._mly_poles = []
        self._mly_poles.append((float(x), float(y), float(yaw)))

    def mly_pole_lines(self):
        """v101: the Mapillary utility poles used to stand alone, each with a cross arm and no wire (the driver: "the
        power poles are still not joined up"). Now they are joined: each pole to its nearest pole ahead and behind
        along its road (same side, 18-95 m, within 35 degrees of the road), chain ends to a near OSM pole the same way;
        a pole that joins nothing is left out (a lone detection, often a lamp post or a sign post). Poles within 12 m
        of an OSM pole are the OSM pole."""
        Q = getattr(self, "_mly_poles", [])
        if not Q:
            return
        osm = np.array([(p[0], p[1]) for p in getattr(self, "_pw_at", {}).values()]) if getattr(self, "_pw_at", None) else np.zeros((0, 2))
        osm_z = [p for p in getattr(self, "_pw_at", {}).values()] if getattr(self, "_pw_at", None) else []
        keep = []
        for x, y, yaw in Q:
            if len(osm) and np.min(np.hypot(osm[:, 0] - x, osm[:, 1] - y)) < 12.0:
                continue
            q_ = self.out_of_buildings(x, y)                          # (never inside a house)
            if q_ is None:
                continue
            x, y = q_
            keep.append((x, y, yaw))
        # the same pole seen from several photos (the detections scatter 5-15 m): one pole at their mean
        grp, used_ = [], [False] * len(keep)
        for i in range(len(keep)):
            if used_[i]:
                continue
            m_ = [j for j in range(i, len(keep)) if not used_[j] and math.hypot(keep[j][0] - keep[i][0], keep[j][1] - keep[i][1]) < 12.0]
            for j in m_:
                used_[j] = True
            grp.append((float(np.mean([keep[j][0] for j in m_])), float(np.mean([keep[j][1] for j in m_])), keep[i][2]))
        n_g = len(grp)
        grp = [q for q in grp if not self.in_median(*self.off_asphalt(q[0], q[1], 1.5))]      # (before they are joined)
        self.notes["mly_poles_in_a_median_dropped"] = n_g - len(grp)
        keep = grp
        if not keep:
            return
        K_ = np.array([(q[0], q[1]) for q in keep])
        T_ = np.array([(math.cos(q[2]), math.sin(q[2])) for q in keep])
        links = [[None, None] for _ in keep]                         # (ahead, behind) along the road's direction
        cosmax = math.cos(math.radians(35.0))
        for i in range(len(keep)):
            d = K_ - K_[i]
            L = np.hypot(d[:, 0], d[:, 1])
            al = (d @ T_[i]) / np.maximum(L, 1e-9)
            for slot, sgn in ((0, 1.0), (1, -1.0)):
                c = np.nonzero((L > 18.0) & (L < 95.0) & (al * sgn > cosmax))[0]
                if len(c):
                    links[i][slot] = int(c[np.argmin(L[c])])
        pairs = set()
        for i, (f_, b_) in enumerate(links):
            for j in (f_, b_):
                if j is not None and i in links[j]:                     # both agree: a real neighbour
                    pairs.add((min(i, j), max(i, j)))
        deg = np.zeros(len(keep), int)
        for i, j in pairs:
            deg[i] += 1
            deg[j] += 1
        # chain ends: to a near OSM pole along the road
        to_osm = []
        for i in np.nonzero(deg == 1)[0]:
            if not len(osm):
                break
            d = osm - K_[i]
            L = np.hypot(d[:, 0], d[:, 1])
            al = np.abs(d @ T_[i]) / np.maximum(L, 1e-9)
            c = np.nonzero((L > 18.0) & (L < 95.0) & (al > cosmax))[0]
            if len(c):
                to_osm.append((int(i), int(c[np.argmin(L[c])])))
        used = deg > 0
        Z = {}
        n_p = n_s = 0
        for i in np.nonzero(used)[0]:
            x, y, yaw = keep[i]
            qx, qy = self.off_asphalt(x, y, 1.5)
            Z[i] = (qx, qy, float(self.ground(qx, qy)))
            self.pole(Z[i], yaw)
            n_p += 1
        for i, j in sorted(pairs):
            n_s += bool(self.wire_span(Z[i], Z[j], 8.55, (-0.7, 0.0, 0.7), 120.0))
        for i, k in to_osm:
            n_s += bool(self.wire_span(Z[i], osm_z[k], 8.55, (-0.7, 0.0, 0.7), 120.0))
        self.notes["mly_poles_joined"] = n_p
        self.notes["mly_pole_spans"] = n_s
        self.notes["mly_poles_alone_left_out"] = int(len(keep) - n_p)

    def pole(self, p, yaw):
        x, y, z = p
        if not self.post_room(x, y, 9.4) or self.wire_blocked([(x, y, z + 7.0)]):           # (v101: none through a bridge, none on a road)
            self.notes["poles_under_a_deck_dropped"] = self.notes.get("poles_under_a_deck_dropped", 0) + 1
            return
        self.pole_xy.append((x, y))
        self.g.box("det_concrete", (x, y, z - 0.6), (0.26, 0.2, 9.4), yaw=yaw + math.pi / 2, tile=2.7)
        # cross arm perpendicular to the line, three insulators
        self.g.box("det_metal", (x, y, z + 8.25), (1.7, 0.08, 0.1), yaw=yaw + math.pi / 2, uv_full=True)
        ca, sa = math.cos(yaw + math.pi / 2), math.sin(yaw + math.pi / 2)
        for off in (-0.7, 0.0, 0.7):
            self.g.box("det_concrete", (x + ca * off, y + sa * off, z + 8.35), (0.07, 0.07, 0.2), uv_full=True)
        if self.inside_village[self.nearest(x, y)[0]]:
            # street lamp arm towards the road
            i, d = self.nearest(x, y)
            vx, vy = self.cx[i] - x, self.cy[i] - y
            L = math.hypot(vx, vy) or 1.0
            vx, vy = vx / L, vy / L
            ex, ey = x + vx * 1.2, y + vy * 1.2
            self.g.box("det_metal", ((x + ex) / 2, (y + ey) / 2, z + 6.6), (1.3, 0.06, 0.06), yaw=math.atan2(vy, vx), uv_full=True)
            self.g.box("det_lamp", (ex, ey, z + 6.42), (0.45, 0.18, 0.12), yaw=math.atan2(vy, vx), uv_full=True)      # (v100: it lights)

    # ------------------------------------------------------------ Mapillary detections (CC BY-SA)
    def mapillary(self, feats):
        """feats: (value, x, y) in local metres. Adds what OSM lacks: poles, street lights, benches, bins and
        the traffic signs whose type was recognised."""
        nb = {"pole": 0, "light": 0, "bench": 0, "bin": 0, "sign": 0}
        sign_keys = set()
        poles = np.array(self.pole_xy) if self.pole_xy else np.zeros((0, 2))
        for value, px, py in feats:
            if not value:
                continue
            i, d = self.nearest(px, py)
            if d > 60:
                continue
            side = self.side_of_road(i, px, py)
            yaw = math.atan2(self.ty[i], self.tx[i])
            if d < self.hw + 1.2:                                    # detections are a few metres off: keep off the road
                px = self.cx[i] + self.nx[i] * side * (self.hw + 1.5)
                py = self.cy[i] + self.ny[i] * side * (self.hw + 1.5)
            if self.S is not None and self.S.get("net") is not None:
                px, py = self.off_asphalt(px, py, 1.0)                # (nor on a side street or a cycle path)
            z = self.ground(px, py)
            if value.startswith("object--support--utility-pole"):
                self.mly_pole(px, py, yaw)                            # (joined into lines at the end)
                nb["pole"] += 1
            elif value.startswith("object--street-light"):
                q_ = self.out_of_buildings(px, py)                    # v101: never inside a house
                if q_ is None:
                    self.notes["mly_in_building_dropped"] = self.notes.get("mly_in_building_dropped", 0) + 1
                    continue
                px, py = q_
                if not self.lamp_room(px, py):
                    continue
                z = self.ground(px, py)
                vx, vy = self.cx[i] - px, self.cy[i] - py
                L = math.hypot(vx, vy) or 1.0
                vx, vy = vx / L, vy / L
                self.g.box("det_metal", (px, py, z - 0.4), (0.14, 0.14, 7.0), uv_full=True)
                self.g.box("det_metal", (px + vx * 0.7, py + vy * 0.7, z + 6.5), (1.4, 0.07, 0.07), yaw=math.atan2(vy, vx), uv_full=True)
                self.g.box("det_lamp", (px + vx * 1.35, py + vy * 1.35, z + 6.32), (0.5, 0.2, 0.14), yaw=math.atan2(vy, vx), uv_full=True)
                nb["light"] += 1
            elif value.startswith("object--bench"):
                self.g.box("det_wood", (px, py, z + 0.42), (1.6, 0.42, 0.06), yaw=yaw, tile=1.0)
                self.g.box("det_wood", (px - self.nx[i] * side * 0.2, py - self.ny[i] * side * 0.2, z + 0.48), (1.6, 0.05, 0.42), yaw=yaw, tile=1.0)
                for o in (-0.65, 0.65):
                    self.g.box("det_concrete", (px + self.tx[i] * o, py + self.ty[i] * o, z - 0.1), (0.08, 0.4, 0.52), yaw=yaw, tile=2.7)
                nb["bench"] += 1
            elif value.startswith("object--trash-can"):
                self.g.box("det_metal", (px, py, z - 0.05), (0.45, 0.45, 0.95), yaw=yaw, uv_full=True)
                nb["bin"] += 1
            elif value.startswith("object--junction-box"):
                self.g.box("det_clad_grey", (px, py, z - 0.05), (0.7, 0.35, 1.15), yaw=yaw, tile=1.0)
                nb["box"] = nb.get("box", 0) + 1
            elif value.startswith("object--sign--advertisement"):
                if d > 30:
                    continue
                face = -1.0 if side < 0 else 1.0
                self.board("det_adboard", "det_signback", i, side * max(d, self.hw + 2.6), face, 1.6, 1.0, 1.3)
                nb["adboard"] = nb.get("adboard", 0) + 1
            else:
                key = DT.mly_sign_key(value)
                if not key or d > 25:
                    continue
                k = (i + int(1 / self.c["step"])) % self.N
                w_, h_, zb_ = DT.mly_sign_size(key)
                lat = side * (self.hw + 1.25 if key.startswith("chev") else self.sign_offset)
                if self.S is not None and self.S.get("net") is not None:
                    import roadnet as NETb                        # not on the asphalt of a street or a cycle path beside the loop
                    lt_ = [lat + side * o_ for o_ in np.arange(0.0, 6.1, 0.5)]
                    fd_ = NETb.field_at(self.S, np.array([(self.cx[k] + self.nx[k] * q_, self.cy[k] + self.ny[k] * q_) for q_ in lt_]))
                    if not (fd_ > 0.3).any():
                        continue
                    lat = lt_[int(np.argmax(fd_ > 0.3))]
                face = -1.0 if side < 0 else 1.0
                import signplan as SP_
                if SP_.on():                                       # v102: asked for; signplan.flush decides
                    import city as CTp_
                    CTp_.sign(self, np.array([self.cx[k] + self.nx[k] * lat, self.cy[k] + self.ny[k] * lat]), (self.tx[k] * face, self.ty[k] * face),
                              ["det_sg_" + key], h_top=zb_ + h_, size=w_, src="photo")
                    sign_keys.add(key)
                    continue
                back = "det_signback"
                if key.startswith("chev"):
                    back = "det_sg_chev_" + ("r" if key.endswith("l") else "l")
                    sign_keys.add(back[7:])
                k = self.board_spot("det_sg_" + key, k, lat, face, w_)
                if k is None:
                    self.notes["mly_signs_on_others_dropped"] = self.notes.get("mly_signs_on_others_dropped", 0) + 1
                    continue
                self.board("det_sg_" + key, back, k, lat, face, w_, h_, zb_, posts=1)
                sign_keys.add(key)
                nb["sign"] += 1
        self.mly_sign_keys = sorted(sign_keys)
        for k, v in nb.items():
            self.notes["mapillary_" + k] = v

    # ------------------------------------------------------------ small things
    def mapillary_open(self, feats):
        """the Mapillary detections along the open world's roads (cache_ajka/mly_open_features.json, session
        mly-objektumok): utility and lamp poles, and the traffic signs whose type is known, facing the traffic of
        their side of the nearest street, kept off the asphalt. Advertising, bins and the "directions" signs (read
        as km boards) are left out (the survey found them wrong or temporary)."""
        n = {"pole": 0, "light": 0, "sign": 0}
        keys = set(getattr(self, "mly_sign_keys", []) or [])
        for value, px, py in feats:
            v = str(value)
            if v.startswith(("object--sign--advertisement", "object--trash-can", "information--", "complementary--")) or                     "general-directions" in v or "highway-interchange" in v:
                continue
            cx, cy, tx, ty, nx, ny, hw = self.road_frame(px, py)
            sd = 1.0 if (px - cx) * nx + (py - cy) * ny >= 0 else -1.0
            yaw = math.atan2(ty, tx)
            if v.startswith("object--support--utility-pole"):
                self.mly_pole(px, py, yaw)                            # (joined into lines at the end)
                n["pole"] += 1
            elif v.startswith("object--street-light"):
                qx, qy = self.off_asphalt(px, py, 1.2)
                q_ = self.out_of_buildings(qx, qy)                    # v101: never inside a house
                if q_ is None:
                    self.notes["mly_in_building_dropped"] = self.notes.get("mly_in_building_dropped", 0) + 1
                    continue
                qx, qy = q_
                if not self.lamp_room(qx, qy):
                    continue
                z = self.ground(qx, qy)
                vx, vy = -nx * sd, -ny * sd
                self.g.box("det_metal", (qx, qy, z - 0.4), (0.14, 0.14, 7.0), uv_full=True)
                self.g.box("det_metal", (qx + vx * 0.7, qy + vy * 0.7, z + 6.5), (1.4, 0.07, 0.07), yaw=math.atan2(vy, vx), uv_full=True)
                self.g.box("det_lamp", (qx + vx * 1.35, qy + vy * 1.35, z + 6.32), (0.5, 0.2, 0.14), yaw=math.atan2(vy, vx), uv_full=True)
                n["light"] += 1
            elif v.startswith(("regulatory--", "warning--")):
                key = DT.mly_sign_key(v)
                if not key:
                    continue
                w_, h_, zb_ = DT.mly_sign_size(key)
                qx, qy = self.off_asphalt(px, py, 1.0)
                face = (tx * sd, ty * sd)                     # towards the drivers coming on that side
                import city as CT_
                CT_.sign(self, np.array([qx, qy]), face, ["det_sg_" + key], h_top=zb_ + h_, size=w_, src="photo")
                keys.add(key)
                n["sign"] += 1
        self.mly_sign_keys = sorted(keys)
        for k, v in n.items():
            self.notes["mly_open_" + k] = v

    def crosses_memorials(self, items):
        n = 0
        for kind, px, py in items:
            i, d = self.nearest(px, py)
            if d > 80:
                continue
            if d < self.hw + 1.5:
                side = self.side_of_road(i, px, py)
                px, py = self.cx[i] + self.nx[i] * side * (self.hw + 2.5), self.cy[i] + self.ny[i] * side * (self.hw + 2.5)
            z = self.ground(px, py)
            yaw = math.atan2(self.ty[i], self.tx[i])
            if kind == "cross":
                self.g.box("det_concrete", (px, py, z - 0.2), (0.7, 0.7, 1.1), yaw=yaw, tile=2.7)
                self.g.box("det_concrete", (px, py, z + 0.9), (0.16, 0.16, 2.6), yaw=yaw, tile=2.7)
                self.g.box("det_concrete", (px, py, z + 2.65), (1.0, 0.14, 0.16), yaw=yaw, tile=2.7)
            else:
                self.g.box("det_concrete", (px, py, z - 0.2), (0.9, 0.5, 1.8), yaw=yaw, tile=2.7)
            n += 1
        self.notes["crosses_memorials"] = n

    def fences(self, fence_lines):
        n = 0
        for P in fence_lines:
            i, d = self.nearest(*P.mean(0))
            L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
            if L[-1] < 2:
                continue
            ts = np.arange(0, L[-1] + 0.01, 2.5)
            xs, ys = np.interp(ts, L, P[:, 0]), np.interp(ts, L, P[:, 1])
            zs = np.array([self.ground(a, b) for a, b in zip(xs, ys)])
            for k in range(len(ts)):
                self.g.box("det_wood", (xs[k], ys[k], zs[k] - 0.2), (0.1, 0.1, 1.45), tile=1.0)
            for k in range(len(ts) - 1):
                for hgt in (0.45, 1.05):
                    a = (xs[k], ys[k], zs[k] + hgt)
                    b = (xs[k + 1], ys[k + 1], zs[k + 1] + hgt)
                    self.g.quad("det_wood", a, b, (b[0], b[1], b[2] + 0.12), (a[0], a[1], a[2] + 0.12),
                                uv=((0, 0), (2.5, 0), (2.5, 0.12), (0, 0.12)), double=True)
            n += 1
        self.notes["fences"] = n

    def noise_walls(self, lines):
        """v102: a mapped noise barrier (the ring road in Veszprem, 950 m): steel posts every 4 m, concrete panels 3 m high between them; open where a
        street runs through (it was a wooden paddock fence)"""
        m = 0.0
        sx = getattr(self, "sidx", None)
        for P in lines:
            P = np.asarray(P, float)
            L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
            if L[-1] < 8.0:
                continue
            ts = np.linspace(0.0, L[-1], max(3, int(round(L[-1] / 4.0)) + 1))
            Q = np.c_[np.interp(ts, L, P[:, 0]), np.interp(ts, L, P[:, 1])]
            z = np.array([self.ground(a, b) for a, b in Q])
            ok = np.array([sx is None or sx.edge_dist(float(a), float(b)) > 1.5 for a, b in Q]) & (np.array([self.nearest(a, b)[1] for a, b in Q]) > self.hw + 1.5)
            top = z + 3.0
            for _ in range(2):                                     # the top edge runs smooth over the ground's small waves
                top[1:-1] = 0.25 * top[:-2] + 0.5 * top[1:-1] + 0.25 * top[2:]
            for k in range(len(Q)):
                if ok[k]:
                    self.g.box("det_metal", (Q[k, 0], Q[k, 1], z[k] - 0.4), (0.16, 0.16, top[k] - z[k] + 0.5), uv_full=True)
            for k in range(len(Q) - 1):
                if not (ok[k] and ok[k + 1]):
                    continue
                a, b = Q[k], Q[k + 1]
                w, h = float(np.hypot(*(b - a))), 3.0
                self.g.quad("det_concrete", (a[0], a[1], z[k] - 0.3), (b[0], b[1], z[k + 1] - 0.3), (b[0], b[1], top[k + 1]), (a[0], a[1], top[k]),
                            uv=((0, 0), (w / 2.7, 0), (w / 2.7, h / 2.7), (0, h / 2.7)), group="phys", double=True)
                m += w
        self.notes["noise_wall_m"] = int(m)

    # ------------------------------------------------------------ side roads
    def side_roads(self, ways):
        WIDTH = {"tertiary": 6.0, "unclassified": 5.0, "residential": 4.5, "living_street": 4.0, "service": 3.5,
                 "track": 3.0}
        LEN = {"tertiary": 80, "unclassified": 70, "residential": 70, "living_street": 50, "service": 40, "track": 35}
        step = self.c["step"]
        junctions = []
        n = 0
        for w in ways:
            hwy = w["tags"].get("highway")
            if hwy not in WIDTH:
                continue
            P = w["line"]
            d = np.array([self.nearest(px, py)[1] for px, py in P])
            if d.min() > 8.0 or np.mean(d < 6.0) > 0.5:          # not touching the road, or it IS the road
                continue
            # walk outwards from the vertex nearest to the road
            k0 = int(np.argmin(d))
            for direction in (1, -1):
                seq = P[k0::direction] if direction > 0 else P[k0::-1]
                if len(seq) < 2:
                    continue
                L = np.r_[0, np.cumsum(np.hypot(*np.diff(seq, axis=0).T))]
                if L[-1] < 5:
                    continue
                ts = np.arange(0, min(L[-1], LEN[hwy]) + 0.01, 2.0)
                xs, ys = np.interp(ts, L, seq[:, 0]), np.interp(ts, L, seq[:, 1])
                dist = np.array([self.nearest(a, b)[1] for a, b in zip(xs, ys)])
                start = np.argmax(dist > self.hw - 0.2)
                if dist[start] <= self.hw - 0.2 or len(xs) - start < 3:
                    continue
                xs, ys, dist = xs[start:], ys[start:], dist[start:]
                i_road = self.nearest(xs[0], ys[0])[0]
                if not self.stretch[i_road]:
                    continue
                junctions.append((i_road, hwy))
                if self.S is None or hwy == "track":                 # open world: streets.py draws them whole
                    self.ribbon(hwy, xs, ys, dist, WIDTH[hwy], i_road)
                n += 1
        self.notes["side_road_mouths"] = n
        return junctions

    def ribbon(self, hwy, xs, ys, dist, width, i_road):
        paved = hwy not in ("track",)
        mat = "det_asphalt" if paved else "det_track"
        d = np.gradient(np.c_[xs, ys], axis=0)
        d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
        nrm = np.c_[-d[:, 1], d[:, 0]]
        zg = np.array([self.ground(a, b) for a, b in zip(xs, ys)]) + 0.05
        zr = self.cz[i_road] + 0.02
        w = np.clip(1 - (dist - self.hw) / 8.0, 0, 1)            # blend into the main road height over 8 m
        z = zg * (1 - w) + zr * w
        half = width / 2
        V, UV = [], []
        L = np.r_[0, np.cumsum(np.hypot(np.diff(xs), np.diff(ys)))]
        for k in range(len(xs)):
            for s in (-1, 1):
                qx_, qy_ = xs[k] + nrm[k, 0] * half * s, ys[k] + nrm[k, 1] * half * s
                V.append((qx_, qy_, z[k] - (0.14 if not paved and self.over_road(qx_, qy_) else 0.0)))
                UV.append(((s + 1) / 2 * width / (2.52 if paved else 6.0), L[k] / (12.0 if paved else 6.0)))
        F = []
        for k in range(len(xs) - 1):
            a, b, c, e = 2 * k, 2 * k + 1, 2 * k + 2, 2 * k + 3
            F += [[a, b, e], [a, e, c]]
        V = np.array(V)
        F = np.array(F)
        # make sure faces point up
        p0, p1, p2 = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
        up = np.cross(p1 - p0, p2 - p0)[:, 2] < 0
        F[up] = F[up][:, [0, 2, 1]]
        self.g.add(mat, V, F, UV, group="road" if paved else "vis")

    # ------------------------------------------------------------ trees
    def garden_trees(self, buildings, tree_rows, tree_nodes, building_polys):
        rng = self.rng
        centres = np.array([P.mean(0) for P in building_polys]) if building_polys else np.zeros((0, 2))

        def free(px, py):
            if len(centres) and np.min(np.hypot(centres[:, 0] - px, centres[:, 1] - py)) < 6.0:
                return False
            return self.road_dist(px, py) > self.hw + 6.0
        for P in building_polys:
            if abs(poly_area(np.asarray(P))) < 40 or rng.random() > (0.55 if self.S is None else 0.8):
                continue
            c = P.mean(0)
            if self.road_dist(*c) > 140:
                continue
            rcx, rcy = self.road_frame(*c)[:2]
            away = np.array([c[0] - rcx, c[1] - rcy])
            away /= (np.linalg.norm(away) or 1.0)
            for _ in range(rng.integers(1, 3 if self.S is None else 4)):
                r = rng.uniform(9, 18)
                a = rng.uniform(-0.8, 0.8)
                v = np.array([away[0] * math.cos(a) - away[1] * math.sin(a), away[0] * math.sin(a) + away[1] * math.cos(a)])
                px, py = c + v * r
                if free(px, py):
                    self.extra_trees.append((px, py, rng.uniform(0.24, 0.36)))
            if self.S is not None:
                # village gardens (Street View, Devecser / Tosok side streets): fruit trees in the back garden,
                # shrubs and a small tree or two in the front garden between the house and the street fence
                for _ in range(rng.integers(1, 4)):
                    a = rng.uniform(-1.4, 1.4)
                    v = np.array([away[0] * math.cos(a) - away[1] * math.sin(a), away[0] * math.sin(a) + away[1] * math.cos(a)])
                    px, py = c + v * rng.uniform(14, 32)
                    if free(px, py):
                        self.extra_trees.append((px, py, rng.uniform(0.22, 0.32)))
                for _ in range(rng.integers(1, 4)):
                    side = rng.uniform(-1, 1)
                    tvec = np.array([-away[1], away[0]])
                    px, py = c - away * rng.uniform(5.5, 9.0) + tvec * side * 7.0
                    if free(px, py) or self.road_dist(px, py) > self.hw + 3.5:
                        if self.road_dist(px, py) > self.hw + 3.5:
                            self.extra_trees.append((px, py, rng.uniform(0.35, 0.6), "bush_a"))
        for P in tree_rows:
            i, _ = self.nearest(*P.mean(0))
            L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
            for t in np.arange(0, L[-1], 8.0):
                px, py = np.interp(t, L, P[:, 0]), np.interp(t, L, P[:, 1])
                if self.nearest(px, py)[1] > self.hw + 3.0:
                    self.extra_trees.append((px, py, rng.uniform(0.45, 0.6)))
        for px, py in tree_nodes:
            i, d = self.nearest(px, py)
            if d > self.hw + 3.0:
                self.extra_trees.append((px, py, rng.uniform(0.45, 0.6)))
        self.notes["extra_trees"] = len(self.extra_trees)

    # ------------------------------------------------------------ output
    ON_ROAD_OK = ("det_paint", "det_rail", "det_rail_rust", "det_rail_x", "det_xing_panel", "det_ballast", "det_ballast_old",
                  "det_wire", "det_streetm", "det_streetr", "det_asphalt", "det_street", "det_car", "det_kerb", "det_edge", "det_iron",
                  "det_street_old", "det_pothole", "det_patch", "det_water", "det_fs", "det_fs_paver",
                  # the driver's cars parked in the garages' yard (carmodels.py)
                  "det_car_superb", "det_car_octavia", "det_car_a6", "det_car_gs300", "det_car_is200")

    def _road_cells(self, cell=1.0):
        """1 m cells covered by a carriageway (the loop and every open-world street, 0.3 m in from the edges):
        sorted int64 keys and the road surface height there"""
        keys, zs = [], []

        def add(X, Y, Z, TX, TY, HW):
            for off in np.arange(-1.0, 1.0001, 0.08):
                px = X - TY * off * HW
                py = Y + TX * off * HW
                keys.append((np.floor(px / cell).astype(np.int64) + 2 ** 20) * 2 ** 21 +
                            (np.floor(py / cell).astype(np.int64) + 2 ** 20))
                zs.append(Z)
        # loop: densified to 1 m
        n = self.N
        hw = np.array([self.hw_at(i) for i in range(n)]) - 0.3
        nxt = np.r_[np.arange(1, n), 0]
        seg = np.hypot(self.cx[nxt] - self.cx, self.cy[nxt] - self.cy)
        # v101: not the loop's own bridge spans (+ 4 samples at their ends): their girders, piers and abutments were cut
        keep_ = np.ones(n, bool)
        for d_ in ((self.c.get("streets") or {}).get("loop_decks") or ()):
            keep_[(np.asarray(d_["span"], int)[:, None] + np.arange(-4, 5)[None]).ravel() % n] = False
        hw = np.where(keep_, hw, 0.0)
        for f in np.arange(0, 1, 1.0 / max(1, int(np.ceil(seg.max())))):
            X = self.cx + (self.cx[nxt] - self.cx) * f
            Y = self.cy + (self.cy[nxt] - self.cy) * f
            Z = self.cz + (self.cz[nxt] - self.cz) * f
            add(X[keep_], Y[keep_], Z[keep_], self.tx[keep_], self.ty[keep_], hw[keep_])
        if self.S is not None and self.S["ways"]:
            zb = float(self.c.get("base", 0.0))
            for w in self.S["ways"]:
                P, z = w["P"], np.asarray(w["z"]) - zb
                if len(P) < 2:
                    continue
                d = np.gradient(P, axis=0)
                d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
                for f in (0.0, 1 / 3, 2 / 3):
                    X = P[:-1, 0] + (P[1:, 0] - P[:-1, 0]) * f
                    Y = P[:-1, 1] + (P[1:, 1] - P[:-1, 1]) * f
                    Z = z[:-1] + (z[1:] - z[:-1]) * f
                    add(X, Y, Z, d[:-1, 0], d[:-1, 1], np.full(len(X), w["w"] / 2 - 0.3))
            if self.S.get("rbs"):                       # roundabouts: the ring and its mouths are road too
                import roundabouts as RBM
                for G, Zg in RBM.road_cells(self.S):
                    keys.append((np.floor(G[:, 0] / cell).astype(np.int64) + 2 ** 20) * 2 ** 21 +
                                (np.floor(G[:, 1] / cell).astype(np.int64) + 2 ** 20))
                    zs.append(Zg - zb)
            if self.S.get("net") is not None:            # the one-piece network: its rounded corners are road too
                import roadnet as NET
                for G, Zg in NET.road_cells(self.S):   # (scene heights already)
                    keys.append((np.floor(G[:, 0] / cell).astype(np.int64) + 2 ** 20) * 2 ** 21 +
                                (np.floor(G[:, 1] / cell).astype(np.int64) + 2 ** 20))
                    zs.append(Zg)
        K = np.concatenate(keys)
        Z = np.concatenate(zs)
        order = np.argsort(K, kind="stable")
        K, Z = K[order], Z[order]
        u, first = np.unique(K, return_index=True)
        return u, Z[first]

    def pad_sides(self, drop=0.35):
        """a side face down into the ground along every outer edge of the asphalt pads (car parks, forecourts, courts: they
        lay 4-30 cm over the grass, open below)"""
        n = 0
        for V, F in [q for g_ in ("road", "vis") if ("det_asphalt", g_) in self.g.buf for q in zip(*self._split(self.g.buf[("det_asphalt", g_)]))]:
            q = V[F]
            c_ = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
            F = F[c_[:, 2] > 0.5 * np.linalg.norm(c_, axis=1)]       # the top faces
            if not len(F):
                continue
            E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
            _, u = np.unique(np.round(V[:, :3] / 0.01).astype(np.int64), axis=0, return_inverse=True)
            W = np.sort(u.ravel()[E], 1)
            _, inv, cnt = np.unique(W, axis=0, return_inverse=True, return_counts=True)
            E = E[(cnt[inv.ravel()] == 1) & (W[:, 0] != W[:, 1])]
            if not len(E):
                continue
            a, b = V[E[:, 0]], V[E[:, 1]]                    # (faces turn up: the outside lies right of a -> b)
            dn = np.array([0.0, 0.0, drop])
            Q = np.stack([a, b, b - dn, a - dn], 1).reshape(-1, 3)
            L = np.hypot(*(b - a)[:, :2].T)
            U = np.stack([np.c_[L * 0, L / 4], np.c_[L * 0, L * 0], np.c_[L * 0 + drop / 2.5, L * 0], np.c_[L * 0 + drop / 2.5, L / 4]], 1).reshape(-1, 2)
            k = np.arange(len(E))[:, None] * 4
            self.g.add("det_asphalt", Q, np.vstack([k + [0, 2, 1], k + [0, 3, 2]]), U, "sides")
            n += float(L.sum())
        self.notes["pad_sides_m"] = int(n)

    @staticmethod
    def _split(rec):
        """the buffer's meshes with their own vertices (indices in the buffer run on)"""
        Vs, Fs, base = [], [], 0
        for V, F in zip(rec[0], rec[1]):
            V, F = np.asarray(V, float), np.asarray(F, np.int64)
            Vs.append(V)
            Fs.append(F - base)
            base += len(V)
        return Vs, Fs

    def parts(self, chunk_m=500.0, max_verts=60000):
        out = []
        try:
            self.pad_sides()
        except Exception as e:  # noqa
            print("pad sides failed:", e)
        try:
            road_k, road_z = self._road_cells()
        except Exception as e:  # noqa
            print("road cells failed:", e)
            road_k = None
        n_cut = 0
        import trackcfg as TCp_
        fuel_ = bool(TCp_.T.get("fuel_stations"))
        rbs_ = (self.S or {}).get("rbs") or []
        RB_OK = ("det_asphalt", "det_paint", "det_lawn", "det_concrete", "det_sg_yield", "det_sg_r_roundabout",
                 "det_signback", "det_metal")
        # the road network's own rim and wear: drawn on the outline itself (the kerbs round the rings were cut to bits: a gap)
        RB_EDGE = ("det_kerb", "det_edge", "det_street", "det_street_old", "det_patch", "det_pothole", "det_iron")
        for mat, group in list(self.g.buf):
            Vs, Fs, UVs = self.g.buf.pop((mat, group))[:3]
            V = np.vstack(Vs)
            F = np.vstack(Fs)
            UV = np.vstack(UVs)
            if group == "sides":                              # (the pads' side faces: part of the surface)
                rb_, rk_, gr_ = [], None, "vis"
            else:
                rb_, rk_, gr_ = rbs_, road_k, group
            if rb_ and group != "road" and len(F):
                # a roundabout is clear: on its ring, mouths and island only its own island (lawn, kerb inside
                # r_in + 0.5), its paint, and its signs (which stand outside the outline). The loop's guardrails,
                # delineators, fences, posts, footpaths that followed the old line cross it otherwise.
                import roundabouts as RBM
                cen = V[F].mean(axis=1)[:, :2]
                bad = RBM.in_outline(self.S, cen, margin=0.4)
                if bad.any():
                    for rb in rbs_:
                        dc = np.hypot(cen[:, 0] - rb["c"][0], cen[:, 1] - rb["c"][1])
                        own = (mat in ("det_lawn", "det_concrete")) & (dc < rb["r_in"] + 0.5)
                        own |= mat in ("det_paint",) + RB_EDGE
                        bad &= ~own
                    if mat in ("det_sg_yield", "det_sg_r_roundabout", "det_signback"):
                        bad[:] = False
                    if bad.any():
                        n_cut += int(bad.sum())
                        F = F[~bad]
                        if not len(F):
                            continue
            if rk_ is not None and group != "road" and mat not in self.ON_ROAD_OK and len(F):
                # nothing stands on a carriageway: triangles over a road cell that reach down to < 3.8 m above
                # the road surface (walls, fences, posts, cars, kiosks) are cut; lamp arms and wires overhead stay
                cen = V[F].mean(axis=1)
                kk = (np.floor(cen[:, 0]).astype(np.int64) + 2 ** 20) * 2 ** 21 + (np.floor(cen[:, 1]).astype(np.int64) + 2 ** 20)
                pos = np.clip(np.searchsorted(road_k, kk), 0, len(road_k) - 1)
                on = road_k[pos] == kk
                bad = on & (V[F][:, :, 2].min(axis=1) < road_z[pos] + 3.8)
                # v101: a guardrail's or fence's 4 m piece whose middle is beside the road but whose end hangs over a lane
                if mat.startswith(("det_metal", "det_wood", "det_fence", "det_delineator")):
                    T_ = V[F]
                    hang_ = np.zeros(len(F), bool)
                    i_ = np.nonzero(~bad & (np.ptp(T_[:, :, :2], axis=1).max(1) > 1.2) & (np.ptp(T_[:, :, 2], axis=1) < 2.5))[0]
                    for u_, v_ in ((0.9, 0.05), (0.05, 0.9), (0.05, 0.05), (0.48, 0.48), (0.48, 0.04), (0.04, 0.48), (0.7, 0.2), (0.2, 0.7), (0.2, 0.1)):
                        p_ = T_[i_, 0] * (1 - u_ - v_) + T_[i_, 1] * u_ + T_[i_, 2] * v_
                        kk_ = (np.floor(p_[:, 0]).astype(np.int64) + 2 ** 20) * 2 ** 21 + (np.floor(p_[:, 1]).astype(np.int64) + 2 ** 20)
                        po_ = np.clip(np.searchsorted(road_k, kk_), 0, len(road_k) - 1)
                        in_ = (road_k[po_] == kk_) & (p_[:, 2] < road_z[po_] + 3.8) & (p_[:, 2] > road_z[po_] - 0.3)
                        for nb_ in (1, -1, 2 ** 21, -2 ** 21) if mat.startswith("det_metal") else ():      # (a metre in from the edge: a rail along the edge stays whole)
                            in_ &= road_k[np.clip(np.searchsorted(road_k, kk_ + nb_), 0, len(road_k) - 1)] == kk_ + nb_
                        hang_[i_] |= in_
                    for q_ in np.nonzero(hang_)[0]:                 # (the rail in a narrow median has both lanes' cells round it)
                        bad[q_] = not self.in_median(float(cen[q_, 0]), float(cen[q_, 1]))
                if self.kerb_net() and mat.startswith(("det_wood", "det_metal", "det_fence", "det_stone", "det_glass", "det_sg_", "det_signback", "det_rs", "det_delineator", "det_wall", "det_bld", "det_socle", "det_roof", "det_door")):
                    # v102: thin things slipped between the 1 m cells (posts, graves, rail ends): the network's outline itself, at the road's own height
                    import roadnet as NETq_
                    T_ = V[F]
                    q_ = np.nonzero(~bad)[0]
                    fq_ = np.asarray(NETq_.field_at(self.S, cen[q_, :2]))
                    q_ = q_[fq_ < (-0.9 if mat.startswith(("det_wall", "det_bld", "det_socle", "det_roof", "det_door")) else -0.3)]
                    if len(q_):
                        lot_ = np.zeros(len(q_), bool)
                        for lt_ in self.S.get("lots") or ():
                            in2_ = np.nonzero(((cen[q_, :2] > lt_["P"].min(0) - 1) & (cen[q_, :2] < lt_["P"].max(0) + 1)).all(1) & ~lot_)[0]
                            if len(in2_):
                                lot_[in2_[np.asarray(NETq_.poly_sdf(cen[q_[in2_], 0], cen[q_[in2_], 1], lt_["P"])) < 0.5]] = True
                        q_ = q_[~lot_]
                    if len(q_):
                        zr_ = np.asarray(NETq_.surface(self.S, cen[q_, :2])) - float(self.c.get("base", 0.0))
                        zl_ = T_[q_][:, :, 2].min(1)
                        k2_ = (zl_ < zr_ + (3.0 if mat.startswith(("det_wall", "det_bld", "det_socle", "det_roof", "det_door")) else 3.8)) & (T_[q_][:, :, 2].max(1) > zr_ - 0.5)
                        for e_ in q_[k2_]:
                            if not mat.startswith("det_metal") or not self.in_median(float(cen[e_, 0]), float(cen[e_, 1])):
                                bad[e_] = True
                if bad.any():
                    if mat in ("det_concrete", "det_lawn"):   # (a roundabout island's kerb stands on the ring's edge: most of it was cut, and spikes out of its lawn)
                        for rb in rbs_:
                            bad &= np.hypot(cen[:, 0] - rb["c"][0], cen[:, 1] - rb["c"][1]) > rb["r_in"] + 0.05
                    if bad.any():
                        n_cut += int(bad.sum())
                        F = F[~bad]
                        if not len(F):
                            continue

            if fuel_ and group != "road" and (mat not in self.ON_ROAD_OK or mat == "det_car") and mat != "det_wire" and len(F):
                # ... nor on a fuel station's forecourt or lanes, at any height but the wires (mapped lamps, fences)
                import fuel as FU_
                bad = FU_.on_forecourt(V[F].mean(axis=1), 1.0)
                if bad.any():
                    n_cut += int(bad.sum())
                    F = F[~bad]
                    if not len(F):
                        continue
            cen = V[F].mean(axis=1)[:, :2]
            cell = np.floor(cen / chunk_m).astype(np.int64)
            keys, inv = np.unique(cell, axis=0, return_inverse=True)
            inv = inv.ravel()
            for ci in range(len(keys)):
                sel = np.where(inv == ci)[0]
                # vertex limit
                start = 0
                while start < len(sel):
                    part = sel[start:start + max_verts // 3]
                    f = F[part]
                    used, loc = np.unique(f, return_inverse=True)
                    out.append(dict(mat=mat, group=gr_, V=V[used], F=loc.reshape(-1, 3), UV=UV[used]))
                    start += max_verts // 3
        self.notes["triangles_cut_off_roads"] = n_cut
        return out


# =========================================================================================== OSM -> local
def collect(elements, to_local):
    """split the raw OSM elements into the lists the builder needs, in local metres"""
    def line_of(el):
        g = el.get("geometry") or []
        pts = [(p["lon"], p["lat"]) for p in g if p]
        if not pts:
            return None
        x, y = to_local(np.array([p[0] for p in pts]), np.array([p[1] for p in pts]))
        return np.c_[x, y]

    def node_xy(el):
        x, y = to_local(np.array([el["lon"]]), np.array([el["lat"]]))
        return float(x[0]), float(y[0])
    out = dict(buildings=[], residential=[], places=[], stops=[], shelters=[], power=[], items=[], fences=[],
               ways=[], bridges=[], tree_rows=[], tree_nodes=[], ditches=[], streams=[], lots=[])
    for el in elements:
        t = el.get("tags", {})
        if el["type"] == "way":
            L = line_of(el)
            if L is None or len(L) < 2:
                continue
            closed = len(L) >= 4 and np.allclose(L[0], L[-1])
            if "building" in t and closed:
                out["buildings"].append(dict(poly=L[:-1], tags=t, id=el["id"]))
            if t.get("landuse") == "residential" and closed:
                out["residential"].append(L[:-1])
            if t.get("power") == "minor_line" or (t.get("power") == "line" and not _hv(t)):
                out["power"].append(L)
            if TC.T.get("main_roads") and t.get("wall") == "noise_barrier":
                out.setdefault("noise_walls", []).append(L)
            elif t.get("barrier") in ("fence", "wall", "hedge") and not closed:
                out["fences"].append(L)
            if "highway" in t:
                out["ways"].append(dict(line=L, tags=t))
                if t.get("bridge") == "yes":
                    out["bridges"].append(dict(line=L, tags=t))
            if t.get("natural") == "tree_row":
                out["tree_rows"].append(L)
            if t.get("waterway") in ("ditch", "drain"):
                out["ditches"].append(L)
            if t.get("waterway") in ("stream", "river", "canal"):
                out["streams"].append(L)
            if closed and t.get("amenity") in ("parking", "fuel", "bus_station") and "building" not in t:
                out["lots"].append(dict(poly=L[:-1], tags=t))
            if t.get("amenity") == "shelter" and closed:
                out["shelters"].append(tuple(L[:-1].mean(0)))
        elif el["type"] == "relation":
            if t.get("landuse") == "residential":
                for m in el.get("members", []):
                    if m.get("role") == "outer" and m.get("geometry"):
                        pts = [(g["lon"], g["lat"]) for g in m["geometry"] if g]
                        x, y = to_local(np.array([p[0] for p in pts]), np.array([p[1] for p in pts]))
                        if len(x) >= 4:
                            out["residential"].append(np.c_[x, y])
        elif el["type"] == "node":
            if t.get("place") in ("village", "hamlet", "town"):
                out["places"].append((t.get("name", ""), node_xy(el)))
            if t.get("highway") == "bus_stop":
                out["stops"].append(node_xy(el))
            if t.get("amenity") == "shelter":
                out["shelters"].append(node_xy(el))
            if t.get("historic") == "wayside_cross":
                out["items"].append(("cross",) + node_xy(el))
            if t.get("historic") == "memorial":
                out["items"].append(("memorial",) + node_xy(el))
            if t.get("natural") == "tree":
                out["tree_nodes"].append(node_xy(el))
    return out


def town_mask(x, y, buildings, radius=70.0, thr=18, every=5):
    """centre-line samples in a dense built-up area (Zirc centre): >= thr buildings within radius. (N,) bool"""
    N = len(x)
    if not buildings:
        return np.zeros(N, bool)
    C = np.array([np.asarray(b["poly"]).mean(0) for b in buildings])
    cell = radius
    grid = {}
    for k, (a_, b_) in enumerate(C):
        grid.setdefault((int(a_ // cell), int(b_ // cell)), []).append(k)
    out = np.zeros(N, bool)
    for i in range(0, N, every):
        cx, cy = int(x[i] // cell), int(y[i] // cell)
        ks = [k for dx in (-1, 0, 1) for dy in (-1, 0, 1) for k in grid.get((cx + dx, cy + dy), ())]
        if ks and int((np.hypot(C[ks, 0] - x[i], C[ks, 1] - y[i]) < radius).sum()) >= thr:
            out[i:i + every] = True
    # close small gaps, drop specks (< 150 m)
    from itertools import groupby
    k = 0
    runs = [(v, len(list(g))) for v, g in groupby(out)]
    res = np.zeros(N, bool)
    for v, l in runs:
        if v and l * 2.0 >= 150.0:
            res[k:k + l] = True
        k += l
    return res


def bridge_runs(bridges, nearest, stretch, N, hw):
    """centre-line sample ranges where an OSM bridge carries the main road"""
    runs = []
    for b in bridges:
        P = b["line"]
        if b["tags"].get("highway") not in ("primary", "secondary", "tertiary", "unclassified", "residential", "trunk"):
            continue
        res = [nearest(px, py) for px, py in P]
        if max(d for _, d in res) > hw + 2.0:
            continue
        idx = sorted(i for i, _ in res)
        if not stretch[idx[0]]:
            continue
        runs.append((idx[0], idx[-1]))
    return runs


def build(ctx, elements, mly_feats=None):
    to_local = ctx["to_local"]
    data = collect(elements, to_local)
    B = DetailBuilder(ctx)
    B.village_runs(data["residential"], data["places"], [b["poly"] for b in data["buildings"]])
    junctions = B.side_roads(data["ways"])
    street = sorted(i for i, h in junctions if h in ("residential", "unclassified", "tertiary", "living_street"))
    major = []
    for i in street:                                   # one sign pair per junction area (40 m apart at least)
        if not major or (i - major[-1]) * ctx["step"] > 40:
            major.append(i)
    all_j = sorted(set(i for i, _ in junctions))
    mly_local, zebra_xy = [], []
    if mly_feats:
        lo = np.array([f[1] for f in mly_feats]); la = np.array([f[2] for f in mly_feats])
        X, Y = to_local(lo, la)
        mly_local = [(f[0], float(a), float(b)) for f, a, b in zip(mly_feats, X, Y)]
        kinds = {"light": [], "limit": [], "curve": [], "chevron": [], "priority": []}
        for v, a, b in mly_local:
            if not v:
                continue
            i_, d_ = B.nearest(a, b)
            if d_ > 25:
                continue
            if v.startswith("object--street-light"):
                kinds["light"].append(i_)
            elif v.startswith("regulatory--maximum-speed-limit"):
                kinds["limit"].append(i_)
            elif v.startswith(("warning--curve", "warning--double-curve")):
                kinds["curve"].append(i_)
            elif v.startswith("complementary--chevron"):
                kinds["chevron"].append(i_)
            elif v.startswith("regulatory--priority-road"):
                kinds["priority"].append(i_)
            elif v.startswith("marking--discrete--crosswalk-zebra") and d_ < B.hw + 3.0:
                zebra_xy.append(np.array([B.cx[i_], B.cy[i_]]))
        B.mly = {k_: np.array(v_, np.int64) for k_, v_ in kinds.items()}
    B.houses(data["buildings"])
    town = ctx.get("town")
    if town is None:
        town = town_mask(B.cx, B.cy, data["buildings"])
    B.street_lamps(town)
    B.street_trees(town)
    B.curve_signs()
    import landmarks as LM
    LM.build_extras(B, elements, to_local, extra_cross=zebra_xy)
    if ctx.get("town_extras"):
        import town_extras as TE
        TE.build(B, elements, data["ways"], ctx.get("area_elements"), to_local, mly_local, ctx.get("track_cfg"),
                 open_streets=B.S is not None)
    if ctx.get("water") is not None:
        import water as WT
        WT.build(B, ctx["water"])
    if B.S is not None:
        import streets as ST
        ST.build(B, B.S, ctx["near_loop"])
        B.bld_xy = np.array([np.mean(np.asarray(b_["poly"], float), axis=0)[:2] for b_ in data["buildings"]]).reshape(-1, 2)
        ST.furniture(B, B.S, ctx["near_loop"])
        try:
            ST.deck(B, B.S, ctx["near_loop"])                 # road bridges over a street in a cutting
            import bridges_auto as BA_
            BA_.build(B, B.S, ctx.get("railway"))             # the decks from OSM, with their physics
            BA_.loop_decks(B, ctx.get("streets") or {}, log=lambda *a_: print("[track]", *a_))   # v101: the loop over itself
            ST.median_rails(B, B.S)                           # dual carriageways: a guardrail down the median
            import mainroads as MRg_
            if MRg_.on():                                      # v103: measured rails AND the rules (rails.py)
                import rails as RL_
                RL_.build(B, B.S)
            elif ctx.get("survey_rails"):                      # the guardrails where they really stand (survey)
                ST.survey_guardrails(B, B.S, ctx["survey_rails"])
            else:
                ST.country_guardrails(B, B.S)                 # bends and embankments of the country roads
        except Exception as e:  # noqa
            import traceback
            print("[track] road bridges failed:", e)
            traceback.print_exc()
        try:
            import landmarks_v100 as LV_                  # fire tower, castle walls, the viaduct's arches
            LV_.build(B, ctx.get("area_elements") or elements, to_local)
            import landmarks_bakony as LB_                # the walls of Kinizsi's castle
            LB_.build(B, ctx.get("area_elements") or elements, to_local)
        except Exception as e:  # noqa
            import traceback
            print("[track] v100 landmarks failed:", e)
            traceback.print_exc()
        try:
            import ajka_landmarks as AL_
            B.g.far = True
            AL_.build_extras(B, ctx.get("area_elements") or elements, to_local)
            B.g.far = False
        except Exception as e:  # noqa
            import traceback
            print("[track] ajka landmark extras failed:", e)
            traceback.print_exc()
        try:
            import trackcfg as TCf_
            if TCf_.T.get("fuel_stations"):
                import fuel as FU_
                FU_.build(B, TCf_.T["fuel_stations"])          # the real fuel stations (v91)
        except Exception as e:  # noqa
            import traceback
            print("[track] fuel stations failed:", e)
            traceback.print_exc()
        try:
            import towers as TW
            import trackcfg as TCt_
            tw_ = TW.collect(ctx.get("area_elements") or elements, to_local, TCt_.T.get("radio_towers") or ())
            B.g.far = True
            TW.build(B, tw_)
            B.g.far = False
        except Exception as e:  # noqa
            import traceback
            print("[track] radio towers failed:", e)
            traceback.print_exc()
        try:
            ST.side_paths(B, B.S, ctx["near_loop"])          # cycle paths beside the carriageways, behind a kerb
        except Exception as e:  # noqa
            import traceback
            print("[track] side paths failed:", e)
            traceback.print_exc()
        import city as CT
        CT.build(B, elements, ctx.get("area_elements"), to_local, data["buildings"])
        try:
            import trafi as TRF_                          # VEDA gates and speed cameras (v100)
            TRF_.build(B, ctx.get("area_elements") or elements, to_local)
        except Exception as e:  # noqa
            import traceback
            print("[track] speed cameras failed:", e)
            traceback.print_exc()
        import works as WK
        WK.pipelines(B, ctx.get("area_elements") or elements, to_local)
        WK.springs(B, ctx.get("area_elements") or elements, to_local)
        try:
            import places as PL
            if PL.STATE:
                PL.build_extras(B)                        # garages, the yard (places.py)
            import trackcfg as TC_
            import carmodels as CMD
            mc_ = TC_.T.get("my_cars") or ()
            if isinstance(mc_, dict) and mc_.get("at") == "garages":   # the driver's own cars, where they told
                spots_ = PL.car_spots(list(mc_["cars"]))
            else:
                spots_ = [(k_, x_, y_, math.radians(float(a_))) for k_, x_, y_, a_ in mc_]
            for key_, x_, y_, yaw_ in spots_:
                CMD.place(B, key_, (float(x_), float(y_)), float(yaw_))
                B.notes["my_cars"] = B.notes.get("my_cars", 0) + 1
        except Exception as e:  # noqa
            import traceback
            print("[track] places extras failed:", e)
            traceback.print_exc()
        if B.S.get("rbs"):
            import roundabouts as RBM
            RBM.build(B, B.S)
    if ctx.get("railway"):
        import railway as RW
        RW.build(B, ctx["railway"], ctx.get("base", 0.0))
    lm = ctx.get("landmarks") or {}
    gates = [to_local(np.array([q[0] for q in t["ring"]]), np.array([q[1] for q in t["ring"]])) for t in lm.get("towers", [])]
    for k, c in enumerate(lm.get("castles", [])):
        X, Y = to_local(np.array([q[0] for q in c["ring"]]), np.array([q[1] for q in c["ring"]]))
        g = np.c_[gates[k][0], gates[k][1]] if k < len(gates) else None
        B.g.far = True
        B.castle(np.c_[X, Y], g)
        B.g.far = False
    B.village_signs()
    B.bus_stops(data["stops"], data["shelters"])
    try:                                                              # v93: bus stops and km stones of the open world
        if B.S is not None and ctx.get("area_elements"):
            import roadside93 as RS93
            RS93.bus_stops(B, ctx["area_elements"], to_local)
            RS93.km_stones(B)
    except Exception as e:  # noqa
        import traceback
        print("[track] roadside93 skipped:", e)
        traceback.print_exc()
    B.priority_signs(major)
    B.delineators(all_j)
    B.guardrails(bridge_runs(data["bridges"], B.nearest, B.stretch, B.N, B.hw), data["streams"])
    B.power_lines(data["power"])
    try:                                                              # the open world: the lines of the whole area
        extra_pw_ = []
        have_ = {tuple(np.round(l_[0]).astype(int)) for l_ in data["power"] if len(l_)}
        for el_ in ctx.get("area_elements") or ():
            t_ = el_.get("tags", {})
            if el_.get("type") != "way" or t_.get("power") not in ("minor_line", "line") or not el_.get("geometry"):
                continue
            g_ = [p_ for p_ in el_["geometry"] if p_]
            if len(g_) < 2:
                continue
            xx_, yy_ = to_local(np.array([p_["lon"] for p_ in g_]), np.array([p_["lat"] for p_ in g_]))
            L_ = np.c_[np.ravel(xx_), np.ravel(yy_)]
            if tuple(np.round(L_[0]).astype(int)) in have_:
                continue
            if t_.get("power") == "line" and _hv(t_):
                continue                                              # (the high-voltage lines are the pylons')
            extra_pw_.append(L_)
        if extra_pw_:
            B.power_lines(extra_pw_)
    except Exception as e:  # noqa
        print("[track] open-world power lines skipped:", e)
    if mly_local:
        B.mapillary(mly_local)
    if ctx.get("mly_open") and B.S is not None:
        B.mapillary_open(ctx["mly_open"])
    try:
        B.mly_pole_lines()
    except Exception as e:  # noqa
        print("[track] mapillary pole lines skipped:", e)
    import signplan as SPf_
    SPf_.flush(B)
    B.crosses_memorials(data["items"])
    B.fences(data["fences"])
    B.noise_walls(data.get("noise_walls") or ())
    B.garden_trees(data["buildings"], data["tree_rows"], data["tree_nodes"], [b["poly"] for b in data["buildings"]])
    if ctx.get("area_elements"):
        try:                                                          # v98: crosses, stands, wells, bales, log piles ...
            import roadside98 as RS98
            RS98.build(B, ctx["area_elements"], to_local, ctx.get("lu"), data["items"])
        except Exception as e:  # noqa
            import traceback
            print("[track] roadside98 failed:", e)
            traceback.print_exc()
    return B.parts(), B.extra_trees, B.notes, (getattr(B, "sign_names", []), getattr(B, "mly_sign_keys", []))


def ditch_plan(ctx, elements):
    """Where the roadside ditches go, per centre-line sample and side (column 0 = right / -n, 1 = left / +n).
    Outside villages: both sides (Hungarian rural roads). Inside villages: only where OSM maps a ditch.
    Interrupted at side-road mouths (culverts), OSM bridges and bus stops."""
    data = collect(elements, ctx["to_local"])
    B = DetailBuilder(ctx)
    B.village_runs(data["residential"], data["places"], [b["poly"] for b in data["buildings"]])
    N, step, hw = B.N, ctx["step"], B.hw
    mask = np.zeros((N, 2), bool)
    base = B.stretch & ~B.inside_village
    mask[:, 0] = base
    mask[:, 1] = base
    col = lambda side: 0 if side < 0 else 1

    def mark(i, c, half_m, value):
        k = int(half_m / step)
        idx = (np.arange(i - k, i + k + 1)) % N
        mask[idx, c] = value
    n_osm = 0
    for P in data["ditches"]:                          # OSM ditches next to the road (also inside villages)
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        hit = False
        for t in np.arange(0, L[-1] + 0.1, 4.0):
            px, py = np.interp(t, L, P[:, 0]), np.interp(t, L, P[:, 1])
            i, d = B.nearest(px, py)
            if B.stretch[i] and d < hw + 9.0:
                mark(i, col(B.side_of_road(i, px, py)), 3.0, True)
                hit = True
        n_osm += hit
    n_cut = 0
    for w in data["ways"]:                             # side-road mouths: the ditch runs through a culvert
        if w["tags"].get("highway") not in ("tertiary", "unclassified", "residential", "living_street", "service",
                                           "track", "secondary", "primary"):
            continue
        P = w["line"]
        d = np.array([B.nearest(px, py)[1] for px, py in P])
        if d.min() > 8.0 or np.mean(d < 6.0) > 0.5:
            continue
        k0 = int(np.argmin(d))
        i, _ = B.nearest(*P[k0])
        far = P[-1] if k0 < len(P) / 2 else P[0]
        mark(i, col(B.side_of_road(i, *far)), 9.0, False)
        n_cut += 1
    if ctx.get("town_extras"):                         # roundabouts, junction arms, parallel carriageways: no ditch
        import town_extras as TE
        for i, side in TE.ditch_blockers(B, data["ways"], elements, ctx["to_local"]):
            mark(i, col(side), 5.0, False)
    for i0, i1 in bridge_runs(data["bridges"], B.nearest, B.stretch, N, hw):
        for c in (0, 1):
            mark((i0 + i1) // 2, c, (i1 - i0) * step / 2 + 12.0, False)
    for px, py in data["stops"]:
        i, d = B.nearest(px, py)
        if d < 40:
            mark(i, col(B.side_of_road(i, px, py) if d > 1 else -1), 15.0, False)
    stats = dict(osm_ditches=n_osm, culverts=n_cut, ditch_km=round(mask.sum() * step / 1000.0, 1))
    return mask, stats


# material definitions for the builder / kn5 writer: name -> (diffuse stem, normal stem or None)
def materials(sign_names, mly_sign_keys=()):
    m = {}
    for k in mly_sign_keys:
        m["det_sg_" + k] = ("det_sg_%s_diff" % k, None)
    m["det_rock"] = ("rock_diff", "rock_nrm")                  # Csesznek castle crag (terrain rock scan)
    for k in ("wall_white", "wall_beige", "wall_yellow", "roof_clay", "roof_clay2", "roof_grey", "roof_iron", "wood",
              "concrete", "socle", "stone"):
        m["det_" + k] = ("det_%s_diff" % k, "det_%s_nrm" % k)
    for k in ("metal", "window", "door", "delineator", "busstop", "priority", "wire", "signback",
              "paint", "sign_crossing", "clad_red", "clad_blue", "clad_grey", "shop_tesco", "glass", "sign_bufe",
              "sign_busstation", "fuel_band", "red_brick", "ballast", "ballast_old", "rail", "rail_rust", "rail_x", "red_light", "white_light",
              "sign_rail", "sign_rail_nb", "andrew", "xing_panel", "xing_red", "xing_white", "xing_black", "xing_yellow",
              "rail_cd1", "rail_cd2", "rail_cd3", "chevron_l", "chevron_r", "warn_curve_l", "warn_curve_r", "limit60", "adboard",
              "window_lit", "lamp", "car"):
        m["det_" + k] = ("det_%s_diff" % k, None)
    import ajka_landmarks as AL_
    for k in AL_.MATS:
        m["det_" + k] = ("det_%s_diff" % k, None)
    import landmarks as LM
    for nm, _, _ in LM.SHOPS:
        m["det_shop_" + DT.slugify(nm)] = ("det_shop_%s_diff" % DT.slugify(nm), None)
    import house_palette as HP
    for i in range(len(HP.WALLS)):
        m["det_wall_c%d" % i] = ("det_wall_c%d_diff" % i, "det_wall_white_nrm")
    for i in range(len(HP.ROOFS)):
        m["det_roof_c%d" % i] = ("det_roof_c%d_diff" % i, "det_roof_clay_nrm")
    m["det_asphalt"] = ("det_asphalt_diff", "det_asphalt_nrm")
    m["det_street"] = ("det_street_diff", "det_street_nrm")
    m["det_street_old"] = ("det_street_old_diff", "det_street_nrm")   # the back roads (wear.py)
    m["det_pothole"] = ("det_pothole_diff", None)
    m["det_patch"] = ("det_patch_diff", None)      # the one-piece street network (roadnet.py)
    m["det_kerb"] = ("det_concrete_diff", "det_concrete_nrm")    # kerb stones and worn road edges of the street network
    m["det_edge"] = ("det_edge_diff", "shoulder_nrm")              # worn edge of the streets without kerbs (junctions.make_textures)
    m["det_water"] = ("det_water_diff", "det_water_nrm")         # lakes and streams (water.py)
    m["det_mud"] = ("det_mud_diff", None)
    m["det_paver"] = ("det_paver_diff", None)                    # sidewalks of the main streets
    import places as PL
    for k in PL.MATERIALS:                                     # Szent Istvan u. 59, Kele u. 15 (places.py)
        m[k] = ("%s_diff" % k, None)
    import carmodels as CMD
    for k in CMD.MATERIALS:                                    # the driver's own cars (carmodels.py)
        m[k] = ("%s_diff" % k, None)
    m["det_rs"] = ("det_rs_diff", None)                        # roadside things (roadside98.py)
    import bld as BDm
    for k in BDm.MATERIALS:                                    # the buildings' atlas (bld.py)
        m[k] = ("det_bld_diff" if k == "det_bld" else "det_bldlit_diff", None)
    for k in ("red", "blue", "grey"):
        m["det_clad_" + k] = ("det_clad_%s_diff" % k, "det_clad_nrm")
    import fuel as FUm
    for k in FUm.MATERIALS:                                    # the fuel stations (fuel.py)
        m[k] = ("%s_diff" % k, None)
    import fences as FNm
    for k in FNm.MATERIALS:                                    # cut-out fence panels (fences.py)
        m[k] = ("%s_diff" % k, None)
    m["det_iron"] = ("det_iron_diff", None)                      # drain grates, manhole covers (junctions.py)
    m["det_lawn"] = ("grass_diff", "grass_nrm")                # roundabout islands (the terrain's grass scan)
    # open-world town roads: lane markings on the main roads, edge lines on roundabout rings (city.py makes them)
    m["det_streetm"] = ("det_streetm_diff", "det_streetm_nrm")
    m["det_streetr"] = ("det_streetr_diff", "det_streetr_nrm")
    import city as CT
    for k in CT.MATERIALS:
        m[k] = ("%s_diff" % k, None)
    m["det_gravel"] = ("shoulder_diff", "shoulder_nrm")        # farm / service tracks (the gravel shoulder scan)
    m["det_track"] = ("forest_diff", "forest_nrm")
    for nm in sign_names:
        s = DT.slugify(nm)
        m["det_sign_" + s] = ("det_sign_%s_diff" % s, None)
        m["det_signend_" + s] = ("det_signend_%s_diff" % s, None)
    return m
