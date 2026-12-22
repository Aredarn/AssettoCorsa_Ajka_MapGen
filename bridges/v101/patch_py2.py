s=open("plant_yard.py",encoding="utf-8").read()
o1='''HALL, DOME = -1000057, -1001610                   # Microsoft outline ids (cache_ajka/ms_buildings_area.json)
OUTLINES = {                                      # (the same outlines, local m, for when houses() did not get them)
    HALL: [(4817.5, -1231.5), (4844.0, -1203.4), (4822.1, -1182.8), (4795.6, -1210.9)],
    DOME: [(4830.0, -1182.0), (4844.7, -1194.9), (4852.7, -1185.8), (4838.0, -1172.9)],
}'''
n1='''HALL, DOME = -1000057, -1001610                   # Microsoft outline ids (cache_ajka/ms_buildings_area.json)
LODGE, SHED = -1001778, -1001190                  # the gatehouse and the low grey building behind the gate
OUTLINES = {                                      # (the same outlines, local m, for when houses() did not get them)
    HALL: [(4817.5, -1231.5), (4844.0, -1203.4), (4822.1, -1182.8), (4795.6, -1210.9)],
    DOME: [(4830.0, -1182.0), (4844.7, -1194.9), (4852.7, -1185.8), (4838.0, -1172.9)],
    LODGE: [(4787.1, -1268.7), (4793.6, -1264.4), (4789.4, -1258.0), (4782.9, -1262.3)],
    SHED: [(4799.8, -1251.6), (4789.7, -1236.9), (4783.0, -1241.5), (4793.0, -1256.2)],
}
# the gate from Bartok Bela utca (Street View 2026, looked at only): a concrete frame over the drive - a broad pylon
# by the gatehouse, a thin post on the far side, a flat beam on them; the drive runs NE (60 deg) between the buildings
GATE = ((4779.0, -1256.0), 60.0, 6.4)             # centre, drive direction (deg from north), clear width'''
assert s.count(o1)==1; s=s.replace(o1,n1)
o2='''def build_building(B, osm_id, P):
    oid = int(osm_id)
    ok = _hall(B, P) if oid == HALL else _dome(B, P) if oid == DOME else False'''
n2='''def _lodge(B, P):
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
        m[sel] |= mp.Path(np.asarray(P, float)).contains_points(Q[sel], radius=-3.0) | \\
            mp.Path(np.asarray(P, float)).contains_points(Q[sel], radius=3.0)
    (cx, cy), _, _ = GATE
    m[sel] |= np.hypot(Q[sel, 0] - cx, Q[sel, 1] - cy) < 9.0
    return m


def build_building(B, osm_id, P):
    oid = int(osm_id)
    fn = {HALL: _hall, DOME: _dome, LODGE: _lodge, SHED: _shed}.get(oid)
    ok = fn(B, P) if fn else False'''
assert s.count(o2)==1; s=s.replace(o2,n2)
o3='''    n["chip_yard_tris"] = drape(B, CHIP_YARD, "det_mud", dz=0.07)'''
n3='''    n["gate"] = _gate(B)
    n["chip_yard_tris"] = drape(B, CHIP_YARD, "det_mud", dz=0.07)'''
assert s.count(o3)==1; s=s.replace(o3,n3)
s=s.replace('''  handles(osm_id) / build_building(B, osm_id, P)   the two MS outlines (from detail_build.houses via ajka_landmarks)''','''  - the gate from Bartok Bela utca with its gatehouse and the low building behind it (Street View, looked at only).

  handles(osm_id) / build_building(B, osm_id, P)   the MS outlines (from detail_build.houses via ajka_landmarks)
  clear_mask(X, Y)                                   no trees there (build_track's tree scatter)''')
open("plant_yard.py","w",encoding="utf-8").write(s); print("ok")
