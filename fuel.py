# -*- coding: utf-8 -*-
"""the fuel stations (v91): every real station on the map with its forecourt, lanes, canopy, pumps and shop

patch()      the OSM data as the build reads it: the mapped station (nodes, canopy / shop outlines, its lanes) goes, the
             forecourt comes in as one amenity=fuel area and the lanes as service ways, so roadnet.py draws them as ONE
             smooth surface with the streets.
build()      the station itself, all in det_fs* materials (DetailBuilder.parts cuts everything else off the forecourt).
clear_mask() no trees on the forecourts and lanes.
The sites themselves: fuel_sites.py, the textures: fuel_tex.py. (c) OpenStreetMap contributors, ODbL.
"""
import math

import numpy as np

from fuel_sites import SITES

ORIGIN = (689700.0, 5220500.0)            # UTM 33N of the map's local origin
ID0 = 9100000000
MATERIALS = ["det_fs", "det_fs_paver"]


# ------------------------------------------------------------------------------------------------- geometry
def _pt(n, p):
    s = SITES[n]
    q = np.atleast_2d(np.asarray(p, float))
    r = np.c_[q, np.ones(len(q))] @ s["aff"] + np.asarray(s["at"], float) + np.asarray(s.get("shift", (0, 0)), float)
    return r if np.ndim(p) == 2 else r[0]


def _scale():
    try:
        import trackcfg as TC
        return float(TC.T.get("width_scale", 1.0))
    except Exception:  # noqa
        return 1.0


def polys(n):
    return [_pt(n, SITES[n]["poly"])]


def lanes(n):
    """[(points, width m, oneway, class)]"""
    return [(_pt(n, w[0]), w[1], w[2], w[3] if len(w) > 3 else "service") for w in SITES[n].get("ways", ())]


def _axes(a):
    return np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])


def _rect(c, yaw, l, w):
    """corners, counter-clockwise; yaw in degrees"""
    u, v = _axes(math.radians(yaw))
    return np.array([c + u * l / 2 * i + v * w / 2 * j for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))])


def rects(n):
    s = SITES[n]
    out = []
    for k in ("canopy", "shop"):
        if s.get(k):
            c, l, w, yaw = s[k][:4]
            out.append(_rect(_pt(n, c), yaw, l, w))
    for c, l, w, yaw in s.get("extra", ()):
        out.append(_rect(_pt(n, c), yaw, l, w))
    return out


def rows(n):
    """the pump islands: [(end, end)]"""
    s = SITES[n]
    out = []
    u, v = _axes(math.radians(s["canopy"][3]))
    c, l = _pt(n, s["canopy"][0]), s["canopy"][1]
    u0, u1 = s.get("row_u", (-l * .36, l * .36))
    for r in s["rows"]:
        out.append((c + u * u0 + v * r, c + u * u1 + v * r))
    for c2, l2, _, y2 in s.get("extra", ()):
        u, v = _axes(math.radians(y2))
        q = _pt(n, c2)
        out.append((q - u * l2 * .33, q + u * l2 * .33))
    return out


def plan(n):
    """for bridges/fuel_over.py: [(colour, polyline)]"""
    out = [((0, 255, 255), np.r_[r, r[:1]]) for r in rects(n)]
    for P, w, _, _ in lanes(n):
        t = np.gradient(P, axis=0)
        t /= np.hypot(*t.T)[:, None] + 1e-9
        nn = np.c_[-t[:, 1], t[:, 0]] * w / 2
        out += [((255, 0, 255), P + nn), ((255, 0, 255), P - nn)]
    for h in SITES[n].get("holes", ()):
        h = _pt(n, h)
        out.append(((0, 120, 0), np.r_[h, h[:1]]))
    out += [((255, 120, 0), np.array(r)) for r in rows(n)]
    p = _pt(n, SITES[n]["pylon"][0])
    out.append(((255, 255, 255), np.array([p - .8, p + .8])))
    return out


# ------------------------------------------------------------------------------------------------- the map data
def mine(osm_id):
    return osm_id is not None and ID0 <= int(osm_id) < ID0 + 10000


def _wid(n, k):
    return ID0 + list(SITES).index(n) * 100 + k


def holes(osm_id):
    n = list(SITES)[(int(osm_id) - ID0) // 100]
    return [_pt(n, h) for h in SITES[n].get("holes", ())]


_DROP = set(i for s in SITES.values() for i in s["drop"])


def _inside(x, y, P):
    r = False
    for (ax, ay), (bx, by) in zip(P, np.roll(P, -1, axis=0)):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            r = not r
    return r


def patch(data, name=""):
    if not data or "elements" not in data:
        return data
    from pyproj import Transformer
    import places
    fw = Transformer.from_crs(4326, __import__("trackcfg").CRS, always_xy=True)
    bw = Transformer.from_crs(__import__("trackcfg").CRS, 4326, always_xy=True)
    ats = np.array([s["at"] for s in SITES.values()], float)
    box = []
    for n, s in SITES.items():
        a, b = bw.transform(s["at"][0] + ORIGIN[0], s["at"][1] + ORIGIN[1])
        box.append((n, a, b, [r.mean(0) for r in rects(n)], polys(n)[0]))
    out, nd = [], 0
    for e in data["elements"]:
        t = e.get("tags") or {}
        if e.get("type") == "way" and e.get("id") in _DROP:
            nd += 1
            continue
        fuel = t.get("amenity") == "fuel"
        bld = e.get("type") == "way" and "building" in t
        if fuel or bld:
            g = [p for p in (e.get("geometry") or []) if p] or ([e] if "lat" in e else [])
            lo = sum(p["lon"] for p in g) / max(len(g), 1)
            la = sum(p["lat"] for p in g) / max(len(g), 1)
            hit = [b for b in box if abs(lo - b[1]) < .0016 and abs(la - b[2]) < .0011]
            if hit:
                X, Y = fw.transform([p["lon"] for p in g], [p["lat"] for p in g])
                Q = np.c_[X, Y] - ORIGIN
                c = Q.mean(0)
                if fuel and np.hypot(*(ats - c).T).min() < 70:
                    nd += 1
                    continue
                # the mapped canopy / shop (drawn 4-6 m beside the photo's)
                if bld and (any(np.hypot(*(c - r)) < 9.0 for r in hit[0][3]) or
                            any(_inside(q[0], q[1], hit[0][4]) for q in np.vstack([Q, c[None]]))):
                    nd += 1
                    continue
        out.append(e)
    if name == "osm_area.json":
        def ll(x, y):
            return bw.transform(np.asarray(x) + ORIGIN[0], np.asarray(y) + ORIGIN[1])
        k_ = _scale()
        for n in SITES:
            out.append(places._element(_wid(n, 0), polys(n)[0], {"amenity": "fuel", "bakony:fuel": n}, ll))
            for i, (P, w, ow, cls) in enumerate(lanes(n)):
                tg = {"highway": cls, "surface": "asphalt", "width": "%.2f" % (w / k_), "bakony:fuel": n}
                if ow:
                    tg["oneway"] = "yes"
                out.append(places._element(_wid(n, 1 + i), P, tg, ll, closed=False))
        print("[track] fuel stations: %d forecourts put in, %d mapped pieces replaced" % (len(SITES), nd))
    return dict(data, elements=out)


def clear_mask(X, Y):
    """points (trees, bushes) on a forecourt, a lane or under a canopy"""
    import roadnet as NET
    X, Y = np.asarray(X, float), np.asarray(Y, float)
    m = np.zeros(len(X), bool)
    for n, s in SITES.items():
        k = np.nonzero((np.abs(X - s["at"][0]) < 220) & (np.abs(Y - s["at"][1]) < 220))[0]
        if not len(k):
            continue
        d = np.full(len(k), np.inf)
        for P in polys(n) + rects(n):
            d = np.minimum(d, NET.poly_sdf(X[k], Y[k], P) - 2.5)
        for P, w, _, _ in lanes(n):
            z = np.zeros(len(P) - 1)
            d = np.minimum(d, NET._dist_segs(X[k], Y[k], P[:-1], P[1:], z, z, z)[0] - w / 2 - 2.5)
        m[k] |= d < 0
    return m


# ------------------------------------------------------------------------------------------------- building
from fuel_tex import BR, uv as _uv, sw as _sw  # noqa: E402

ACC = {"mol": "lime", "devecser": "red", "shell": "yellow", "omv": "green", "oil": "red", "avia": "red", "orlen": "red", "brenol": "blue"}


class _Site:
    def __init__(self, B, n):
        self.B, self.n, self.s = B, n, SITES[n]
        self.g = B.g

    def z(self, q):
        """the surface under a point: the forecourt's asphalt, else the ground"""
        import roadnet as NET
        B = self.B
        Q = np.asarray(q, float).reshape(1, 2)
        try:
            if NET.field_at(B.S, Q)[0] < 0.0:
                h = float(NET.height(B, B.S, Q)[0])
                if np.isfinite(h):
                    return h
        except Exception:  # noqa
            pass
        return B.ground(float(Q[0, 0]), float(Q[0, 1]))

    def f(self, q):
        import roadnet as NET
        return float(NET.field_at(self.B.S, np.asarray(q, float).reshape(1, 2))[0])

    def off_rects(self, q, m):
        import roadnet as NET
        return all(NET.poly_sdf([q[0]], [q[1]], R)[0] > m for R in rects(self.n))

    # primitives -----------------------------------------------------------------------------------------------
    def quad(self, pts, uv, group="vis", double=False):
        self.g.quad("det_fs", *[tuple(float(v) for v in p) for p in pts], uv=uv, group=group, double=double)

    def cq(self, pts, col, group="vis", double=False):
        self.quad(pts, (_sw(col),) * 4, group, double)

    def box(self, c, z, size, yaw, col, group="vis", bottom=False, front=None):
        """box on (x, y) at height z, size (along yaw, across, height), yaw in radians; front: atlas uv of the two
        faces across (+-v)"""
        u, v = _axes(yaw)
        a, b, h = size[0] / 2, size[1] / 2, size[2]
        c = np.asarray(c, float)

        def p(i, j, k):
            q = c + u * a * i + v * b * j
            return (q[0], q[1], z + h * k)
        fl = (_sw(col),) * 4
        for (i0, j0), (i1, j1), fr in (((-1, -1), (1, -1), 1), ((1, -1), (1, 1), 0), ((1, 1), (-1, 1), 1), ((-1, 1), (-1, -1), 0)):
            self.quad([p(i0, j0, 0), p(i1, j1, 0), p(i1, j1, 1), p(i0, j0, 1)], front if fr and front is not None else fl, group)
        self.quad([p(-1, -1, 1), p(1, -1, 1), p(1, 1, 1), p(-1, 1, 1)], fl, group)
        if bottom:
            self.quad([p(-1, 1, 0), p(1, 1, 0), p(1, -1, 0), p(-1, -1, 0)], fl, group)

    def tube(self, pts, r, col, group="vis", sides=6):
        pts = np.asarray(pts, float)
        d = np.gradient(pts, axis=0)
        d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
        # one reference direction, off every piece of the line
        ref = min(np.eye(3), key=lambda e: np.abs(d @ e).max())
        s1 = np.cross(d, ref)
        s1 /= np.maximum(np.linalg.norm(s1, axis=1, keepdims=True), 1e-9)
        s2 = np.cross(d, s1)
        an = np.linspace(0, 2 * math.pi, sides, endpoint=False)
        V = (pts[:, None] + r * (np.cos(an)[None, :, None] * s1[:, None] + np.sin(an)[None, :, None] * s2[:, None])).reshape(-1, 3)
        F = []
        for i in range(len(pts) - 1):
            for k in range(sides):
                a, b = i * sides + k, i * sides + (k + 1) % sides
                F += [[a, b, b + sides], [a, b + sides, a + sides]]
        self.g.add("det_fs", V, F, np.tile(_sw(col), (len(V), 1)), group)

    # canopy ---------------------------------------------------------------------------------------------------
    def fascia(self, R, z0, h, brand):
        """the brand's band round a canopy: the word at one end of every side, plain colour on"""
        y = 112 * BR.index(brand)
        for k in range(4):
            p0, p1 = R[k], R[(k + 1) % 4]
            if self.s.get("plain"):                                               # an unbranded canopy: no word, no stripe
                self.cq([(p0[0], p0[1], z0), (p1[0], p1[1], z0), (p1[0], p1[1], z0 + h), (p0[0], p0[1], z0 + h)], "white")
                self.cq([(p1[0], p1[1], z0 + h - .25), (p0[0], p0[1], z0 + h - .25), (p0[0], p0[1], z0 + h), (p1[0], p1[1], z0 + h)], "light")
                continue
            L = float(np.hypot(*(p1 - p0)))
            t = (p1 - p0) / L
            s, first = 0.0, True
            while s < L - 0.01:
                e = min(s + 9.0 * h, L)
                fr = (e - s) / (9.0 * h)
                x0 = 0 if first else 1024
                a, b = p0 + t * s, p0 + t * e
                self.quad([(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z0 + h), (a[0], a[1], z0 + h)],
                          _uv(x0, y, x0 + 1023 * fr, y + 111))
                s, first = e, False
            self.cq([(p1[0], p1[1], z0 + h - .25), (p0[0], p0[1], z0 + h - .25), (p0[0], p0[1], z0 + h), (p1[0], p1[1], z0 + h)], "light")

    def canopy(self, c, l, w, yaw, brand, h=1.0, clear=4.9):
        R = _rect(c, math.degrees(yaw), l, w)
        zu = max(self.z(q) for q in np.vstack([R, c[None]])) + clear
        self.fascia(R, zu, h, brand)
        self.cq([(q[0], q[1], zu + h - .25) for q in R], "light")
        self.cq([(q[0], q[1], zu) for q in R[::-1]], "white")
        u, v = _axes(yaw)
        nu, nv = max(2, int(l / 4.5)), max(2, int(w / 4.0))                     # recessed lamps
        for i in range(nu):
            for j in range(nv):
                q = c + u * (l * ((i + .5) / nu - .5)) + v * (w * ((j + .5) / nv - .5))
                self.cq([(x, y, zu - .03) for x, y in _rect(q, math.degrees(yaw), .9, .5)[::-1]], "lamp")
        for t in np.arange(-l / 2 + 1.5, l / 2 - .5, 1.5):                        # sheet joints of the ceiling
            self.cq([(x, y, zu - .015) for x, y in _rect(c + u * t, math.degrees(yaw), .05, w - .1)[::-1]], "grey")
        return zu

    def pump(self, q, z, yaw, brand):
        """one dispenser: displays on both long sides, nozzles, hoses, the brand's crest on top"""
        i = BR.index(brand)
        col = {"mol": "panel", "shell": "white"}.get(brand, "light")
        self.box(q, z, (1.05, .52, 1.95), yaw, col, "phys",
                 front=None if self.s.get("plain") else _uv(168 * i, 1664, 168 * i + 168, 2048, 3))
        self.box(q, z + 1.95, (1.12, .58, .16), yaw, ACC.get(brand, "yellow"))
        u, v = _axes(yaw)
        for sg in (-1, 1):
            for k in (-1, 0, 1):
                a, b, e = q + u * (.3 * k) + v * sg * .3, q + u * (.3 * k + .07) + v * sg * .44, q + u * (.36 * k) + v * sg * .34
                self.tube([(a[0], a[1], z + .72), (b[0], b[1], z + .3), (b[0] + .03, b[1], z + .22), (e[0], e[1], z + .5),
                           (e[0], e[1], z + 1.9)], .018, "hose", sides=4)
                self.box(a + v * sg * .05, z + .68, (.06, .1, .22), yaw, ("green", "blue", "black")[k + 1])

    def island(self, p0, p1, brand, zu, number):
        """a raised island: kerb with yellow noses, posts up to the canopy, crash hoops, pumps, bin, bucket"""
        L = float(np.hypot(*(p1 - p0)))
        yaw = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
        u, v = _axes(yaw)
        m = (p0 + p1) / 2
        zs = [self.z(m + u * t) for t in (-L / 2, 0.0, L / 2)]
        z, zt = min(zs), max(zs) + .14
        acc = ACC.get(brand, "yellow")
        self.box(m, z - .4, (L, 1.15, zt - z + .4), yaw, "curb", "phys")
        for e in (-1, 1):
            self.box(m + u * e * (L / 2 - .04), zt - .13, (.1, 1.17, .135), yaw, "yellowp")
            q = m + u * e * (L / 2 - .3)                                          # crash hoop
            a, b = q + v * .42, q - v * .42
            self.tube([(a[0], a[1], zt - .02), (a[0], a[1], zt + .75), (q[0], q[1], zt + .88), (b[0], b[1], zt + .75),
                       (b[0], b[1], zt - .02)], .045, "lime" if brand == "mol" else "yellow", "phys")
        two = L > 5.5
        posts = (-L / 2 + 1.0, L / 2 - 1.0) if two else (-L / 2 + 1.0,)
        col = {"mol": "grey", "shell": "white", "devecser": "white", "oil": "white"}.get(brand, "light")
        for t in posts:
            q = m + u * t
            self.box(q, z - .4, (.34, .34, zu - z + .42), yaw, col, "phys")
            self.box(q, zt, (.5, .42, 2.9) if brand in ("mol", "devecser") else (.4, .4, 1.1), yaw, acc)
            for sg in (-1, 1):                                                    # the pump's number
                a, b = q + v * sg * .23 - u * sg * -.14, q + v * sg * .23 + u * sg * -.14
                a, b = (b, a) if sg > 0 else (a, b)
                h0 = zt + (2.3 if brand in ("mol", "devecser") else .72)
                self.cq([(q[0] + v[0] * sg * .22 - u[0] * .13 * -sg, q[1] + v[1] * sg * .22 - u[1] * .13 * -sg, h0),
                         (q[0] + v[0] * sg * .22 + u[0] * .13 * -sg, q[1] + v[1] * sg * .22 + u[1] * .13 * -sg, h0),
                         (q[0] + v[0] * sg * .22 + u[0] * .13 * -sg, q[1] + v[1] * sg * .22 + u[1] * .13 * -sg, h0 + .3),
                         (q[0] + v[0] * sg * .22 - u[0] * .13 * -sg, q[1] + v[1] * sg * .22 - u[1] * .13 * -sg, h0 + .3)], "white")
        for t in ((-L / 2 + 2.4, L / 2 - 2.4) if two else (.5,)):
            self.pump(m + u * t, zt, yaw, brand)
        self.box(m, zt, (.36, .36, .85), yaw, acc, "phys")                        # bin, bucket with the wipers, extinguisher
        self.box(m + u * .5, zt, (.3, .3, .5), yaw, "blue")
        self.box(m - u * .5, zt, (.18, .18, .6), yaw, "red")

    # shop -----------------------------------------------------------------------------------------------------
    def shop(self, c, l, w, yaw, front, brand, floor_h=3.1):
        u, v = _axes(yaw)
        if front == 0:                                                           # the glass end (-u) becomes a long side
            yaw += math.pi / 2
            l, w = w, l
            u, v = _axes(yaw)
            front = 1
        R = _rect(c, math.degrees(yaw), l, w)
        zs = [self.z(q) for q in R]
        z, zlo = max(zs) + .04, min(zs) - .6
        top = z + floor_h
        wall = {"omv": "grey", "mol": "beige"}.get(brand, "white")
        if self.n == "nagyvazsony":
            wall = "panel"
        self.box(c, zlo, (l, w, top - zlo), yaw, wall, "phys")
        self.box(c, zlo, (l + .1, w + .1, z - zlo + .25), yaw, "grey")             # socle
        o = v * front
        fr = c + o * (w / 2)
        d = np.array([-o[1], o[0]])                                              # left to right seen from the front: n x up
        d = -d if False else d
        hl = l / 2

        def face(s0, s1, z0, z1, uv, out=.06):
            a, b = fr + d * s0 + o * out, fr + d * s1 + o * out
            # (d is +90 deg from o: seen from outside it runs right to left = counter-clockwise bottom edge)
            self.quad([(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)], uv)
        d = np.array([-o[1], o[0]])
        glass = _uv(1344, 1664, 1728, 1920)
        door0 = -1.1
        for a, b in ((-hl + .5, door0 - .1), (door0 + 2.3, hl - .5)):
            k_ = max(1, int(round((b - a) / 3.8)))
            for k in range(k_):
                face(a + (b - a) * k / k_, a + (b - a) * (k + 1) / k_, z + .35, z + 2.65, glass)
        face(door0, door0 + 2.2, z + .02, z + 2.65, _uv(1792, 896, 2016, 1344), .08)
        y = 112 * BR.index(brand)
        for k in range(4):                                                       # the band round the roof
            p0, p1 = R[k], R[(k + 1) % 4]
            mid = (p0 + p1) / 2
            n_ = (mid - c) / max(np.hypot(*(mid - c)), 1e-9)
            self.cq([(p1[0], p1[1], top + .3), (p0[0], p0[1], top + .3), (p0[0], p0[1], top + .6), (p1[0], p1[1], top + .6)], "light")
            if n_ @ o > .9:
                continue
            a, b = p0 + n_ * .06, p1 + n_ * .06
            self.quad([(a[0], a[1], top - .05), (b[0], b[1], top - .05), (b[0], b[1], top + .6), (a[0], a[1], top + .6)],
                      _uv(1024, y, 2047, y + 111))
        wl = min(9 * .75, l)
        face(-wl / 2, wl / 2, top - .1, top + .65, _uv(0, y, int(1023 * wl / 6.75), y + 111), .1)
        if l > wl + .1:
            face(-hl, -wl / 2, top - .1, top + .65, _uv(1024, y, 1500, y + 111), .1)
            face(wl / 2, hl, top - .1, top + .65, _uv(1024, y, 1500, y + 111), .1)
        self.cq([(q[0], q[1], top + .35) for q in R], "concrete")
        self.box(fr + o * .7, top - .4, (4.0, 1.4, .18), yaw, "white", bottom=True)   # a small roof over the door
        self.box(c + u * l * .2, top + .35, (1.6, 1.1, .9), yaw, "metal")
        self.box(c - u * l * .25, top + .35, (.9, .9, .6), yaw, "grey")
        for t, sz, rc, col in ((-hl + 1.0, (1.5, .75, 1.7), (1728, 1664, 1888, 1792), "blue"),      # ice, gas bottles
                               (hl - 1.3, (2.1, .7, 1.6), (1888, 1664, 2048, 1792), "metal")):
            q = fr + d * t + o * .5
            self.box(q, self.z(q) - .05, sz, yaw, col, "phys", front=_uv(*rc))
        for t in (door0 - .6, door0 + 2.8):                                       # bins by the door
            q = fr + d * t + o * .45
            self.box(q, self.z(q) - .05, (.4, .4, .95), yaw, "dark", "phys")
        if self.s.get("wash"):                                                   # the car wash at its end (Ajka, Fo ut)
            for e in (-1, 1):
                p = c + u * e * (hl + .07)
                r = v * e
                a, b = p - r * 2.2, p + r * 2.2
                self.cq([(a[0], a[1], z - .3), (b[0], b[1], z - .3), (b[0], b[1], z + 2.65), (a[0], a[1], z + 2.65)], "dark")
                self.quad([(a[0], a[1], z + 2.7), (b[0], b[1], z + 2.7), (b[0], b[1], z + 3.4), (a[0], a[1], z + 3.4)], _uv(1792, 1576, 2016, 1664))

    # round about ------------------------------------------------------------------------------------------------
    def clear_spot(self, q, m_road=1.1, m_rect=.9):
        """the nearest spot off the asphalt and the buildings"""
        q = np.asarray(q, float)
        for r in np.arange(0, 14, .5):
            for a in np.linspace(0, 2 * math.pi, 16, endpoint=False):
                p = q + r * np.array([math.cos(a), math.sin(a)])
                if self.f(p) > m_road and self.B.road_dist(float(p[0]), float(p[1])) > self.B.hw + m_road and self.off_rects(p, m_rect):
                    return p
        return None

    def pylon(self, q, yaw, brand, h=6.4):
        q = self.clear_spot(q, 1.4)
        if q is None:
            return
        i = BR.index(brand)
        z = self.z(q)
        self.box(q, z - .5, (2.0, .42, 1.0), yaw, "concrete", "phys")
        self.box(q, z + .5, (1.9, .34, h - .5), yaw, "light", "phys", front=_uv(224 * i, 896, 224 * i + 224, 1664))

    def lamp(self, q, aim):
        z = self.z(q)
        a = math.atan2(aim[1] - q[1], aim[0] - q[0])
        e = q + np.array([math.cos(a), math.sin(a)]) * .7
        self.tube([(q[0], q[1], z - .3), (q[0], q[1], z + 7.0)], .07, "metal", "phys")
        self.tube([(q[0], q[1], z + 7.0), (e[0], e[1], z + 7.15)], .05, "metal")
        self.box(e, z + 7.08, (.8, .3, .12), a, "dark")
        self.cq([(x, y, z + 7.07) for x, y in _rect(e, math.degrees(a), .7, .24)[::-1]], "lamp")

    def decal(self, P, col, lift=.03):
        self.cq([(x, y, self.z((x, y)) + lift) for x, y in P], col)

    def arrow(self, q, yaw):
        u, v = _axes(yaw)
        self.decal(_rect(q - u * .5, math.degrees(yaw), 2.2, .18), "paint")
        a, b, t = q + u * .6 + v * .45, q + u * .6 - v * .45, q + u * 1.8
        self.decal([b, t, t, a], "paint")

    def paving(self, c, l, w, yaw):
        """block paving under the canopy, 1.5 cm over the asphalt"""
        import roadnet as NET
        u, v = _axes(yaw)
        nu, nv = max(2, int(math.ceil(l / 1.25))), max(2, int(math.ceil(w / 1.25)))
        a, b = np.meshgrid(np.linspace(-l / 2, l / 2, nu + 1), np.linspace(-w / 2, w / 2, nv + 1))
        Q = c + a.ravel()[:, None] * u + b.ravel()[:, None] * v
        f = NET.field_at(self.B.S, Q)
        Z = np.full(len(Q), np.nan)
        on = f < 0
        if on.any():
            Z[on] = np.asarray(NET.height(self.B, self.B.S, Q[on]), float) + .015
        F = []
        for j in range(nv):
            for i in range(nu):
                k = [j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i]
                if (f[k] < -.15).all() and np.isfinite(Z[k]).all():
                    F += [[k[0], k[1], k[2]], [k[0], k[2], k[3]]]
        if F:
            self.g.add("det_fs_paver", np.c_[Q, np.where(np.isfinite(Z), Z, 0.0)], F, np.c_[a.ravel(), b.ravel()] / 2.0)

    def build(self):
        s, n = self.s, self.n
        brand = s["style"]
        c, l, w, yd = s["canopy"]
        c, yaw = _pt(n, c), math.radians(yd)
        u, v = _axes(yaw)
        self.paving(c, l + 1.0, w + 1.0, yaw)
        zu = self.canopy(c, l, w, yaw, brand, h=.8 if brand in ("oil", "omv", "devecser") else 1.0)
        R = rows(n)
        nr = len(s["rows"])
        for k, (a, b) in enumerate(R[:nr]):
            self.island(a, b, brand, zu, k)
            for sg in (-1, 1):                                                    # an arrow in each lane
                q = a - u * 3.2 + v * sg * 2.6
                if self.f(q) < -1.2 and self.f(q + u * 2) < -1.2:
                    self.arrow(q, yaw)
        for k, (c2, l2, w2, y2) in enumerate(s.get("extra", ())):
            q, a = _pt(n, c2), math.radians(y2)
            self.paving(q, l2, w2 + 5, a)
            z2 = self.canopy(q, l2, w2, a, brand, .7)
            self.island(*R[nr + k], brand, z2, nr + k)
        if s.get("shop"):
            p, l_, w_, y_, f_ = s["shop"]
            self.shop(_pt(n, p), l_, w_, math.radians(y_), f_, brand)
        if s.get("box"):
            q, a = _pt(n, s["box"][0]), math.radians(s["box"][1])
            z = self.z(q)
            self.box(q, z - .4, (4.2, 2.6, 2.9), a, "grey", "phys")
            self.box(q, z + 2.5, (4.5, 2.9, .22), a, "dark", bottom=True)
        if not s.get("plain"):
            self.pylon(_pt(n, s["pylon"][0]), math.radians(s["pylon"][1]), brand)
        # along the rim: lamps, air and vacuum posts; manholes of the tanks
        P = polys(n)[0]
        spots, used, k = [], [], 0
        for i in range(len(P)):
            a, b = P[i], P[(i + 1) % len(P)]
            for t in np.arange(0, 1, 2.0 / max(2.0, np.hypot(*(b - a)))):
                q = a + (b - a) * t
                o = q + (q - c) / max(np.hypot(*(q - c)), 1e-9) * 1.4
                if self.f(o) > .8 and self.B.road_dist(float(o[0]), float(o[1])) > self.B.hw + 1.0 and self.off_rects(o, 2.0):
                    spots.append(o)
        for q in spots:
            if len(used) < 5 and all(np.hypot(*(q - p)) > 17 for p in used) and np.hypot(*(q - c)) < 42:
                self.lamp(q, c)
                used.append(q)
        for q in sorted(spots, key=lambda p: np.hypot(*(p - c))):
            if k < 2 and all(np.hypot(*(q - p)) > 5 for p in used) and np.hypot(*(q - c)) > max(l, w) / 2 + 4:
                a = math.atan2(c[1] - q[1], c[0] - q[0]) + math.pi / 2
                self.box(q, self.z(q) - .1, (.9, .55, 1.5), a, ("blue", "yellow")[k], "phys",
                         front=_uv(*((1728, 1792, 1888, 1920), (1888, 1792, 2048, 1920))[k]))
                used.append(q)
                k += 1
        for k in range(3):
            for t in np.arange(0, 2 * math.pi, .4):
                q = c + (max(l, w) / 2 + 4.5) * np.array([math.cos(t), math.sin(t)]) + u * (1.6 * k)
                if self.f(q) < -1.5 and self.off_rects(q, 1.5):
                    self.decal(_rect(q, yd, 1.0, 1.0), "rust" if k else "dark", .02)
                    break
        for q in s.get("flags", ()):
            q = _pt(n, q)
            z = self.z(q)
            self.tube([(q[0], q[1], z - .3), (q[0], q[1], z + 8.5)], .05, "white", "phys")
            self.cq([(q[0], q[1], z + 5.4), (q[0] + .9, q[1], z + 5.4), (q[0] + .9, q[1], z + 8.3), (q[0], q[1], z + 8.3)],
                    "yellow", double=True)


def build(B, region):
    n_ = 0
    for n, s in SITES.items():
        if s["region"] != region:
            continue
        try:
            _Site(B, n).build()
            n_ += 1
        except Exception as e:  # noqa
            import traceback
            print("[track] fuel station %s failed:" % n, e)
            traceback.print_exc()
    B.notes["fuel_stations_v91"] = n_
    print("[track] fuel stations built:", n_)


def on_forecourt(C, margin=1.0):
    """bool per point (n, 2+): on a station's forecourt polygon or on one of its lanes (0.4 m inside their edge)"""
    import roadnet as NET
    C = np.asarray(C, float)
    out = np.zeros(len(C), bool)
    for n in SITES:
        P = polys(n)[0]
        at = P.mean(0)
        k = np.nonzero((np.abs(C[:, :2] - at) < 160).all(1))[0]
        if not len(k):
            continue
        x, y = C[k, 0], C[k, 1]
        bad = NET.poly_sdf(x, y, P) < margin
        for Q, w, _, _ in lanes(n):
            z = np.zeros(len(Q) - 1)
            bad |= NET._dist_segs(x, y, Q[:-1], Q[1:], z, z, z)[0] < w / 2 - .4
        out[k] |= bad
    return out
