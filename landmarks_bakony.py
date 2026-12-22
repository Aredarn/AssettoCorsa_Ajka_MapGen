# -*- coding: utf-8 -*-
"""two more landmarks of v100 (photos on Wikimedia Commons for looking only, outlines from OpenStreetMap, ODbL):
  Nagyvazsony, Kinizsi castle: the keep (25 m, pale stone, battlements, no roof), the curtain walls on their real line, the round
    gatehouse in front of it, the chapel in the yard
  Herend, Porcelanium: the visitor centre's red brick wings under dark slate roofs round the square, the steep pyramid over them
    handles(osm_id) / build_building(B, osm_id, P, tags)   instead of the generic house
    build(B, elements, to_local)                           the castle's walls"""
import math

import numpy as np

import bldrel
import landmarks_v100 as LV

STONE, SLATE, RED = "det_wall_beige", "det_roof_grey", "det_roof_c0"      # (the castle is pale, limestone and old render)
KEEP, CHAPEL, RING, YARD = 129382264, 481269195, 222896833, 477345890
PORC = {bldrel.BIG + 100 * 16193334: "east", bldrel.BIG + 100 * 16193336: "mid", bldrel.BIG + 100 * 16193337: "west"}


def handles(osm_id):
    try:
        return int(osm_id) in (KEEP, CHAPEL) or int(osm_id) in PORC
    except (TypeError, ValueError):
        return False


def build_building(B, osm_id, P, tags):
    P = LV._ccw(np.asarray(P, float))
    i = int(osm_id)
    if i == KEEP:
        _keep(B, P)
    elif i == CHAPEL:
        _chapel(B, P)
    elif i in PORC:
        _porcelanium(B, P, PORC[i])
    else:
        return False
    B.notes["v100_landmarks_b"] = B.notes.get("v100_landmarks_b", 0) + 1
    return True


def _battlements(B, P, z, h=1.3, w=1.5, gap=1.0, thick=0.9):
    """merlons along the closed ccw outline P, standing just inside it"""
    for a, b in zip(P, np.roll(P, -1, 0)):
        L = float(np.hypot(*(b - a)))
        if L < w:
            continue
        d = (b - a) / L
        inn = np.array([-d[1], d[0]])
        n = max(1, int((L + gap) / (w + gap)))
        s0 = (L - (n * w + (n - 1) * gap)) / 2
        for k in range(n):
            c = a + d * (s0 + w / 2 + k * (w + gap)) + inn * thick / 2
            B.g.box(STONE, (c[0], c[1], z), (w, thick, h), yaw=math.atan2(d[1], d[0]), tile=3.0)


def _shrink(P, r):
    """a small convex outline moved r m inwards"""
    c = P.mean(0)
    d = P - c
    return c + d * (1 - r / np.maximum(np.hypot(d[:, 0], d[:, 1]), r + .1))[:, None]


def _keep(B, P, h=25.0):
    if len(P) > 4:
        P = P[:4]
    zg = [B.ground(float(x), float(y)) for x, y in P]
    z0, zt = min(zg) - 1.5, float(np.median(zg)) + h
    for a, b in zip(P, np.roll(P, -1, 0)):
        L = LV._wall(B, a, b, z0, zt, STONE, 3.0, "phys")
        for z, s in ((6.0, .35), (10.5, .6), (14.5, .4), (18.5, .62), (21.5, .3)):          # few, small, not in line
            d = (b - a) / L
            o = np.array([d[1], -d[0]])
            for g, m, f in ((.16, "det_wall_white", .03), (0.0, "det_window", .06)):
                p, q = a + d * (s * L - .45 - g) + o * f, a + d * (s * L + .45 + g) + o * f
                zz = float(np.median(zg)) + z
                B.g.quad(m, LV._z(p, zz - g), LV._z(q, zz - g), LV._z(q, zz + 1.3 + g), LV._z(p, zz + 1.3 + g))
    Q = [LV._z(p, zt - .05) for p in P]
    B.g.quad(STONE, *Q, uv=((0, 0), (3, 0), (3, 2), (0, 2)))
    _battlements(B, P, zt - .1, 1.8)
    c = P.mean(0)
    B.g.tube("det_metal", [(c[0], c[1], zt), (c[0], c[1], zt + 5.0)], .05)


def _chapel(B, P):
    import ajka_landmarks as AL
    zg = [B.ground(float(x), float(y)) for x, y in P]
    z0, ze = min(zg) - 1.0, float(np.median(zg)) + 5.0
    for a, b in zip(P, np.roll(P, -1, 0)):
        LV._wall(B, a, b, z0, ze, STONE, 3.0, "phys")
        LV._windows(B, a, b, float(np.median(zg)) + 2.0, 1.6, .8, 4.0)
    e = P[1] - P[0] if np.hypot(*(P[1] - P[0])) > np.hypot(*(P[2] - P[1])) else P[2] - P[1]
    u = e / np.hypot(*e)
    v = np.array([-u[1], u[0]])
    c = P.mean(0)
    AL._gable(B, c, u, v, float(np.ptp(P @ u)) / 2, float(np.ptp(P @ v)) / 2, ze, 42.0, .3, RED, STONE)


def _porcelanium(B, P, part):
    """walls on the outline; the roofs over the wings' rectangles (local metres round the square, true north up)"""
    fl, top = LV._outline(B, P, 1, 4.6 if part == "mid" else 6.4, "det_lm_brick", 3.6, 2.2)
    o = P - P.mean(0)
    if part == "mid":                                          # an L: the long wing and the one towards the street
        n0 = P[np.argmin(P @ np.array([1.0, -.0]) - P @ np.array([0.0, .5]))]             # the north-west corner
        base = n0 - np.array([-20.5, 19.1])
        A0, A1, B0, B1 = (base + np.array(q) for q in ((-23.3, 11.7), (2.4, 3.2), (-7.4, -13.6), (-2.2, 2.4)))
        LV._hip(B, A0, A1, 7.6, top, 32.0, .5, SLATE)
        LV._hip(B, B0, B1, 6.6, top, 32.0, .5, SLATE)
        c = base + np.array([-3.4, 4.0])                         # the steep pyramid on its square brick drum
        u = (A1 - A0) / np.hypot(*(A1 - A0))
        Q, R = LV._rect(c, u, 4.6, 4.6), LV._rect(c, u, 5.1, 5.1)
        LV._frustum(B, Q, top, Q, top + 4.4, "det_lm_brick")
        LV._frustum(B, R, top + 4.3, LV._rect(c, u, .05, .05), top + 12.5, SLATE)
        return
    _, _, V = np.linalg.svd(o, full_matrices=False)
    best = None
    for t in np.radians(np.arange(0, 90, 1.0)):                # the smallest rectangle round it
        u = np.array([math.cos(t), math.sin(t)])
        v = np.array([-u[1], u[0]])
        a, b = np.ptp(P @ u), np.ptp(P @ v)
        if best is None or a * b < best[0]:
            best = (a * b, u, v, a / 2, b / 2, (P @ u).min() + a / 2, (P @ v).min() + b / 2)
    _, u, v, a, b, cu, cv = best
    import places as PL
    PL._hip_roof(B, u * cu + v * cv, u, v, a, b, top, 32.0, .5, mat=SLATE)


def build(B, elements, to_local):
    old, LV.STONE = LV.STONE, STONE                            # (the shared wall builder in this castle's stone)
    try:
        _walls(B, elements, to_local)
    finally:
        LV.STONE = old


def _walls(B, elements, to_local):
    for e in elements:
        if e.get("type") != "way" or e.get("id") not in (RING, YARD):
            continue
        G = [p for p in e.get("geometry") or [] if p]
        x, y = to_local(np.array([p["lon"] for p in G]), np.array([p["lat"] for p in G]))
        Q = np.c_[np.ravel(x), np.ravel(y)].astype(float)
        has_ = (getattr(B, "c", None) or {}).get("has_ground")
        if has_ is not None and not all(has_(float(q[0]), float(q[1])) for q in Q):
            B.notes["kinizsi_wall_skipped"] = 1               # (the castle lies outside this region's ground)
            continue
        far, B.g.far = B.g.far, True
        try:
            if e["id"] == YARD:
                n = LV._masonry(B, Q, 3.2)
            else:                                              # the outer wall; its last eight points are the round gatehouse
                n = LV._masonry(B, Q[:6], 4.2, 1.2) + LV._masonry(B, Q[5:], 7.5, 1.4)
                P = Q[6:15]
                for q in Q[5:]:                                # round posts at the corners: no slits between the pieces
                    z = B.ground(float(q[0]), float(q[1]))
                    LV._lathe(B, q, [(.72, z - 1.5), (.72, z + 7.45)], STONE, 10, tile=3.0)
                    LV._lathe(B, q, [(.72, z + 7.45), (0, z + 7.5)], STONE, 10, tile=3.0)
                _battlements(B, LV._ccw(P), max(B.ground(float(a), float(b)) for a, b in P) + 7.4, 1.2)
        finally:
            B.g.far = far
        B.notes["kinizsi_wall_m"] = round(B.notes.get("kinizsi_wall_m", 0) + n)
