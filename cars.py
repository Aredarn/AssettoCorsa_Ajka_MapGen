"""
cars.py - parked cars for the car parks and the streets: hatchbacks, saloons, estates, SUVs and vans in eight common
colours. Curved body (lofted cross-sections, smooth shading), glasshouse with pillars, wheels with rims, lights,
number plates; ~300 triangles. One material (det_car) with a colour-swatch texture. A plain box inside is the collision.
"""
import math
import numpy as np

N_COL = 8
# per kind: length, body stations (x from the rear to the front: bottom z, shoulder z, half width), glasshouse
# (x of the rear-window base, roof rear, roof front, windscreen base; roof z; half width at the base / roof), wheels (x, r)
KINDS = {
    "hatch": (4.02, [(-2.01, .44, .78, .70), (-1.93, .32, .93, .82), (-1.25, .25, .95, .87), (0.0, .22, .93, .88),
                     (0.95, .23, .93, .87), (1.50, .25, .85, .85), (1.88, .31, .73, .79), (2.01, .40, .62, .66)],
              (-1.90, -1.45, 0.32, 1.02, 1.47, .80, .60), (1.27, .31)),
    "sedan": (4.55, [(-2.27, .46, .82, .70), (-2.18, .34, .95, .82), (-1.45, .26, .98, .88), (0.0, .22, .94, .89),
                     (1.05, .23, .93, .88), (1.70, .25, .84, .86), (2.12, .31, .72, .80), (2.27, .42, .62, .66)],
              (-1.62, -0.95, 0.42, 1.16, 1.43, .80, .59), (1.36, .32)),
    "estate": (4.58, [(-2.29, .46, .84, .72), (-2.22, .34, .96, .83), (-1.45, .26, .97, .88), (0.0, .22, .94, .89),
                      (1.08, .23, .93, .88), (1.72, .25, .85, .86), (2.14, .31, .73, .80), (2.29, .42, .62, .66)],
               (-2.18, -1.92, 0.42, 1.18, 1.47, .80, .62), (1.36, .32)),
    "suv": (4.40, [(-2.20, .52, .95, .74), (-2.14, .40, 1.06, .86), (-1.40, .32, 1.08, .91), (0.0, .28, 1.05, .92),
                   (1.02, .29, 1.04, .91), (1.62, .32, .98, .89), (2.06, .38, .86, .84), (2.20, .48, .74, .70)],
            (-2.08, -1.70, 0.35, 1.08, 1.68, .83, .65), (1.32, .36)),
    "van": (4.95, [(-2.47, .46, 1.02, .88), (-2.45, .34, 1.12, .94), (-1.50, .28, 1.12, .96), (0.0, .26, 1.11, .96),
                   (1.30, .27, 1.10, .95), (1.95, .30, 1.02, .93), (2.36, .36, .86, .87), (2.48, .46, .70, .74)],
            (-2.44, -2.36, 1.02, 1.86, 1.94, .90, .78), (1.55, .34)),
}
PANEL_VAN = ("van",)


def _uv(kind, col=0):
    if kind == "body":
        return ((col % N_COL + 0.5) / N_COL, 0.75)
    k = ("glass", "tyre", "dark", "rim", "head", "tail", "plate", "trim").index(kind)
    return ((k + 0.5) / 8.0, 0.25)


_TPL = {}


def _template(kind):
    """(V, F, part name per vertex) in local coordinates: x forward, y left, z up"""
    if kind in _TPL:
        return _TPL[kind]
    L, st, (gD, gC, gB, gA, zr, hb, hr), (xw, rw) = KINDS[kind]
    V, F, K = [], [], []

    def put(pts, faces, part):
        o = len(V)
        V.extend(pts)
        K.extend([part] * len(pts))
        F.extend([tuple(i + o for i in f) for f in faces])

    def quad(a, b, c, d, part):
        put([a, b, c, d], [(0, 1, 2), (0, 2, 3)], part)
    # body: 9-point cross-sections, lofted
    R = []
    for x, zb, zt, hw in st:
        R.append([(x, -hw * .90, zb), (x, -hw, zb + .36 * (zt - zb)), (x, -hw * .985, zt - .09), (x, -hw * .88, zt - .005),
                  (x, 0.0, zt + .02), (x, hw * .88, zt - .005), (x, hw * .985, zt - .09), (x, hw, zb + .36 * (zt - zb)),
                  (x, hw * .90, zb)])
    n = 9
    pts = [p for r in R for p in r]
    fc = []
    for i in range(len(R) - 1):
        for j in range(n - 1):
            a, b, c, d = i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1
            fc += [(a, b, c), (a, c, d)]
    put(pts, fc, "body")
    for r, rev in ((R[0], False), (R[-1], True)):              # tail and nose
        m = len(r)
        fan = [(0, j, j + 1) if not rev else (0, j + 1, j) for j in range(1, m - 1)]
        put(list(r), fan, "body")

    def zt_at(x):
        return float(np.interp(x, [s_[0] for s_ in st], [s_[2] for s_ in st]))
    zD, zA = zt_at(gD) - .03, zt_at(gA) - .03
    win = "body" if kind in PANEL_VAN else "glass"
    for sg in (-1.0, 1.0):
        a, b = (gD, sg * hb, zD), (gA, sg * hb, zA)
        c, d = (gB, sg * hr, zr), (gC, sg * hr, zr)
        q = (a, b, c, d) if sg < 0 else (b, a, d, c)
        quad(*q, win if kind in PANEL_VAN else "glass")
        # pillars and roof rail, 12 mm proud of the side glass

        def sp(t, h):                                         # t along (0 rear .. 1 front), h up (0 belt .. 1 roof)
            lo = np.array(a) + (np.array(b) - np.array(a)) * t
            up = np.array(d) + (np.array(c) - np.array(d)) * t
            p = lo + (up - lo) * h
            return (p[0], p[1] + sg * .012, p[2])
        strips = [(0.0, .08, 0, 1), (.93, 1.0, 0, 1), (.50, .535, 0, 1), (0.0, 1.0, .90, 1.0)]
        if kind in PANEL_VAN:
            strips = [(.70, .95, .28, .86)]                   # only the cab window
        for t0, t1, h0, h1 in strips:
            p = (sp(t0, h0), sp(t1, h0), sp(t1, h1), sp(t0, h1))
            part = "glass" if kind in PANEL_VAN else "body"
            quad(*(p if sg < 0 else p[::-1]), part)
        # wheels
        for x in (-xw, xw):
            hw = float(np.interp(x, [s_[0] for s_ in st], [s_[3] for s_ in st]))
            m = 10
            an = np.linspace(0, 2 * math.pi, m, endpoint=False)
            yo, yi = sg * (hw + .012), sg * (hw - .20)

            def ring(rad, y):
                return [(x + rad * math.cos(t), y, rw + rad * math.sin(t)) for t in an]

            def fan(rad, y, part):
                put([(x, y, rw)] + ring(rad, y),
                    [(0, 1 + (j + 1) % m, 1 + j) if sg > 0 else (0, 1 + j, 1 + (j + 1) % m) for j in range(m)], part)
            fan(rw + .055, sg * (hw + .004), "dark")          # arch
            fan(rw, yo, "tyre")
            fan(rw * .64, yo + sg * .006, "rim")
            put(ring(rw, yo) + ring(rw, yi), [f for j in range(m) for f in (
                ((j, (j + 1) % m, m + (j + 1) % m), (j, m + (j + 1) % m, m + j)) if sg > 0 else
                ((j, m + (j + 1) % m, (j + 1) % m), (j, m + j, m + (j + 1) % m)))], "tyre")
        # lights
        xf, xr = st[-1][0], st[0][0]
        zf, zb_ = st[-2][2], st[1][2]
        y0, y1 = sg * st[-2][3] * .55, sg * st[-2][3] * .96
        p = ((st[-1][0] + .004, y0 * .98, zf - .16), (st[-2][0] + .05, y1, zf - .16), (st[-2][0] + .02, y1, zf - .04),
             (st[-1][0] - .05, y0, zf - .05))
        quad(*(p if sg > 0 else p[::-1]), "head")
        y0, y1 = sg * st[1][3] * .62, sg * st[1][3] * .97
        zt_ = zb_ if kind != "van" else zb_ + .25
        p = ((st[0][0] - .012, y0, zt_ - .22), (st[1][0] - .012, y1, zt_ - .22), (st[1][0] - .012, y1, zt_ - .05),
             (st[0][0] - .012, y0, zt_ - .05))
        quad(*(p[::-1] if sg > 0 else p), "tail")
    # windscreen, rear window, roof (slightly crowned)
    quad((gA, -hb, zA), (gA, hb, zA), (gB, hr, zr), (gB, -hr, zr), "glass")
    quad((gD, hb, zD), (gD, -hb, zD), (gC, -hr, zr), (gC, hr, zr), "body" if kind in PANEL_VAN else "glass")
    xs = (gC, (gB + gC) / 2, gB)
    pts = [p for x, up in zip(xs, (0.0, .03, 0.0)) for p in ((x, -hr, zr), (x, 0.0, zr + .025 + up), (x, hr, zr))]
    put(pts, [f for i in range(2) for j in range(2) for f in (((i * 3 + j), (i + 1) * 3 + j, (i + 1) * 3 + j + 1),
                                                                 ((i * 3 + j), (i + 1) * 3 + j + 1, i * 3 + j + 1))], "body")
    # grille, plates
    xn, zn = st[-1][0] + .006, st[-1][1]
    quad((xn, -.48, zn - .02), (xn, .48, zn - .02), (xn, .44, zn + .12), (xn, -.44, zn + .12), "dark")
    quad((xn + .006, -.26, zn + .02), (xn + .006, .26, zn + .02), (xn + .006, .26, zn + .13), (xn + .006, -.26, zn + .13), "plate")
    xn, zn = st[0][0] - .010, st[0][1] + .12
    quad((xn, .26, zn), (xn, -.26, zn), (xn, -.26, zn + .11), (xn, .26, zn + .11), "plate")
    V, F = np.array(V, float), np.array(F, np.int64)
    _TPL[kind] = (V, F, K, max(s_[3] for s_ in st), L)
    return _TPL[kind]


def car(B, p, yaw, kind="hatch", col=0, group="phys"):
    V, F, K, hw, L = _template(kind)
    ct, st = math.cos(yaw), math.sin(yaw)
    zg = B.ground(p[0], p[1])
    if getattr(B, "S", None) is not None and B.S.get("net") is not None:
        import roadnet as NET                              # on the asphalt, not on the ground under it
        q_ = np.array([[float(p[0]), float(p[1])]])
        if NET.field_at(B.S, q_)[0] < 0.0:
            zg = float(NET.height(B, B.S, q_)[0])

    def world(W_):
        return np.c_[p[0] + W_[:, 0] * ct - W_[:, 1] * st, p[1] + W_[:, 0] * st + W_[:, 1] * ct, zg + W_[:, 2]]
    uv = {k: _uv(k, col) for k in set(K)}
    B.g.add("det_car", world(V), F, np.array([uv[k] for k in K], float), "vis")
    # collision: a plain box the size of the body, from just above the ground to the roof line (a thin slab at
    # 0.36-0.58 m slid under the driver's car on contact and pushed it down through the road)
    x, y = L / 2 - .12, hw - .06
    zt_ = 1.25 if kind not in PANEL_VAN else 1.75
    Q = np.array([(sx * x, sy * y, z) for z in (.15, zt_) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))], float)
    bf = [(0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7), (4, 5, 6), (4, 6, 7)]
    B.g.add("det_car", world(Q), np.array(bf, np.int64), np.tile(np.array([_uv("dark")]), (8, 1)), group)


def park_bays(B, bays, rng, fill=0.25, cap=70):
    """cars in painted bays (roadnet.bays), nose in or tail in, never all in a row the same"""
    n = 0
    for b in [bays[k] for k in rng.permutation(len(bays))]:
        if n >= min(cap, int(round(fill * len(bays)))):
            break
        p = b["c"] + b["u"] * rng.normal(0, 0.10) + b["v"] * rng.normal(0, 0.18)
        axis = b["v"] if b["l"] > b["w"] else b["u"]
        yaw = math.atan2(axis[1], axis[0]) + (math.pi if rng.random() < 0.35 else 0.0) + rng.normal(0, 0.02)
        car(B, p, yaw, str(rng.choice(["hatch", "hatch", "hatch", "sedan", "estate", "suv", "van"])), int(rng.integers(N_COL)))
        n += 1
    return n


def park(B, poly, rng, fill=0.4, keep_clear=None):
    """cars along the two long edges of a car park outline, nose in"""
    import detail_build as DB
    P = np.asarray(poly, float)
    c, a, b, th = DB.min_rect(P)
    if a < 6 or b < 3.5:
        return 0
    ct, st = math.cos(th), math.sin(th)
    n = 0
    for sgn in (-1, 1):
        v = sgn * max(b - 2.7, 0.0)
        if b < 6.0 and sgn > 0:
            break                                         # narrow strip: one row only
        for u in np.arange(-a + 1.6, a - 1.5, 2.75):
            if rng.random() > fill:
                continue
            p = np.array([c[0] + u * ct - v * st, c[1] + u * st + v * ct])
            if not DB.points_in_poly(np.array([p[0]]), np.array([p[1]]), P)[0]:
                continue
            i, d = B.nearest(*p)
            if d < B.hw + 3.2 or (d < 160 and abs(B.ground(*p) - B.cz[i]) > 2.5):
                continue
            if getattr(B, "sidx", None) is not None and B.sidx.edge_dist(float(p[0]), float(p[1])) < 2.4:
                continue                                  # not on a side street running through the lot
            if keep_clear is not None and keep_clear(p):
                continue
            kind = str(rng.choice(["hatch", "hatch", "hatch", "sedan", "estate", "suv", "van"]))
            yaw = th + math.pi / 2 + (math.pi if rng.random() < 0.5 else 0.0) + rng.normal(0, 0.03)
            car(B, p, yaw, kind, int(rng.integers(N_COL)))
            n += 1
    return n
