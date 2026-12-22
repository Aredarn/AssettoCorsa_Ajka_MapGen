"""plant_yard.py - Ajka, the power plant's side of the Gyar utca level crossing (v101, the driver: "by the Ajka power
plant it is not detailed enough, only an empty yard at the level crossing on Gyar utca").

What stands there, measured on the aerial photo and the Microsoft outlines (looked at only, nothing copied):
  - the woodchip hall SE of the crossing: a grey clad steel hall, low gable roof, big doors to the yard (MS outline);
  - beside it a light barrel-vault store (MS outline), open to the chip yard;
  - the chip yard NE of them up to the wood: bare ground with long heaps of woodchips;
  - a short covered conveyor from the hall up to the long conveyor bridge that crosses the rails (OSM 320532091);
  - a concrete apron round the hall, a bare gravel yard south of it by the plant road;
  - the 132 kV substation (OSM 320532045): its portals, transformers and wiring are town_extras.power_lines'
    (from the OSM nodes); here its concrete panel fence (Street View).

  - the gate from Bartok Bela utca with its gatehouse and the low building behind it (Street View, looked at only).

  handles(osm_id) / build_building(B, osm_id, P)   the MS outlines (from detail_build.houses via ajka_landmarks)
  clear_mask(X, Y)                                   no trees there (build_track's tree scatter)
  build(B, elements, to_local)                       the rest (from ajka_landmarks.build_extras, Ajka only)
All of it generated here."""
import math

import numpy as np

HALL, DOME = -1000057, -1001610                   # Microsoft outline ids (cache_ajka/ms_buildings_area.json)
LODGE, SHED = -1001778, -1001190                  # the gatehouse and the low grey building behind the gate
OUTLINES = {                                      # (the same outlines, local m, for when houses() did not get them)
    HALL: [(4817.5, -1231.5), (4844.0, -1203.4), (4822.1, -1182.8), (4795.6, -1210.9)],
    DOME: [(4830.0, -1182.0), (4844.7, -1194.9), (4852.7, -1185.8), (4838.0, -1172.9)],
    LODGE: [(4787.1, -1268.7), (4793.6, -1264.4), (4789.4, -1258.0), (4782.9, -1262.3)],
    SHED: [(4799.8, -1251.6), (4789.7, -1236.9), (4783.0, -1241.5), (4793.0, -1256.2)],
}
# the gate from Bartok Bela utca (Street View 2026, looked at only): a concrete frame over the drive - a broad pylon
# by the gatehouse, a thin post on the far side, a flat beam on them; the drive runs NE (60 deg) between the buildings
GATE = ((4779.0, -1256.0), 60.0, 6.4)             # centre, drive direction (deg from north), clear width
SUBSTATION = 320532045
# yard surfaces (aerial photo, local m)
CHIP_YARD = [(4822, -1172), (4838, -1153), (4857, -1138), (4885, -1130), (4888, -1149), (4866, -1163), (4869, -1189),
             (4855, -1200), (4846, -1196), (4832, -1180)]
APRON = [(4783, -1215), (4800, -1241), (4815, -1262), (4836, -1258), (4856, -1226), (4848, -1205)]
GRAVEL_YARD = [(4800, -1278), (4834, -1272), (4858, -1290), (4872, -1338), (4876, -1395), (4816, -1398), (4807, -1345)]   # (east of the plant road, 80675818)
# woodchip heaps: centre, half length, half width, height, direction (deg)
HEAPS = [((4864.0, -1150.0), 13.0, 5.5, 4.6, 28.0), ((4879.0, -1141.0), 7.0, 4.0, 3.4, 20.0),
         ((4853.0, -1170.0), 6.5, 5.0, 3.8, 40.0)]
FEEDER = ((4800.0, -1203.0), (4779.0, -1181.0))   # the short conveyor: hall -> the long conveyor bridge
_BUILT = set()


def handles(osm_id):
    try:
        return int(osm_id) in OUTLINES
    except (TypeError, ValueError):
        return False


def _ccw(P):
    P = np.asarray(P, float)
    a = 0.5 * float(np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1]))
    return P if a > 0 else P[::-1]


def _rect(P):
    import detail_build as DB
    c, a, b, th = DB.min_rect(np.asarray(P, float))
    u = np.array([math.cos(th), math.sin(th)])
    return np.asarray(c, float), u, np.array([-u[1], u[0]]), a, b


def _hall(B, P):
    """grey clad steel hall: walls to 9.5 m, a 6 deg gable roof along the long side, a skylight band under the eaves,
    two big roller doors on the side facing the chip yard"""
    import ajka_landmarks as AL
    c, u, v, a, b = _rect(P)
    zg = [B.ground(float(q[0]), float(q[1])) for q in P]
    z_lo, floor = min(zg) - 0.5, float(np.median(zg)) + 0.1
    top = floor + 9.5
    R = [c - u * a - v * b, c + u * a - v * b, c + u * a + v * b, c - u * a + v * b]
    s = 0.0
    for k in range(4):
        p0, p1 = R[k], R[(k + 1) % 4]
        AL._wall(B, p0, p1, z_lo, floor + 0.6, "det_concrete", 3.0, 3.0, "phys", s)
        AL._wall(B, p0, p1, floor + 0.6, top - 1.2, "det_clad_grey", 3.0, 3.0, "phys", s)
        s += AL._wall(B, p0, p1, top - 1.2, top, "det_clad_grey", 3.0, 3.0, "phys", s)
        e = (p1 - p0) / max(float(np.hypot(*(p1 - p0))), 1e-6)
        n = np.array([e[1], -e[0]]) * 0.04                     # (outward: the outline runs counter-clockwise)
        q0, q1 = p0 + e * 1.0 + n, p1 - e * 1.0 + n
        B.g.quad("det_glass", (q0[0], q0[1], top - 1.9), (q1[0], q1[1], top - 1.9), (q1[0], q1[1], top - 1.1),
                 (q0[0], q0[1], top - 1.1), uv=((0, 0), (float(np.hypot(*(q1 - q0))) / 3.0, 0), (float(np.hypot(*(q1 - q0))) / 3.0, 1), (0, 1)))
    AL._gable(B, c, u, v, a, b, top, 6.0, 0.4, "det_roof_iron", "det_clad_grey")
    # the doors: on the long side nearer the chip yard
    yard = np.mean(np.asarray(CHIP_YARD, float), axis=0)
    sd = 1.0 if float(np.dot(yard - c, v)) > 0 else -1.0
    for f in (-0.45, 0.15):
        m = c + u * a * f + v * sd * (b + 0.05)
        p0, p1 = m - u * 2.5, m + u * 2.5
        B.g.quad("det_metal", (p0[0], p0[1], floor), (p1[0], p1[1], floor), (p1[0], p1[1], floor + 5.5), (p0[0], p0[1], floor + 5.5),
                 uv=((0, 0), (2.0, 0), (2.0, 2.2), (0, 2.2)), double=True)
        B.g.box("det_clad_grey", (m[0] + v[0] * sd * 0.3, m[1] + v[1] * sd * 0.3, floor + 5.6), (5.6, 0.6, 0.45),
                yaw=math.atan2(u[1], u[0]))
    return True


def _dome(B, P):
    """the light barrel-vault store: a low concrete wall, the vault along the long side, the yard end open"""
    c, u, v, a, b = _rect(P)
    zg = [B.ground(float(q[0]), float(q[1])) for q in P]
    z_lo, floor = min(zg) - 0.5, float(np.median(zg)) + 0.1
    zw = floor + 2.2
    rise = min(7.5, 0.9 * b)
    for sg in (-1, 1):                                      # the side walls
        p0, p1 = c - u * a + v * sg * b, c + u * a + v * sg * b
        if sg > 0:
            p0, p1 = p1, p0
        B.g.quad("det_concrete", (p0[0], p0[1], z_lo), (p1[0], p1[1], z_lo), (p1[0], p1[1], zw), (p0[0], p0[1], zw),
                 uv=((0, 0), (2 * a / 3.0, 0), (2 * a / 3.0, 1), (0, 1)), group="phys", double=True)
    nseg = 12
    ts = np.linspace(-1, 1, nseg + 1)
    prof = [(t * b, zw + rise * math.sqrt(max(0.0, 1 - t * t))) for t in ts]
    for j in range(nseg):
        (y0, z0), (y1, z1) = prof[j], prof[j + 1]
        q00, q01 = c - u * a + v * y0, c - u * a + v * y1
        q10, q11 = c + u * a + v * y0, c + u * a + v * y1
        B.g.quad("det_wall_beige", (q00[0], q00[1], z0), (q10[0], q10[1], z0), (q11[0], q11[1], z1), (q01[0], q01[1], z1),
                 uv=((0, j / 3.0), (2 * a / 3.0, j / 3.0), (2 * a / 3.0, (j + 1) / 3.0), (0, (j + 1) / 3.0)), group="phys", double=True)
    # the closed end (away from the yard) and the open one with chips heaped inside
    yard = np.mean(np.asarray(CHIP_YARD, float), axis=0)
    op = 1.0 if float(np.dot(yard - c, u)) > 0 else -1.0
    e = c - u * op * a
    for j in range(nseg):
        (y0, z0), (y1, z1) = prof[j], prof[j + 1]
        p0, p1 = e + v * y0, e + v * y1
        B.g.quad("det_wall_beige", (p0[0], p0[1], z_lo), (p1[0], p1[1], z_lo), (p1[0], p1[1], z1), (p0[0], p0[1], z0), double=True)
    _heap(B, c + u * op * a * 0.25, u, a * 0.7, b * 0.8, rise * 0.75)
    return True


def _heap(B, c, u, a, b, h, rings=4, sides=14):
    """a woodchip heap: an elongated low dome on the ground"""
    v = np.array([-u[1], u[0]])
    zc = B.ground(float(c[0]), float(c[1]))
    pts = {}
    for i in range(rings + 1):
        r = 1.0 - i / rings
        for k in range(sides):
            t = 2 * math.pi * k / sides
            q = c + u * a * r * math.cos(t) + v * b * r * math.sin(t)
            zq = B.ground(float(q[0]), float(q[1])) if i == 0 else zc
            pts[i, k] = (float(q[0]), float(q[1]), (zq - 0.3 if i == 0 else zc + h * (1 - r ** 2) ** 0.8))
    top = (float(c[0]), float(c[1]), zc + h)
    for i in range(rings):
        for k in range(sides):
            k1 = (k + 1) % sides
            p0, p1, p2, p3 = pts[i, k], pts[i, k1], pts[i + 1, k1], pts[i + 1, k]
            uv = lambda p: (p[0] / 4.0, p[1] / 4.0)        # noqa: E731
            if i < rings - 1:
                B.g.tri("det_chips", p0, p1, p2, (uv(p0), uv(p1), uv(p2)), group="phys")
                B.g.tri("det_chips", p0, p2, p3, (uv(p0), uv(p2), uv(p3)), group="phys")
            else:
                B.g.tri("det_chips", p0, p1, top, (uv(p0), uv(p1), uv(top)), group="phys")


def _clip(Pl, x0, y0, x1, y1):
    """polygon clipped to the box (Sutherland-Hodgman)"""
    def cut(Q, inside, cross):
        out = []
        for i in range(len(Q)):
            a, b = Q[i - 1], Q[i]
            ia, ib = inside(a), inside(b)
            if ib:
                if not ia:
                    out.append(cross(a, b))
                out.append(b)
            elif ia:
                out.append(cross(a, b))
        return out

    def xc(xv):
        return lambda a, b: (xv, a[1] + (b[1] - a[1]) * (xv - a[0]) / ((b[0] - a[0]) or 1e-9))

    def yc(yv):
        return lambda a, b: (a[0] + (b[0] - a[0]) * (yv - a[1]) / ((b[1] - a[1]) or 1e-9), yv)
    Q = [tuple(p) for p in Pl]
    for inside, cross in ((lambda p: p[0] >= x0, xc(x0)), (lambda p: p[0] <= x1, xc(x1)),
                          (lambda p: p[1] >= y0, yc(y0)), (lambda p: p[1] <= y1, yc(y1))):
        if not Q:
            break
        Q = cut(Q, inside, cross)
    return Q


def drape(B, P, mat, cell=5.0, dz=0.08, tile=4.0):
    """a surface on the ground over the outline P (a road plate's way: drawn only, the ground is the physics)"""
    P = _ccw(P)
    x0, y0 = np.floor(P.min(0) / cell) * cell
    x1, y1 = np.ceil(P.max(0) / cell) * cell
    n = 0
    for gx in np.arange(x0, x1, cell):
        for gy in np.arange(y0, y1, cell):
            Q = _clip(P, gx, gy, gx + cell, gy + cell)
            # (a corner of the outline on a cell line gives the same point twice: no zero-area triangles - Blender's
            # normals crashed on them)
            Q = [q for i, q in enumerate(Q) if math.hypot(q[0] - Q[i - 1][0], q[1] - Q[i - 1][1]) > 1e-3]
            if len(Q) < 3:
                continue
            Z = [(q[0], q[1], B.ground(float(q[0]), float(q[1])) + dz) for q in Q]
            for k in range(1, len(Z) - 1):
                tri = (Z[0], Z[k], Z[k + 1])
                ar = 0.5 * abs((tri[1][0] - tri[0][0]) * (tri[2][1] - tri[0][1]) - (tri[2][0] - tri[0][0]) * (tri[1][1] - tri[0][1]))
                if ar < 0.01:
                    continue
                B.g.tri(mat, *tri, tuple((p[0] / tile, p[1] / tile) for p in tri))
                n += 1
    return n


def fence(B, P, h=2.0, step=2.5, gap_near=None):
    """precast concrete panel fence round the outline (Street View, the plant road 2026: grey panels, posts a little
    higher)"""
    P = _ccw(P)
    n = 0
    for k in range(len(P)):
        a, b = P[k], P[(k + 1) % len(P)]
        L = float(np.hypot(*(b - a)))
        m = max(1, int(round(L / step)))
        for i in range(m):
            q0, q1 = a + (b - a) * i / m, a + (b - a) * (i + 1) / m
            if gap_near is not None and np.hypot(*((q0 + q1) / 2 - gap_near)) < 4.0:
                continue                                   # the gate
            z0, z1 = B.ground(float(q0[0]), float(q0[1])), B.ground(float(q1[0]), float(q1[1]))
            B.g.quad("det_concrete", (q0[0], q0[1], z0 - 0.2), (q1[0], q1[1], z1 - 0.2), (q1[0], q1[1], z1 + h),
                     (q0[0], q0[1], z0 + h), uv=((0, 0), (L / m / 2.5, 0), (L / m / 2.5, (h + 0.2) / 2.5), (0, (h + 0.2) / 2.5)), double=True)
            e = (q1 - q0) / max(float(np.hypot(*(q1 - q0))), 1e-6)
            B.g.box("det_concrete", (q0[0], q0[1], z0 - 0.3), (0.2, 0.2, h + 0.5), yaw=math.atan2(e[1], e[0]))
            n += 1
    return n


def _lodge(B, P):
    """the gatehouse: white walls with a window band, a flat roof slab well out over them (Street View)"""
    import ajka_landmarks as AL
    P = _ccw(P)
    zg = [B.ground(float(q[0]), float(q[1])) for q in P]
    z_lo, floor = min(zg) - 0.4, float(np.median(zg)) + 0.25
    top = floor + 3.0
    s = 0.0
    for k in range(len(P)):
        p0, p1 = P[k], P[(k + 1) % len(P)]
        AL._wall(B, p0, p1, z_lo, floor + 0.9, "det_socle", 2.7, 2.7, "phys", s)
        AL._wall(B, p0, p1, floor + 0.9, floor + 2.3, "det_glass", 1.6, 1.4, "phys", s)
        s += AL._wall(B, p0, p1, floor + 2.3, top, "det_wall_white", 3.0, 3.0, "phys", s)
    c, u, v, a, b = _rect(P)
    B.g.box("det_clad_grey", (c[0], c[1], top), (2 * a + 2.4, 2 * b + 2.4, 0.35), yaw=math.atan2(u[1], u[0]), group="phys")
    return True


def _shed(B, P):
    """the low building behind the gate: light grey clad walls, flat roof with a parapet"""
    import ajka_landmarks as AL
    P = _ccw(P)
    zg = [B.ground(float(q[0]), float(q[1])) for q in P]
    z_lo, floor = min(zg) - 0.4, float(np.median(zg)) + 0.15
    AL._prism(B, P, z_lo, floor, floor + 5.2, "det_clad_grey", 3.0, 3.0, parapet=0.5, roof="det_roof_grey")
    for k in range(len(P)):                               # a window band on the long sides
        p0, p1 = P[k], P[(k + 1) % len(P)]
        L = float(np.hypot(*(p1 - p0)))
        if L < 10.0:
            continue
        e = (p1 - p0) / L
        n = np.array([e[1], -e[0]]) * 0.04
        q0, q1 = p0 + e * 1.2 + n, p1 - e * 1.2 + n
        B.g.quad("det_window", (q0[0], q0[1], floor + 2.6), (q1[0], q1[1], floor + 2.6), (q1[0], q1[1], floor + 3.6),
                 (q0[0], q0[1], floor + 3.6), uv=((0, 0), ((L - 2.4) / 1.5, 0), ((L - 2.4) / 1.5, 1), (0, 1)))
    return True


def _gate(B):
    (cx, cy), deg, wd = GATE
    d = np.array([math.sin(math.radians(deg)), math.cos(math.radians(deg))])    # along the drive
    p = np.array([-d[1], d[0]])                                                  # across it (to the left)
    c = np.array([cx, cy])
    yaw = math.atan2(p[1], p[0])
    zc = B.ground(cx, cy)
    R, L = c - p * (wd / 2 + 0.8), c + p * (wd / 2 + 0.2)
    zR, zL = B.ground(float(R[0]), float(R[1])), B.ground(float(L[0]), float(L[1]))
    B.g.box("det_concrete", (R[0], R[1], zR - 0.3), (1.6, 0.7, 5.0), yaw=yaw, group="phys")       # the broad pylon
    B.g.box("det_concrete", (L[0], L[1], zL - 0.3), (0.4, 0.4, 4.4), yaw=yaw, group="phys")       # the far post
    m = (R + L) / 2
    B.g.box("det_concrete", (m[0], m[1], zc + 4.0), (float(np.hypot(*(R - L))) + 1.2, 1.4, 0.45), yaw=yaw)
    return 1


def clear_mask(X, Y):
    """no trees on the yards, the buildings and the drive (build_track's tree scatter; OSM's wood covers the yard)"""
    import matplotlib.path as mp
    X, Y = np.asarray(X, float), np.asarray(Y, float)
    m = np.zeros(len(X), bool)
    if not len(X):
        return m
    Q = np.c_[X, Y]
    sel = (X > 4740) & (X < 4910) & (Y > -1420) & (Y < -1110)
    if not sel.any():
        return m
    for P in [CHIP_YARD, APRON, GRAVEL_YARD] + list(OUTLINES.values()):
        m[sel] |= mp.Path(np.asarray(P, float)).contains_points(Q[sel], radius=-3.0) | \
            mp.Path(np.asarray(P, float)).contains_points(Q[sel], radius=3.0)
    (cx, cy), _, _ = GATE
    m[sel] |= np.hypot(Q[sel, 0] - cx, Q[sel, 1] - cy) < 9.0
    return m


def build_building(B, osm_id, P):
    oid = int(osm_id)
    fn = {HALL: _hall, DOME: _dome, LODGE: _lodge, SHED: _shed}.get(oid)
    ok = fn(B, P) if fn else False
    if ok:
        _BUILT.add(oid)
    return ok


def build(B, elements, to_local):
    import works as WK
    n = {}
    for oid, Q in OUTLINES.items():                   # (houses() did not get them: built from the outlines kept here)
        if oid not in _BUILT:
            if build_building(B, oid, np.asarray(Q, float)):
                n["outlines_here"] = n.get("outlines_here", 0) + 1
    n["gate"] = _gate(B)
    # (dz: the ground mesh bulges up to ~0.15 m between the 4 m samples: grass came through)
    n["chip_yard_tris"] = drape(B, CHIP_YARD, "det_chips", cell=4.0, dz=0.14)
    n["apron_tris"] = drape(B, APRON, "det_concrete", cell=4.0, dz=0.16)
    n["gravel_yard_tris"] = drape(B, GRAVEL_YARD, "det_yard", cell=4.0, dz=0.12)
    for (cx, cy), a, b, h, deg in HEAPS:
        _heap(B, np.array([cx, cy]), np.array([math.cos(math.radians(deg)), math.sin(math.radians(deg))]), a, b, h)
    n["chip_heaps"] = len(HEAPS)
    (ax, ay), (bx, by) = FEEDER
    d = np.array([bx - ax, by - ay]) / math.hypot(bx - ax, by - ay)
    w = np.array([-d[1], d[0]]) * 1.4
    A, C = np.array([ax, ay]), np.array([bx, by])
    try:
        WK.gallery(B, np.array([A - w, C - w, C + w, A + w]), clear=7.5, height=2.8)
        n["feeder_conveyor"] = 1
    except Exception as e:  # noqa
        print("[track] plant yard conveyor failed:", e)
    for e in elements or ():
        if e.get("type") == "way" and e.get("id") == SUBSTATION and e.get("geometry"):
            g = [p for p in e["geometry"] if p]
            x, y = to_local(np.array([p["lon"] for p in g]), np.array([p["lat"] for p in g]))
            Q = np.c_[np.ravel(x), np.ravel(y)]
            if np.allclose(Q[0], Q[-1]):
                Q = Q[:-1]
            # the gate where the plant road passes the corner nearest the crossing
            k = int(np.argmin(np.hypot(Q[:, 0] - 4734.0, Q[:, 1] + 1190.0)))
            n["substation_fence_panels"] = fence(B, Q, gap_near=Q[k] + (Q[(k + 1) % len(Q)] - Q[k]) * 0.08)
            n["substation_gravel_tris"] = drape(B, Q, "det_yard", cell=4.0, dz=0.12)     # (a switchyard stands on gravel)
    for k, v in n.items():
        B.notes["plant_" + k] = v


MATS = ["chips", "yard"]                                   # det_chips, det_yard (listed with ajka_landmarks.MATS)


def make_textures(tex_dir):
    """det_chips: the biomass plant's wood-chip heaps and yard (det_mud is the alumina works' red mud); det_yard: the
    gravel storage yard, even all round (det_gravel is the shoulder scan, striped along its length)"""
    import os
    from PIL import Image
    rng = np.random.default_rng(1961)
    n = 512
    f = np.sqrt(np.fft.fftfreq(n)[:, None] ** 2 + np.fft.fftfreq(n)[None] ** 2) * n

    def noise(lo, hi):                                     # band-passed, so the tile is seamless
        g = np.fft.fft2(rng.normal(size=(n, n)))
        g *= np.exp(-((f - (lo + hi) / 2) / (hi - lo)) ** 2)
        h = np.real(np.fft.ifft2(g))
        return (h - h.mean()) / h.std()
    m = 0.45 * noise(3, 10) + 0.35 * noise(30, 70) + 0.35 * noise(90, 200)
    fl = (noise(60, 160) > 1.9).astype(float)               # light fresh chips
    c = np.stack([118 + 14 * m + 40 * fl, 88 + 11 * m + 34 * fl, 56 + 8 * m + 22 * fl], -1)
    Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).save(os.path.join(tex_dir, "det_chips_diff.png"))
    m = 0.4 * noise(2, 8) + 0.3 * noise(40, 90) + 0.45 * noise(120, 250)
    st = (noise(80, 200) > 1.7).astype(float) - (noise(80, 200) > 2.0).astype(float) * 0.6
    c = np.stack([132 + 12 * m + 26 * st, 128 + 12 * m + 25 * st, 118 + 11 * m + 22 * st], -1)
    Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).save(os.path.join(tex_dir, "det_yard_diff.png"))
