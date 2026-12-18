# -*- coding: utf-8 -*-
"""the landmarks of the v100 roads as they stand (photos on Wikimedia Commons for looking only, outlines from OSM, heights from OSM / published figures):
  Papa: the Esterhazy mansion (white U, red roofs, two three-storey pavilions with mansard roofs at the open end)
  Veszprem: the cathedral, the archbishop's palace, the Heroes' Gate, the fire tower (48 m), the castle walls, the Szent Istvan viaduct's two arches
    handles(osm_id) / build_building(B, osm_id, P, tags)  - instead of the generic house (call like ajka_landmarks')
    build(B, elements, to_local)                          - what OSM has no house for; call it AFTER bridges_auto.build (needs B.S["decks"] with their heights)
    own_piers(deck_ids)                                   - True: bridges_auto.build leaves its piers out, this file stands the arches and columns under the deck
Everything is found by its OSM id, so a region builds only what its own data holds. Only materials every region has: det_wall_white, det_stone, det_window,
det_roof_c0, det_roof_iron, det_concrete, det_metal, det_soffit, det_door. (c) OpenStreetMap contributors, ODbL."""
import math

import numpy as np

SPECS = {299825120: "papa", 193757809: "cathedral", 193761608: "palace", 193769395: "gate"}
FIRE_TOWER = 229261700
CITY_WALLS = (216638701, 537512274)
# deck way -> span of its arch (m, Structurae: main span 48.72, the smaller ones 28.4), ribs' width, crown / springing thickness, rise
ARCHES = {31024223: dict(span=48.7, rib=1.5, t0=1.0, t1=1.8, rise=19.0), 31024222: dict(span=28.4, rib=1.2, t0=0.8, t1=1.3, rise=11.0)}
THICK = 1.15                  # asphalt to the girders' underside (bridges_auto.THICK)
RED, DARK, WHITE, STONE = "det_roof_c0", "det_roof_iron", "det_wall_white", "det_stone"


def handles(osm_id):
    try:
        return int(osm_id) in SPECS
    except (TypeError, ValueError):
        return False


def own_piers(ids):
    return any(int(i) in ARCHES for i in ids)


# ------------------------------------------------------------------ geometry
def _ccw(P):
    P = np.asarray(P, float)
    if np.allclose(P[0], P[-1]):
        P = P[:-1]
    a = float(np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1]))
    return P if a > 0 else P[::-1]


def _z(p, z):
    return float(p[0]), float(p[1]), float(z)


def _wall(B, a, b, z0, z1, mat, tile=3.0, group="vis", u0=0.0):
    L = float(np.hypot(*(np.asarray(b) - a)))
    B.g.quad(mat, _z(a, z0), _z(b, z0), _z(b, z1), _z(a, z1), group=group,
             uv=((u0 / tile, z0 / tile), ((u0 + L) / tile, z0 / tile), ((u0 + L) / tile, z1 / tile), (u0 / tile, z1 / tile)))
    return L


def _windows(B, a, b, z0, h, w, every, frame=STONE):
    e = np.asarray(b, float) - a
    L = float(np.hypot(*e))
    if L < w + 1.6:
        return
    d, n = e / L, max(1, int((L - 1.2) / every))
    o = np.array([d[1], -d[0]])
    for k in range(n):
        s = (k + .5) * L / n
        for m, g, f in ((frame, .22, .04), ("det_window", 0.0, .08)):
            p, q = a + d * (s - w / 2 - g) + o * f, a + d * (s + w / 2 + g) + o * f
            B.g.quad(m, _z(p, z0 - g), _z(q, z0 - g), _z(q, z0 + h + g), _z(p, z0 + h + g))


def _outline(B, P, floors, fh, mat, every=3.4, wh=1.9):
    """plastered walls on the real outline, a stone plinth, windows on every floor, a cornice. -> (floor, eaves)"""
    zg = np.array([B.ground(float(x), float(y)) for x, y in P])
    z0, fl = float(zg.min()) - .5, float(np.median(zg)) + .3
    top, u = fl + floors * fh, 0.0
    for k in range(len(P)):
        a, b = P[k], P[(k + 1) % len(P)]
        _wall(B, a, b, z0, fl + .8, STONE, 3.0, "phys", u)
        L = _wall(B, a, b, fl + .8, top, mat, 3.0, "phys", u)
        u += L
        for f in range(floors):
            _windows(B, a, b, fl + 1.5 + f * fh, wh, 1.15, every)
        if L > 1.0:
            o = np.array([(b - a)[1], -(b - a)[0]]) / L * .3
            _wall(B, a + o, b + o, top - .5, top + .05, mat, 3.0)
            B.g.quad("det_soffit", _z(a, top - .5), _z(b, top - .5), _z(b + o, top - .5), _z(a + o, top - .5), double=True)
    return fl, top


def _hip(B, p, q, half, z, pitch, over, mat):
    """hip roof over the wing whose centre line runs p -> q"""
    import places as PL
    p, q = np.asarray(p, float), np.asarray(q, float)
    e = q - p
    L = float(np.hypot(*e))
    u = e / L
    return PL._hip_roof(B, (p + q) / 2, u, np.array([-u[1], u[0]]), L / 2, half, z, pitch, over, mat=mat)


def _rect(c, u, a, b):
    v = np.array([-u[1], u[0]])
    return np.array([c - u * a - v * b, c + u * a - v * b, c + u * a + v * b, c - u * a + v * b])


def _frustum(B, Q0, z0, Q1, z1, mat, tile=2.5, group="vis"):
    for k in range(len(Q0)):
        j = (k + 1) % len(Q0)
        a, b, c, d = Q0[k], Q0[j], Q1[j], Q1[k]
        L, M = float(np.hypot(*(b - a))), float(np.hypot(*(c - d)))
        h = math.hypot(z1 - z0, float(np.hypot(*((c + d) / 2 - (a + b) / 2))))
        B.g.quad(mat, _z(a, z0), _z(b, z0), _z(c, z1), _z(d, z1), group=group,
                 uv=((0, 0), (L / tile, 0), ((L + M) / 2 / tile, h / tile), ((L - M) / 2 / tile, h / tile)))


def _ring(c, r, n=12, t0=0.0):
    t = t0 + np.arange(n) * 2 * math.pi / n
    return np.c_[c[0] + r * np.cos(t), c[1] + r * np.sin(t)]


def _lathe(B, c, prof, mat, n=12, t0=0.0, tile=2.0, group="vis"):
    """a turned body: prof = [(radius, z), ...] from the bottom up"""
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        _frustum(B, _ring(c, max(r0, .01), n, t0), z0, _ring(c, max(r1, .01), n, t0), z1, mat, tile, group)


# ------------------------------------------------------------------ buildings
def build_building(B, osm_id, P, tags):
    f = {"papa": _papa, "cathedral": _cathedral, "palace": _palace, "gate": _gate}.get(SPECS.get(int(osm_id)))
    if f is None:
        return False
    f(B, _ccw(P))
    B.notes["v100_landmarks"] = B.notes.get("v100_landmarks", 0) + 1
    return True


def _papa(B, P):
    """the wings' centre lines are measured on OSM's outline; `sh` follows if the outline has been moved"""
    ref = np.array([(-3519.2, 24532.6), (-3494.0, 24612.4), (-3550.2, 24609.0)])
    sh = np.median([P[np.hypot(*(P - r).T).argmin()] - r for r in ref], axis=0)

    def W(x, y):
        return np.array([x, y], float) + sh
    fl, top = _outline(B, P, 2, 5.2, WHITE)
    _hip(B, W(-3513.8, 24537.8), W(-3545.0, 24597.0), 7.0, top, 38, .5, RED)
    _hip(B, W(-3474.5, 24558.0), W(-3500.5, 24609.5), 7.0, top, 38, .5, RED)
    _hip(B, W(-3556.0, 24599.8), W(-3498.0, 24616.6), 6.4, top, 40, .5, RED)
    # the pavilions at the open end: a third storey, a steep mansard, a flat hip on top
    for p, q in ((W(-3512.9, 24536.0), W(-3543.4, 24594.2)), (W(-3473.8, 24556.7), W(-3501.0, 24609.0))):
        u = (q - p) / np.hypot(*(q - p))
        c = p + u * 6.6
        R, R0 = _rect(c, u, 6.9, 7.5), _rect(c, u, 7.4, 8.0)
        z = top + 4.0
        for k in range(4):
            j = (k + 1) % 4
            _wall(B, R[k], R[j], top - .6, z, WHITE)
            _windows(B, R[k], R[j], top + .9, 1.7, 1.1, 3.4)
            B.g.quad("det_soffit", _z(R[k], z), _z(R[j], z), _z(R0[j], z), _z(R0[k], z), double=True)
        _frustum(B, R0, z, _rect(c, u, 5.6, 6.2), z + 3.6, RED)
        _frustum(B, _rect(c, u, 5.8, 6.4), z + 3.6, _rect(c, u, .2, .8), z + 6.2, RED)


def _palace(B, P):
    import detail_build as DB
    fl, top = _outline(B, P, 2, 5.4, WHITE)
    for R in DB.rect_parts(P) or [P]:
        c, a, b, th = DB.min_rect(np.asarray(R, float))
        u = np.array([math.cos(th), math.sin(th)])
        _hip(B, np.asarray(c) - u * a, np.asarray(c) + u * a, b, top, 38 if b < 9 else 30, .5, DARK)


def _cathedral(B, P):
    """neo-Romanesque, pale stone: nave, lower aisles, transept, the choir with its apse, two west towers with pyramid spires, dark sheet roofs"""
    r0 = np.array([30570.6, -457.5])
    sh = P[np.hypot(*(P - r0).T).argmin()] - r0
    w0, w1 = np.array([30583.9, -473.0]) + sh, r0 + sh                       # the west front's corners
    f, v = (w0 + w1) / 2, (w1 - w0) / np.hypot(*(w1 - w0))
    u = np.array([v[1], -v[0]])
    if u @ (P.mean(0) - f) < 0:
        u = -u
    half = float(np.hypot(*(w1 - w0))) / 2
    yaw = math.atan2(u[1], u[0])
    G = [B.ground(float(x), float(y)) for x, y in P]
    zg, lo = float(np.median(G)), min(G) - .5
    fl = zg + .3

    def S(s, o):
        return f + u * s + v * o

    def block(s0, s1, o, h, win, every=4.2):
        Q = _ccw(np.array([S(s0, -o), S(s1, -o), S(s1, o), S(s0, o)]))
        for k in range(4):
            a, b = Q[k], Q[(k + 1) % 4]
            _wall(B, a, b, lo, fl + .8, STONE, 3.0, "phys")
            _wall(B, a, b, fl + .8, fl + h, WHITE, 3.0, "phys")
            if abs((b - a) @ u) > 3:
                _windows(B, a, b, fl + win[0], win[1], .9, every)

    def gable(a, b, pk, z, r):
        for p, q in ((a, b), (b, a)):
            B.g.tri(WHITE, _z(p, z), _z(q, z), _z(pk, z + r), ((0, 0), (3, 0), (1.5, r / 3)))

    def slope(a, b, c, d, z0, z1):
        L, h = float(np.hypot(*(b - a))), math.hypot(z1 - z0, float(np.hypot(*(d - a))))
        B.g.quad(DARK, _z(a, z0), _z(b, z0), _z(c, z1), _z(d, z1), uv=((0, 0), (L / 2, 0), (L / 2, h / 2), (0, h / 2)), double=True)
    block(1.0, 22.0, half - .6, 7.0, (3.0, 2.4))                             # the aisles with their lean-to roofs
    for sg in (1, -1):
        slope(S(1, sg * (half - .2)), S(22, sg * (half - .2)), S(22, sg * 5.0), S(1, sg * 5.0), fl + 7, fl + 10.2)
    block(.4, 36.0, 5.0, 14.0, (10.9, 1.9))                                  # nave and choir
    r = 5.4 * math.tan(math.radians(48))
    for sg in (1, -1):
        slope(S(.4, sg * 5.4), S(36, sg * 5.4), S(36, 0), S(.4, 0), fl + 14, fl + 14 + r)
    gable(S(.45, -5), S(.45, 5), S(.45, 0), fl + 14, r - .4)
    gable(S(35.95, -5), S(35.95, 5), S(35.95, 0), fl + 14, r - .4)
    tw = half + .6                                                           # the transept, its ridge across
    Q = _ccw(np.array([S(22, -tw), S(31, -tw), S(31, tw), S(22, tw)]))
    for k in range(4):
        a, b = Q[k], Q[(k + 1) % 4]
        _wall(B, a, b, lo, fl + .8, STONE, 3.0, "phys")
        _wall(B, a, b, fl + .8, fl + 12.5, WHITE, 3.0, "phys")
        _windows(B, a, b, fl + 5.0, 4.2, 1.1, 4.4)
    r = 4.9 * math.tan(math.radians(48))
    for s in (21.6, 31.4):
        slope(S(s, -tw - .3), S(s, tw + .3), S(26.5, tw + .3), S(26.5, -tw - .3), fl + 12.5, fl + 12.5 + r)
    for sg in (1, -1):
        gable(S(22, sg * tw), S(31, sg * tw), S(26.5, sg * tw), fl + 12.5, r - .4)
    t = np.linspace(-math.pi / 2, math.pi / 2, 6)                            # the apse: five sides, a half cone
    A = [S(36.0 + 5.0 * math.cos(q), 5.0 * math.sin(q)) for q in t]
    o = S(36, 0)
    for a, b in zip(A, A[1:]):
        if (a - o)[0] * (b - o)[1] - (a - o)[1] * (b - o)[0] < 0:
            a, b = b, a
        _wall(B, a, b, lo, fl + .8, STONE, 3.0, "phys")
        _wall(B, a, b, fl + .8, fl + 13.0, WHITE, 3.0, "phys")
        _windows(B, a, b, fl + 4.5, 6.0, .9, 9.0)
        B.g.tri(DARK, _z(a, fl + 13.0), _z(b, fl + 13.0), _z(S(35.8, 0), fl + 18.6), ((0, 0), (1.6, 0), (.8, 3.6)))
    for sg in (1, -1):                                                       # the west towers
        c, w = S(3.2, sg * (half - 3.2)), 6.4
        B.g.box(STONE, (c[0], c[1], lo), (w, w, fl + .8 - lo), yaw=yaw, tile=3.0, group="phys")
        B.g.box(WHITE, (c[0], c[1], fl + .8), (w, w, 29.2), yaw=yaw, tile=3.0)
        for z in (10.0, 17.0, 23.0, 29.6):
            B.g.box(STONE, (c[0], c[1], fl + z), (w + .35, w + .35, .4), yaw=yaw, tile=2.0, bottom=True)
        R = _rect(c, u, w / 2, w / 2)
        for k in range(4):
            _windows(B, R[k], R[(k + 1) % 4], fl + 24.2, 3.8, 1.0, 2.3)
            _windows(B, R[k], R[(k + 1) % 4], fl + 18.2, 2.2, .7, 9.0)
        _frustum(B, _rect(c, u, w / 2 + .3, w / 2 + .3), fl + 30.0, _rect(c, u, .05, .05), fl + 40.5, DARK)
        B.g.box("det_metal", (c[0], c[1], fl + 40.2), (.12, .12, 2.0), uv_full=True)
        B.g.box("det_metal", (c[0], c[1], fl + 41.4), (.12, .9, .12), yaw=yaw, uv_full=True)
    c, zc = S(.3, 0), fl + 12.0                                              # the rose window and the portal between them
    R = [(c + v * 2.1 * math.cos(k * math.pi / 6), zc + 2.1 * math.sin(k * math.pi / 6)) for k in range(12)]
    for k in range(12):
        for a, b in ((R[k], R[(k + 1) % 12]), (R[(k + 1) % 12], R[k])):
            B.g.tri("det_window", _z(*a), _z(*b), _z(c, zc), ((0, 0), (1, 0), (.5, 1)))
    p = S(.3, 0)
    B.g.box("det_door", (p[0], p[1], zg), (.25, 2.6, 4.4), yaw=yaw, uv_full=True)


def _street_free(B, x, y):
    """metres from the nearest street's edge, the loop included (negative = on it)"""
    S = getattr(B, "S", None)
    d = float(B.road_dist(x, y)) - B.hw if hasattr(B, "road_dist") else 99.0
    if S is not None and len(S["sx"]):
        d = min(d, float((np.hypot(np.asarray(S["sx"]) - x, np.asarray(S["sy"]) - y) - np.asarray(S["shw"])).min()))
    return d


def _masonry(B, P, h, thick=.8, step=2.0, below=1.0):
    """a stone wall along P, its crown `h` above the higher side's ground; left open where a street passes. -> metres built"""
    P = np.asarray(P, float)
    n_ = 0.0
    for a, b in zip(P, P[1:]):
        L = float(np.hypot(*(b - a)))
        if L < .3:
            continue
        m = max(1, int(math.ceil(L / step)))
        d = (b - a) / L
        o = np.array([-d[1], d[0]])
        Q = [a + (b - a) * k / m for k in range(m + 1)]
        G = np.array([[B.ground(*(q + o * s)) for s in (-2.5, -thick / 2, thick / 2, 2.5)] for q in Q])
        T = np.convolve(np.pad(G.max(1), 1, mode="edge"), np.ones(3) / 3, "valid") + h
        for k in range(m):
            p, q = Q[k], Q[k + 1]
            c = (p + q) / 2
            if _street_free(B, float(c[0]), float(c[1])) < step / 2 + .6:
                continue
            z0 = G[k:k + 2].min() - below
            for i, j, zi, zj in ((p - o * thick / 2, q - o * thick / 2, T[k], T[k + 1]), (q + o * thick / 2, p + o * thick / 2, T[k + 1], T[k])):
                w = float(np.hypot(*(j - i))) / 3
                B.g.quad(STONE, _z(i, z0), _z(j, z0), _z(j, zj), _z(i, zi), uv=((0, z0 / 3), (w, z0 / 3), (w, zj / 3), (0, zi / 3)), group="phys")
            B.g.quad(STONE, _z(p - o * thick / 2, T[k]), _z(q - o * thick / 2, T[k + 1]), _z(q + o * thick / 2, T[k + 1]), _z(p + o * thick / 2, T[k]),
                     uv=((0, 0), (.7, 0), (.7, .3), (0, .3)))
            n_ += L / m
    return n_


def _gate(B, P):
    """Heroes' Gate: pale ashlar, the round tower with its cone and the building beside it; where a street passes only the wall above 4.9 m"""
    r0 = np.array([30793.3, -664.8])
    c = np.array([30801.6, -658.4]) + P[np.hypot(*(P - r0).T).argmin()] - r0
    G = [B.ground(float(x), float(y)) for x, y in P]
    zg, lo = float(np.median(G)), min(G) - 1.0
    for k in range(len(P)):
        a, b = P[k], P[(k + 1) % len(P)]
        m = (a + b) / 2
        z = zg + 4.9 if _street_free(B, float(m[0]), float(m[1])) < .6 else lo
        _wall(B, a, b, z, zg + 7.0, STONE, 3.0, "phys")
        _wall(B, b, a, z, zg + 7.0, STONE, 3.0)
        _windows(B, a, b, zg + 3.2, 1.6, .9, 4.0)
    if _street_free(B, float(c[0]), float(c[1])) > 2.8:
        _lathe(B, c, [(2.7, lo), (2.7, zg + 10.4), (2.95, zg + 10.6), (2.95, zg + 11.0)], STONE, 14, group="phys", tile=3.0)
        _lathe(B, c, [(3.1, zg + 11.0), (0, zg + 13.4)], RED, 14)


# ------------------------------------------------------------------ what OSM has no house for
def _fire_tower(B, c):
    """round white shaft on the old bastion, the corbelled gallery, the octagonal clock storey, the dark baroque helmet; 48 m"""
    zg = B.ground(float(c[0]), float(c[1]))

    def Z(*q):
        return [(r, zg + z) for r, z in q]
    _lathe(B, c, Z((3.9, -1.5), (3.9, 2.2), (3.5, 2.6)), STONE, 16, group="phys", tile=3.0)
    _lathe(B, c, Z((3.4, 2.6), (3.05, 22.6)), WHITE, 16, tile=3.0)
    _lathe(B, c, Z((3.05, 22.6), (4.5, 24.2), (4.5, 24.5), (2.8, 24.5)), STONE, 16)
    R = _ring(c, 4.4, 16)
    for h in (.5, 1.05):
        B.g.tube("det_metal", [_z(p, zg + 24.5 + h) for p in np.vstack([R, R[:1]])], .035, sides=4)
    for p in R:
        B.g.box("det_metal", (p[0], p[1], zg + 24.5), (.06, .06, 1.05), uv_full=True)
    t8 = math.pi / 8
    _lathe(B, c, Z((2.85, 24.5), (2.85, 32.6), (3.25, 33.0), (3.25, 33.4)), WHITE, 8, t8, 3.0)
    Q = _ring(c, 2.85, 8, t8)
    zc = zg + 30.6
    for k in (1, 3, 5, 7):
        a, b = Q[k], Q[(k + 1) % 8]
        _windows(B, a, b, zg + 25.0, 2.6, .9, 9.0)
        d = (b - a) / np.hypot(*(b - a))
        n, m = np.array([d[1], -d[0]]), (a + b) / 2
        for r, mat, o in ((.78, "det_window", .06), (.64, WHITE, .1)):       # the clock: a pale disc with a dark rim
            for i in range(10):
                x, y = i * .6283, (i + 1) * .6283
                B.g.tri(mat, _z(m + n * o, zc), _z(m + n * o + d * r * math.cos(x), zc + r * math.sin(x)), _z(m + n * o + d * r * math.cos(y), zc + r * math.sin(y)), ((.5, .5), (0, 0), (1, 0)))
    _lathe(B, c, Z((3.2, 33.4), (2.9, 34.4), (2.0, 35.6), (1.5, 36.4), (1.5, 36.8)), DARK, 8, t8)
    for p in _ring(c, 1.25, 8, t8):                                          # the open lantern
        B.g.box(DARK, (p[0], p[1], zg + 36.8), (.26, .26, 3.4), tile=1.0)
    _lathe(B, c, Z((1.6, 40.2), (1.5, 40.8), (.75, 41.8), (.45, 42.6), (.6, 43.2), (.2, 44.4), (.06, 46.6)), DARK, 8, t8)
    _lathe(B, c, Z((.02, 46.2), (.34, 46.5), (.34, 46.8), (.02, 47.1)), "det_metal", 8)
    B.g.box("det_metal", (c[0], c[1], zg + 46.8), (.08, .08, 1.2), uv_full=True)


def _strip(B, A, D, z0, z1, flip=False):
    """a concrete ribbon between the lines A (height z0) and D (z1)"""
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(A, axis=0).T))] / 3.0
    w = max(float(np.hypot(*(D[0] - A[0]))), float(np.abs(np.asarray(z1) - z0).mean())) / 3.0
    for k in range(len(A) - 1):
        q = [_z(A[k], z0[k]), _z(A[k + 1], z0[k + 1]), _z(D[k + 1], z1[k + 1]), _z(D[k], z1[k])]
        uv = [(s[k], 0), (s[k + 1], 0), (s[k + 1], w), (s[k], w)]
        B.g.quad("det_concrete", *(q[::-1] if flip else q), uv=tuple(uv[::-1] if flip else uv))


def _arch(B, d, sp):
    """two parabolic ribs under the deck, the columns on them, and column pairs with cross beams under the rest of it"""
    import roadnet as NET
    D = np.asarray(d["P"], float)
    L = np.r_[0.0, np.cumsum(np.hypot(*np.diff(D, axis=0).T))]
    base = float(B.c.get("base", 0.0))

    def at(s):
        return np.array([np.interp(s, L, D[:, 0]), np.interp(s, L, D[:, 1])])

    def zd(s):                                                               # the girders' underside
        return float(np.interp(s, L, d["z"])) - base + NET.LIFT - THICK
    T = (D[-1] - D[0]) / np.hypot(*(D[-1] - D[0]))
    N, yaw, hw = np.array([-T[1], T[0]]), math.atan2(T[1], T[0]), float(d["w"]) / 2
    off = hw - .9 - sp["rib"] / 2
    span = min(sp["span"], L[-1] - 4.0)
    # it stands where the valley under the deck is deepest
    g = np.array([B.ground(*at(s)) for s in np.arange(0, L[-1], 1.0)])
    m = int(span // 2)
    c = min(range(m + 2, max(m + 3, len(g) - m - 2)), key=lambda k: g[max(0, k - m // 2):k + m // 2].mean())
    # ... or over the street that passes under it; a car keeps 4.2 m under the ribs over the whole width, or there is no arch
    S, ribs, lim = B.S, True, 99.0
    sx, sy, sw = (np.asarray(S[k], float) for k in ("sx", "sy", "shw"))
    if len(sx):
        al, ac = (np.c_[sx, sy] - D[0]) @ T, (np.c_[sx, sy] - D[0]) @ N
        k = np.nonzero((al > 6) & (al < L[-1] - 6) & (np.abs(ac) < hw + 1.0) & (np.array([zd(v) for v in np.clip(al, 0, L[-1])]) - np.array([B.ground(*q) if 0 < v < L[-1] and abs(w_) < hw + 1 else 1e9 for q, v, w_ in zip(np.c_[sx, sy], al, ac)]) > 3.0))[0]
        if len(k):
            c = int(round(float(np.clip(np.median(al[k]), span / 2 + 2, max(L[-1] - span / 2 - 2, span / 2 + 2)))))
            e_ = min(float(np.max(np.abs(al[k] - c) + sw[k])), span / 2 - 1)
            top = max(B.ground(float(sx[j]), float(sy[j])) for j in k) + 4.2
            room = zd(c) - .25 - sp["t0"] - top
            ribs, lim = room > .2, max(room, .2) * (span / 2 / e_) ** 2
    zc = zd(c) - .25 - sp["t0"]                                              # the crown's underside
    rise = min(sp["rise"], lim, max(3.0, zc - float(g[max(0, c - m):c + m].min()) - 1.0))
    s = np.linspace(c - span / 2, c + span / 2, 25)
    x = (s - c) / (span / 2)
    lo, th = zc - rise * x ** 2, sp["t0"] + (sp["t1"] - sp["t0"]) * x ** 2
    hi = np.minimum(lo + th * np.sqrt(1 + (2 * rise * x / (span / 2)) ** 2), zd(c) - .02)
    C = np.array([at(q) for q in s])
    for sg in (1, -1) if ribs else ():
        A0, A1 = C + N * (sg * off - sp["rib"] / 2), C + N * (sg * off + sp["rib"] / 2)
        _strip(B, A0, A0, lo, hi)
        _strip(B, A1, A1, lo, hi, flip=True)
        _strip(B, A0, A1, lo, lo, flip=True)
        _strip(B, A0, A1, hi, hi)
        for k in (0, -1):                                                    # the springing blocks on the rock
            p = C[k] + N * sg * off
            zg = B.ground(*p) - 1.5
            if lo[k] + 1.0 > zg:
                B.g.box("det_concrete", (p[0], p[1], zg), (3.0, sp["rib"] + .8, lo[k] + 1.0 - zg), yaw=yaw, tile=3.0, group="phys")

    def pair(s_, z0):
        """z0: the arch's back under the columns, None = they stand on the ground"""
        zt, q = zd(s_), at(s_)
        B.g.box("det_concrete", (q[0], q[1], zt - .7), (.55, 2 * off + 1.0, .72), yaw=yaw, tile=3.0, bottom=True)
        for sg in (1, -1):
            p = q + N * sg * off
            z = z0 if z0 is not None else B.ground(*p) - .8
            if zt - .65 - z > .2:
                B.g.box("det_concrete", (p[0], p[1], z), (.6, .75, zt - .65 - z), yaw=yaw, tile=3.0, group="phys" if z0 is None else "vis")
        if z0 is None:
            for z in np.arange(zt - 7.5, B.ground(*q) + 3.5, -7.5):
                B.g.box("det_concrete", (q[0], q[1], z), (.4, 2 * off, .55), yaw=yaw, tile=3.0, bottom=True)
    n = 0
    for s_ in np.arange(c % 4.6, L[-1], 4.6):
        if ribs and abs(s_ - c) < span / 2 - .5:                                      # spandrel columns
            z = float(np.interp(s_, s, hi))
            if zd(s_) - z > 1.2:
                pair(s_, z - .25)
                n += 1
        elif 2.5 < s_ < L[-1] - 2.5 and zd(s_) - B.ground(*at(s_)) > 2.2:    # the trestles, clear of the streets below
            if min(_street_free(B, *(at(s_) + N * o)) for o in (-off, 0.0, off)) > 1.2:
                pair(s_, None)
                n += 1
    print("[track] viaduct %s: %sarch of %.1f m at %.1f m of %.1f, rise %.1f m, crown %.1f m over the ground, %d column pairs" % (
        d["ids"], "" if ribs else "NO ROOM for the ", span, c, L[-1], rise, zc - g[c], n))


def build(B, elements, to_local):
    n = 0
    for e in elements:
        i = e.get("id")
        if e.get("type") != "way" or i not in (FIRE_TOWER,) + CITY_WALLS:
            continue
        G = [p for p in e.get("geometry") or [] if p]
        x, y = to_local(np.array([p["lon"] for p in G]), np.array([p["lat"] for p in G]))
        Q = np.c_[np.ravel(x), np.ravel(y)].astype(float)
        far, B.g.far = B.g.far, i == FIRE_TOWER
        try:
            if i == FIRE_TOWER:
                _fire_tower(B, Q[:-1].mean(0))
            else:
                B.notes["castle_wall_m"] = round(B.notes.get("castle_wall_m", 0) + _masonry(B, Q, 1.3))
        finally:
            B.g.far = far
        n += 1
    for d in (getattr(B, "S", None) or {}).get("decks") or ():
        for i in d.get("ids") or ():             # (the decks of trackcfg's underpasses carry no ids)
            if int(i) in ARCHES and d.get("z") is not None:
                far, B.g.far = B.g.far, True
                try:
                    _arch(B, d, ARCHES[int(i)])
                finally:
                    B.g.far = far
                n += 1
    if n:
        B.notes["v100_landmark_extras"] = n
        print("[track] landmarks_v100: %d extras built" % n)
