"""Ajka's landmarks as they stand (aerial photo, Street View, the driver's word), instead of the generic house:
  Savhaz (gallery-access slab, ground + 9, flat roof), the town hall (Varosi Onkormanyzat, opposite the Savhaz by the
  big car park), the VMK (cultural centre behind it: white, ribbon windows, brick base - not in OSM, traced), the
  Kossuth school (yellow, two tall storeys, pediment over the entrance, brown roof), the hospital (main block ground + 7,
  wings, helipad), the ice rink (barrel-vault silver hall), McDonald's (OSM has only the plot), the Kispiac market.
    handles(osm_id) / build_building(B, osm_id, P, tags) - from detail_build.houses
    build_extras(B, elements, to_local)                   - the ones OSM has no building for
    make_textures(tex_dir), MATS                          - their materials (det_lm_*)"""
import math

import numpy as np

# osm way id -> spec
SPECS = {
    276220372: dict(kind="gallery", levels=10, name="Savhaz"),
    276220373: dict(kind="office", levels=6, tile="lm_office", name="Varosi Onkormanyzat"),
    172545054: dict(kind="school", levels=2, name="Kossuth epulet"),
    268943874: dict(kind="hospital", levels=8, name="korhaz fo"),
    # Tosokberend, Szent Istvan ut: Szent Istvan kiraly church (v98, the driver: "missing"; the widened streets had pushed it out)
    173818086: dict(kind="berend", name="Szent Istvan kiraly templom"),
    268943903: dict(kind="office", levels=4, tile="lm_hosp"),
    268943982: dict(kind="office", levels=4, tile="lm_hosp"),
    268944008: dict(kind="office", levels=3, tile="lm_hosp"),
    268944037: dict(kind="office", levels=3, tile="lm_hosp"),
    962862344: dict(kind="vault", name="Jegcsarnok"),
    1531381178: dict(kind="mcd", name="McDonald's"),
    269170183: dict(kind="busstation"),
    # fuel stations (aerial photo: OSM's outline is the canopy; the shop beside it is a flat box)
    173190589: dict(kind="canopy", brand="shell"),
    172706988: dict(kind="canopy", brand="mol"),
    895037811: dict(kind="canopy", brand="mpetrol", shop=True),
    173190590: dict(kind="shop", brand="shell"),
    172706985: dict(kind="shop", brand="mol"),
    # point towers by their shadows on the aerial photo: ground + 9 (long blocks stay 4-6, the driver)
    320460805: dict(kind="levels", levels=11),
    540610875: dict(kind="levels", levels=11),
    # the Kaszino by the Kispiac (the driver; Mapillary 2019-20): one storey, white walls, a steep brown roof with
    # little dark timber gables along the street side, a porch on red-brown posts along Sport utca
    172546117: dict(kind="kaszino", name="Kaszino"),
}
# the stations whose generic canopy (landmarks.fuel_station) is replaced here: OSM node (lat, lon)
FUEL_NODES = [(47.1135113, 17.5496404), (47.112167, 17.555417), (47.1185271, 17.5460779)]
# point blocks of about six storeys (shadow ~17-20 m, Street View of Kohasz u.)
SIX = (172568309, 172533826, 172839028, 172839067, 172533827, 172543820, 172533825, 172554918, 172533824, 172543819)
for _i in SIX:
    SPECS.setdefault(_i, dict(kind="levels", levels=6))


def fuel_skip(to_local):
    """local positions of the stations built here (landmarks.build_extras leaves them alone)"""
    out = []
    for la, lo in FUEL_NODES:
        x, y = to_local(np.array([lo]), np.array([la]))
        out.append(np.array([float(np.ravel(x)[0]), float(np.ravel(y)[0])]))
    return out
# traced on the aerial photo (lat, lon): the VMK - Nagy Laszlo Varosi Muvelodesi Kozpont (cinema, theatre, library)
TRACED = [dict(kind="vmk", poly=[(47.105321, 17.5612888), (47.1054956, 17.561972), (47.105079, 17.5622117),
                                 (47.1049081, 17.5615233)]),
          # Coop Kft at the Bode roundabout (the driver: building B on the aerial photo): a two-storey hall, grey
          # cladding, blue sheet roof, the shop front with its sign towards the car park
          dict(kind="coop", poly=[(47.0940012, 17.5622769), (47.0939666, 17.5626178), (47.0939217, 17.5626157),
                                  (47.093871, 17.5632721), (47.0936738, 17.5632363), (47.0937024, 17.5627633),
                                  (47.093442, 17.5627376), (47.0934652, 17.5625015), (47.0937346, 17.5625276),
                                  (47.0937771, 17.5622397)])]
HELIPADS = [(4807.0, 238.0)]
# Bode (the driver: A the bread factory, D the timber yard; aerial photo, local x, y): the bread factory's white
# delivery vans in two rows nose to nose (x, y from, y to, yaw), the timber yard's stacks of sawn boards
# (x from, x to, y from, y to, stack length along x, step along y)
BAKERY_VANS = [(4929.5, -1699.0, -1724.0, math.pi), (4935.5, -1699.0, -1724.0, 0.0)]
TIMBER_STACKS = [(4590.0, 4601.0, -1852.0, -1897.0, 6.0, 3.4), (4615.0, 4625.0, -1875.0, -1891.0, 5.0, 3.0),
                 (4634.0, 4662.0, -1851.0, -1867.0, 5.0, 3.2), (4637.0, 4655.0, -1880.0, -1896.0, 5.0, 3.4),
                 (4528.0, 4540.0, -1880.0, -1925.0, 5.5, 3.4)]                     # local x, y (the H on the hospital lawn, aerial photo)
KISPIAC = 1007405895
MATS = ["lm_hosp2", "lm_hosp0", "lm_hosp_low", "lm_gallery", "lm_office", "lm_hosp", "lm_school", "lm_silver", "lm_mcd_dark", "lm_mcd_wood", "lm_red",
        "lm_yellow", "lm_helipad", "lm_vmk", "lm_brick", "lm_glass", "lm_roof_brown", "lm_parapet", "beacon_red",
        "lm_timber", "lm_porch", "lm_coop", "lm_planks"]
MATS += ["chips", "yard"]                                  # v101: the power plant's yard (plant_yard.MATS)


def handles(osm_id):
    try:
        import plant_yard as PY_                  # v101: the woodchip hall and store by the Gyar utca crossing
        return int(osm_id) in SPECS or PY_.handles(osm_id)
    except (TypeError, ValueError):
        return False


# ------------------------------------------------------------------ geometry
def _ccw(P):
    P = np.asarray(P, float)
    if len(P) > 2 and np.allclose(P[0], P[-1]):
        P = P[:-1]
    a = 0.5 * float(np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1]))
    return P if a > 0 else P[::-1]


def _wall(B, p0, p1, z0, z1, mat, tw, th, group="phys", u0=0.0, v0=0.0):
    """a wall quad whose texture tiles every tw m along and th m up (floor tiles line up storey by storey)"""
    L = float(np.hypot(*(np.asarray(p1) - p0)))
    B.g.quad(mat, (p0[0], p0[1], z0), (p1[0], p1[1], z0), (p1[0], p1[1], z1), (p0[0], p0[1], z1),
             uv=((u0 / tw, v0), ((u0 + L) / tw, v0), ((u0 + L) / tw, v0 + (z1 - z0) / th), (u0 / tw, v0 + (z1 - z0) / th)),
             group=group)
    return L


def _cap(B, P, z, mat, tile=4.0, down=False):
    import landmarks as LM
    LM.flat_cap(B, P, z, mat, tile=tile, down=down)


def _ground(B, P):
    zg = np.array([B.ground(float(x), float(y)) for x, y in P])
    return float(zg.min()) - 0.5, float(np.median(zg)) + 0.15


def _prism(B, P, z_lo, floor, top, mat, tw, th, group="phys", base_mat="det_socle", parapet=0.9, roof="det_concrete"):
    """walls on the footprint (a plinth to the ground), flat roof with a parapet"""
    P = _ccw(P)
    u = 0.0
    for k in range(len(P)):
        p0, p1 = P[k], P[(k + 1) % len(P)]
        _wall(B, p0, p1, z_lo, floor + 0.3, base_mat, 2.7, 2.7, group, u)
        u += _wall(B, p0, p1, floor + 0.3, top, mat, tw, th, group, u)
        if parapet:
            _wall(B, p0, p1, top, top + parapet, "det_lm_parapet", 3.0, 3.0, "vis")
    _cap(B, P, top + (0.15 if parapet else 0.0), roof)
    return P


def _frame(P):
    import detail_build as DB
    c, a, b, th = DB.min_rect(P)
    return np.asarray(c, float), a, b, th


def _hip(B, c, th, a, b, z, pitch, over, mat):
    """hip roof over the rectangle centre c, half sizes a (along th) >= b"""
    import places as PL
    u = np.array([math.cos(th), math.sin(th)])
    v = np.array([-u[1], u[0]])
    PL._hip_roof(B, c, u, v, a, b, z, pitch, over, mat=mat)


# ------------------------------------------------------------------ the buildings
def build_building(B, osm_id, P, tags):
    import plant_yard as PY_
    if PY_.handles(osm_id):
        return PY_.build_building(B, osm_id, _ccw(P))
    sp = SPECS.get(int(osm_id))
    if sp is None:
        return False
    P = _ccw(P)
    try:
        if sp["kind"] == "levels":
            return False                                  # (only the storeys: handled by tags())
        fn = {"gallery": _gallery, "office": _office, "school": _school, "vault": _vault, "mcd": _mcd,
              "busstation": _busstation, "canopy": _canopy, "shop": _shop, "kaszino": _kaszino,
              "hospital": _hospital, "berend": _berend_church}[sp["kind"]]
    except KeyError:
        return False
    ok = fn(B, P, sp)
    if ok:
        B.notes["ajka_landmarks"] = B.notes.get("ajka_landmarks", 0) + 1
    return ok


def _gallery(B, P, sp):
    """the Savhaz: a long slab, open access galleries on the long side to the street (white slab edges, railings),
    brown brick infill between, flat roof"""
    z_lo, floor = _ground(B, P)
    fh = 2.85
    top = floor + 0.6 + sp["levels"] * fh
    _prism(B, P, z_lo, floor, top, "det_lm_gallery", 3.0, fh)
    # the galleries: on the long side nearest a road, every floor a slab 1.5 m out with a parapet
    n = len(P)
    L = [float(np.hypot(*(P[(i + 1) % n] - P[i]))) for i in range(n)]
    longs = [i for i in range(n) if L[i] > 0.6 * max(L)]
    mids = [(P[i] + P[(i + 1) % n]) / 2 for i in longs]
    i = longs[int(np.argmin([B.road_dist(float(m[0]), float(m[1])) for m in mids]))]
    p0, p1 = P[i], P[(i + 1) % n]
    d = (p1 - p0) / L[i]
    out = np.array([d[1], -d[0]])                     # outward for a ccw footprint
    yaw = math.atan2(d[1], d[0])
    mid = (p0 + p1) / 2 + out * 0.75
    for f in range(1, sp["levels"]):
        zf = floor + 0.6 + f * fh
        B.g.box("det_lm_parapet", (mid[0], mid[1], zf - 0.22), (L[i] - 0.2, 1.5, 0.22), yaw=yaw)
        a, b = p0 + out * 1.5, p1 + out * 1.5
        _wall(B, a, b, zf, zf + 1.0, "det_lm_parapet", 3.0, 3.0, "vis")
        _wall(B, b, a, zf, zf + 1.0, "det_lm_parapet", 3.0, 3.0, "vis")
    # stair towers at both ends of the gallery
    for e in (p0 + d * 2.0, p1 - d * 2.0):
        for o_ in (2.2, 1.8, 1.4, 1.0, 0.6):          # (v101: its corner not over the service road beside it)
            c = e + out * o_
            if min(B.road_dist(float(q[0]), float(q[1])) for q in (c + out * 1.5 - d * 1.6, c + out * 1.5, c + out * 1.5 + d * 1.6)) > B.hw + 0.25:
                break
        B.g.box("det_lm_parapet", (c[0], c[1], floor), (3.2, 3.0, top - floor + 1.2), yaw=yaw)
    return True


def _office(B, P, sp):
    """flat-roofed block (town hall, hospital): storey bands with ribbon windows; the hospital's main block has its
    glazed stair and lift tower at one end"""
    z_lo, floor = _ground(B, P)
    fh = 3.3
    top = floor + 0.4 + sp["levels"] * fh
    _prism(B, P, z_lo, floor, top, "det_" + sp.get("tile", "lm_office"), 3.6, fh)
    if sp.get("stair"):
        c, a, b, th = _frame(P)
        u = np.array([math.cos(th), math.sin(th)])
        q = c + u * (a + 3.0)
        B.g.box("det_lm_glass", (q[0], q[1], floor), (6.0, 8.0, top - floor + 3.0), yaw=th)
        # rooftop plant room
        B.g.box("det_lm_parapet", (c[0], c[1], top), (min(2 * a, 18.0), min(2 * b, 9.0), 3.0), yaw=th)
    return True


def _hospital(B, P, sp):
    """the Magyar Imre hospital (Street View + aerial photo): a three-armed star of ground floor + 7 with long green and
    white bands, plain white gable ends with a red-brown open escape stair on two of them; low annexes at the west end
    and between the north arms, a two-storey beige block in the east yard. Before v98 the whole outline, annexes and
    all, stood eight storeys high."""
    # metres from 47.1113, 17.5653 (the points are the OSM outline's own corners): local frame from the outline itself
    ref = np.array([[-31, 26], [-1, 23], [11, 37], [0, 45], [17, 64], [27, 56], [31, 53], [34, 58], [37, 56], [34, 51], [38, 47],
                    [19, 25], [25, 7], [35, 11], [48, -21], [29, -28], [27, -22], [21, -24], [11, 4], [-28, 9], [-28, 6],
                    [-25, -2], [-36, -5], [-41, 11], [-40, 17], [-37, 18], [-36, 21], [-31, 21]], float)
    off = (P.min(0) + P.max(0)) / 2 - (ref.min(0) + ref.max(0)) / 2
    Q = lambda L: _ccw(np.array(L, float) + off)          # noqa: E731
    star = Q([(-28, 9), (11, 4), (21, -24), (29, -28), (48, -21), (35, 11), (25, 7), (19, 25), (38, 47), (31, 53), (27, 56),
              (11, 37), (-1, 23), (-31, 26)])
    z_lo, floor = _ground(B, star)
    fh = 3.3
    top = floor + 0.3 + sp["levels"] * fh
    n = len(star)
    gables = [off + g for g in (np.array([-29.5, 17.5]), np.array([38.5, -24.5]), np.array([32.5, 51.5]))]
    for k in range(n):
        p0, p1 = star[k], star[(k + 1) % n]
        m = (p0 + p1) / 2
        _wall(B, p0, p1, z_lo, floor + 0.3, "det_socle", 2.7, 2.7, "phys")
        if min(float(np.hypot(*(m - g))) for g in gables) < 7.0:
            _wall(B, p0, p1, floor + 0.3, top, "det_lm_hosp0", 3.6, fh, "phys")
        else:
            _wall(B, p0, p1, floor + 0.3, floor + 0.3 + fh, "det_lm_hosp", 3.6, fh, "phys")
            _wall(B, p0, p1, floor + 0.3 + fh, top, "det_lm_hosp2", 3.6, fh, "phys")
        _wall(B, p0, p1, top, top + 0.9, "det_lm_parapet", 3.0, 3.0, "vis")
    _cap(B, star, top + 0.15, "det_concrete")
    c0 = off + np.array([15.0, 18.0])
    B.g.box("det_lm_hosp0", (c0[0], c0[1], top), (16.0, 9.0, 3.2), yaw=0.9)                  # lift machinery
    # the escape stairs: flights zigzagging between landings, red-brown, outside two gable ends
    for a, b in (((-31, 26), (-28, 9)), ((29, -28), (48, -21))):
        a, b = np.array(a, float) + off, np.array(b, float) + off
        d = (b - a) / float(np.hypot(*(b - a)))
        o = np.array([d[1], -d[0]])
        if (o @ ((a + b) / 2 - star.mean(0))) < 0:
            o = -o
        mid, yaw = (a + b) / 2 + o * 1.5, math.atan2(d[1], d[0])
        for f in range(1, sp["levels"]):
            zf = floor + 0.3 + f * fh
            B.g.box("det_lm_porch", (mid[0], mid[1], zf - 0.16), (6.4, 2.8, 0.16), yaw=yaw)
            for s, e in ((mid - d * 3.2 + o * 1.4, mid + d * 3.2 + o * 1.4), (mid - d * 3.2 - o * 1.3, mid - d * 3.2 + o * 1.4),
                         (mid + d * 3.2 + o * 1.4, mid + d * 3.2 - o * 1.3)):
                _wall(B, s, e, zf, zf + 1.0, "det_lm_porch", 2.0, 2.0, "vis")
                _wall(B, e, s, zf, zf + 1.0, "det_lm_porch", 2.0, 2.0, "vis")
        for s in (-3.1, 3.1):
            q = mid + d * s + o * 1.3
            B.g.box("det_lm_porch", (q[0], q[1], z_lo), (0.25, 0.25, top - z_lo), yaw=yaw)
    # the low parts
    for L, lv, tile in (([(-41, 11), (-36, -5), (-25, -2), (-28, 9), (-31, 21), (-37, 18)], 1, "lm_hosp_low"),
                        ([(0, 45), (17, 64), (27, 56), (11, 37)], 2, "lm_hosp"),
                        ([(53, 8), (60, 10.5), (70, -17), (63, -20)], 2, "lm_hosp_low")):
        q = Q(L)
        if min(B.road_dist(float(x), float(y)) for x, y in q) < B.hw + 0.3 and lv == 2 and L[0][0] == 53:
            q = q + np.array([2.0, 0.8])
        zl, fl = _ground(B, q)
        _prism(B, q, zl, fl, fl + 0.3 + lv * 3.6, "det_" + tile, 3.6, 3.6)
    return True


def _berend_church(B, P, sp):
    """the Roman Catholic church of Tosokberend (Street View, July 2021): white baroque, a cruciform nave under a brown
    hipped roof, red plinth, a three-stage tower in the middle of the front with the door, a clock, louvred bell
    openings and a dark bulbous helm with a gold cross"""
    import bld as BD
    z_lo, floor = _ground(B, P)
    eave = floor + 10.4
    n = len(P)
    cen = P.mean(0)
    A = BD.Acc()
    for k in range(n):
        p0, p1 = P[k], P[(k + 1) % n]
        L = float(np.hypot(*(p1 - p0)))
        _wall(B, p0, p1, z_lo, floor + 0.7, "det_lm_porch", 2.0, 2.0, "phys")
        _wall(B, p0, p1, floor + 0.7, eave, "det_wall_white", 3.0, 3.0, "phys")
        if L > 4.0:
            BD.church_wall(A, p0, (p1 - p0) / L, L, floor, eave, True)
    # the front: the edge furthest to the south-east; the axis runs back from it
    mids = [(P[k] + P[(k + 1) % n]) / 2 for k in range(n)]
    k = int(np.argmax([float((m - cen) @ np.array([0.63, -0.77])) for m in mids]))
    d = P[(k + 1) % n] - P[k]
    d = d / float(np.hypot(*d))
    o = np.array([d[1], -d[0]])                           # out of the front, towards the street
    th = math.atan2(o[1], o[0])
    t = (P - mids[k]) @ o
    half = 0.5 * float(np.hypot(*(P[(k + 1) % n] - P[k])))
    back = float(t.min())
    _hip(B, mids[k] + o * back / 2, th, -back / 2, half, eave, 40.0, 0.5, "det_lm_roof_brown")
    s = (P - mids[k]) @ d
    wide = [i for i in range(n) if abs(s[i]) > half + 1.5]
    if wide:
        u0, u1 = float(min(t[i] for i in wide)), float(max(t[i] for i in wide))
        s0, s1 = float(s.min()), float(s.max())
        _hip(B, mids[k] + o * (u0 + u1) / 2 + d * (s0 + s1) / 2, th + math.pi / 2, (s1 - s0) / 2, (u1 - u0) / 2, eave, 37.0, 0.5,
             "det_lm_roof_brown")
    # the tower, a third of it in front of the facade
    c = mids[k] - o * 1.6
    z = floor
    for i, (side, h) in enumerate(((6.4, 14.0), (5.6, 6.6), (4.9, 6.6))):
        B.g.box("det_wall_white", (c[0], c[1], z - (0.5 if i == 0 else 0.0)), (side, side, h + (0.5 if i == 0 else 0.0)), yaw=th, tile=1.0,
                group="phys" if i == 0 else "far")
        B.g.box("det_wall_white", (c[0], c[1], z + h - 0.35), (side + 0.9, side + 0.9, 0.35), yaw=th, tile=1.0)
        for j in range(4):
            a_ = th + j * math.pi / 2
            nn = np.array([math.cos(a_), math.sin(a_)])
            dd = np.array([-nn[1], nn[0]])
            fr = BD.Fr(c + nn * side / 2 - dd * side / 2, dd)
            m = side / 2
            for q in (.35, side - .35):
                fr.box(A, "white", q - .35, q + .35, 0, .14, z + .6, z + h - .4, "flr")
            if i == 0:
                fr.box(A, "white", -.1, side + .1, 0, .2, z + .5, z + .75, "ft")
                if j == 0:
                    fr.q(A, "d_church", m - 1.0, m + 1.0, z - .02, z + 3.2, .06)
                    fr.box(A, "white", m - 1.6, m + 1.6, 0, .35, z + 3.6, z + 3.85, "ftb")
                if j != 2:
                    fr.q(A, "w_church", m - .95, m + .95, z + 7.6, z + 11.2, .05)
            elif i == 1:
                fr.q(A, "w_attic", m - .7, m + .7, z + 2.6, z + 4.2, .05)
            else:
                fr.q(A, "louvre", m - .75, m + .75, z + 1.2, z + 4.2, .05)
                fr.q(A, "clock", m - .75, m + .75, z + 4.55, z + 6.05, .06)
        z += h
    e = 2.75
    R = []
    for zz, r, sq in ((0, e, 1), (.7, e * .92, 0), (1.5, e * .78, 0), (2.2, e * .5, 0), (2.7, e * .42, 0), (3.6, e * .4, 0), (3.8, e * .5, 0),
                      (4.8, e * .36, 0), (6.0, .05, 0)):
        ring = []
        for j in range(8):
            a_ = (j - .5) * math.pi / 4
            f = r / max(abs(math.cos(a_)), abs(math.sin(a_))) if sq else r * 1.06
            ring.append((c[0] + f * math.cos(a_ + th), c[1] + f * math.sin(a_ + th), z + zz))
        R.append(ring)
    for q0, q1 in zip(R[:-1], R[1:]):
        for j in range(8):
            i = (j + 1) % 8
            A.poly("slate", [q0[j], q0[i], q1[i], q1[j]])
    zt = z + 6.0
    X = lambda u, v: (c[0] + d[0] * u, c[1] + d[1] * u, v)  # noqa: E731
    A.both("gold", [X(-.06, zt - .2), X(.06, zt - .2), X(.06, zt + 2.0), X(-.06, zt + 2.0)])
    A.both("gold", [X(-.55, zt + 1.25), X(.55, zt + 1.25), X(.55, zt + 1.37), X(-.55, zt + 1.37)])
    # steps before the door
    q = c + o * (3.2 + 0.9)
    B.g.box("det_concrete", (q[0], q[1], z_lo), (1.8, 4.2, floor - 0.05 - z_lo), yaw=th, group="phys")
    A.flush(B.g, "far")
    B.notes["churches_own"] = B.notes.get("churches_own", 0) + 1
    return True


def _school(B, P, sp):
    """the Kossuth school: yellow plaster, two tall storeys over a raised ground floor, brown hip roof over each wing,
    a classical pediment with four pilasters over the entrance on the street side"""
    import detail_build as DB
    z_lo, floor = _ground(B, P)
    fh = 3.6
    top = floor + 0.9 + sp["levels"] * fh
    parts = DB.rect_parts(P) or [P]
    for q in parts:
        q = _ccw(q)
        u = 0.0
        for k in range(len(q)):
            p0, p1 = q[k], q[(k + 1) % len(q)]
            _wall(B, p0, p1, z_lo, floor + 0.9, "det_socle", 2.7, 2.7, "phys", u)
            u += _wall(B, p0, p1, floor + 0.9, top, "det_lm_school", 3.2, fh, "phys", u)
        c, a, b, th = _frame(q)
        _hip(B, c, th, a, b, top, 33.0, 0.6, "det_lm_roof_brown")
    # the entrance: the outline edge nearest a road
    n = len(P)
    mids = [(P[i] + P[(i + 1) % n]) / 2 for i in range(n)]
    i = int(np.argmin([B.road_dist(float(m[0]), float(m[1])) for m in mids]))
    p0, p1 = P[i], P[(i + 1) % n]
    L = float(np.hypot(*(p1 - p0)))
    d = (p1 - p0) / L
    out = np.array([d[1], -d[0]])
    w = min(14.0, L * 0.7)
    cmid = (p0 + p1) / 2
    a, b = cmid - d * w / 2 + out * 0.6, cmid + d * w / 2 + out * 0.6
    yaw = math.atan2(d[1], d[0])
    B.g.box("det_lm_school", ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, floor + 0.9), (w, 1.2, top - floor - 0.9), yaw=yaw)
    zt = top + 0.3
    apex = zt + w * 0.22
    tuv = ((0, 0), (w / 3.2, 0), (w / 6.4, (apex - zt) / 3.6))
    B.g.tri("det_lm_school", (a[0], a[1], zt), (b[0], b[1], zt), (cmid[0] + out[0] * 1.2, cmid[1] + out[1] * 1.2, apex), tuv)
    B.g.tri("det_lm_school", (b[0], b[1], zt), (a[0], a[1], zt), (cmid[0] + out[0] * 1.2, cmid[1] + out[1] * 1.2, apex), tuv)
    B.g.box("det_lm_parapet", ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, top), (w + 0.4, 1.4, 0.3), yaw=yaw)
    for k in range(4):
        pp = a + d * (w * (0.12 + 0.253 * k)) + out * 0.7
        B.g.box("det_lm_parapet", (pp[0], pp[1], floor + 0.9), (0.6, 0.4, top - floor - 0.9), yaw=yaw)
    # steps and the school's name board
    s = cmid + out * 2.2
    B.g.box("det_concrete", (s[0], s[1], z_lo), (w * 0.6, 3.0, floor + 0.9 - z_lo), yaw=yaw, group="phys")
    return True


def _vault(B, P, sp):
    """the ice rink: low walls, a silver barrel vault along the long axis, glazed entrance at one end"""
    z_lo, floor = _ground(B, P)
    c, a, b, th = _frame(P)
    u = np.array([math.cos(th), math.sin(th)])
    v = np.array([-u[1], u[0]])
    wall_h = 6.0
    rise = min(9.0, 0.45 * b)
    zw = floor + wall_h
    # walls on the bounding rectangle (the outline is a rectangle)
    R = [c - u * a - v * b, c + u * a - v * b, c + u * a + v * b, c - u * a + v * b]
    for k in range(4):
        _wall(B, R[k], R[(k + 1) % 4], z_lo, zw, "det_clad_grey", 3.0, 3.0, "phys")
    nseg = 16
    ts = np.linspace(-1, 1, nseg + 1)
    prof = [(t * b, zw + rise * (1 - t * t)) for t in ts]
    for j in range(nseg):
        (y0, z0), (y1, z1) = prof[j], prof[j + 1]
        q00, q01 = c - u * (a + 0.4) + v * y0, c - u * (a + 0.4) + v * y1
        q10, q11 = c + u * (a + 0.4) + v * y0, c + u * (a + 0.4) + v * y1
        B.g.quad("det_lm_silver", (q00[0], q00[1], z0), (q10[0], q10[1], z0), (q11[0], q11[1], z1), (q01[0], q01[1], z1),
                 uv=((0, j / nseg * 4), (2 * a / 4.0, j / nseg * 4), (2 * a / 4.0, (j + 1) / nseg * 4), (0, (j + 1) / nseg * 4)),
                 group="phys")
        # the end walls under the vault
        for sgn in (-1, 1):
            e0, e1 = c + u * a * sgn + v * y0, c + u * a * sgn + v * y1
            m0, m1 = c + u * a * sgn + v * y0, c + u * a * sgn + v * y1
            B.g.quad("det_clad_grey", (e0[0], e0[1], zw), (e1[0], e1[1], zw), (m1[0], m1[1], z1), (m0[0], m0[1], z0),
                     double=True)
    # entrance: glass front on the end nearer a road
    ends = [c - u * a, c + u * a]
    e = ends[int(np.argmin([B.road_dist(float(q[0]), float(q[1])) for q in ends]))]
    sg = 1.0 if np.allclose(e, ends[1]) else -1.0
    g0, g1 = e - v * b * 0.5 + u * sg * 0.08, e + v * b * 0.5 + u * sg * 0.08
    B.g.quad("det_lm_glass", (g0[0], g0[1], floor), (g1[0], g1[1], floor), (g1[0], g1[1], floor + 4.5),
             (g0[0], g0[1], floor + 4.5), double=True)
    cc = e + u * sg * 2.5
    B.g.box("det_lm_parapet", (cc[0], cc[1], floor + 4.5), (5.0, b * 1.1, 0.4), yaw=th)
    return True


def _mcd(B, P, sp):
    """McDonald's: one storey, glass all round below, dark grey cladding with a wood-look band above, flat roof; a
    tall red and yellow pylon by the drive-thru (no logo)"""
    z_lo, floor = _ground(B, P)
    P = _ccw(P)
    u = 0.0
    for k in range(len(P)):
        p0, p1 = P[k], P[(k + 1) % len(P)]
        _wall(B, p0, p1, z_lo, floor + 0.3, "det_socle", 2.7, 2.7, "phys", u)
        _wall(B, p0, p1, floor + 0.3, floor + 3.0, "det_lm_glass", 3.0, 2.7, "phys", u)
        _wall(B, p0, p1, floor + 3.0, floor + 4.0, "det_lm_mcd_wood", 2.0, 1.0, "phys", u)
        u += _wall(B, p0, p1, floor + 4.0, floor + 5.2, "det_lm_mcd_dark", 3.0, 1.2, "phys", u)
    _cap(B, P, floor + 5.2, "det_concrete")
    # a taller box over the entrance (the brand's front) in red
    c, a, b, th = _frame(P)
    uu = np.array([math.cos(th), math.sin(th)])
    q = c + uu * (a - 2.0)
    B.g.box("det_lm_red", (q[0], q[1], floor + 3.0), (4.0, 2 * b + 0.4, 3.4), yaw=th)
    # pylon: the plot corner farthest from the building's centre towards the road
    best, bd = None, 1e9
    for t in np.linspace(0, 2 * math.pi, 16, endpoint=False):
        p = c + np.array([math.cos(t), math.sin(t)]) * (a + 9.0)
        rd = B.road_dist(float(p[0]), float(p[1]))
        if 2.5 < rd - B.hw < bd:
            best, bd = p, rd - B.hw
    if best is not None:
        zg = B.ground(float(best[0]), float(best[1]))
        B.g.box("det_lm_mcd_dark", (best[0], best[1], zg - 0.3), (0.7, 0.7, 12.3), yaw=th)
        B.g.box("det_lm_red", (best[0], best[1], zg + 12.0), (2.6, 0.6, 2.6), yaw=th)
        B.g.box("det_lm_yellow", (best[0], best[1], zg + 12.6), (1.8, 0.66, 1.4), yaw=th)
    return True


def tags(osm_id, tags_):
    """storeys set here (point towers) as OSM tags for the generic block builder"""
    sp = SPECS.get(int(osm_id)) if osm_id is not None else None
    if sp and sp["kind"] == "levels":
        t = dict(tags_)
        t["building:levels"] = str(sp["levels"])
        t["building"] = "apartments"
        return t
    return tags_


def _canopy(B, P, sp):
    """a filling-station canopy on the outline: white flat roof 5 m up, a fascia band in the brand's colours, posts,
    pump islands along its long axis under it; a flat-roofed shop beside it where OSM has none"""
    zg = np.array([B.ground(float(x), float(y)) for x, y in P])
    z0 = float(np.median(zg))
    zu, th = z0 + 5.0, 0.9
    band = "det_fuel_%s" % sp.get("brand", "generic")
    import landmarks as LM
    LM.flat_cap(B, P, zu + th, "det_wall_white")
    LM.flat_cap(B, P, zu, "det_wall_white", down=True)
    for k in range(len(P)):
        p0, p1 = P[k], P[(k + 1) % len(P)]
        _wall(B, p0, p1, zu, zu + th, band, 6.0, th, "vis")
        _wall(B, p1, p0, zu, zu + th, band, 6.0, th, "vis")
    c, a, b, ang = _frame(P)
    u = np.array([math.cos(ang), math.sin(ang)])
    v = np.array([-u[1], u[0]])
    na = max(2, int(2 * a / 9.0) + 1)
    for i in np.linspace(-a + 2.0, a - 2.0, na):
        for j in (-b * 0.45, b * 0.45):
            q = c + u * i + v * j
            B.g.box("det_clad_grey", (q[0], q[1], z0 - 0.3), (0.45, 0.45, zu - z0 + 0.35), yaw=ang, group="phys")
    for j in np.linspace(-b * 0.5, b * 0.5, max(2, int(b / 3.5))):
        q = c + v * j
        B.g.box("det_concrete", (q[0], q[1], z0 - 0.1), (2 * a * 0.7, 1.2, 0.3), yaw=ang, group="phys")
        for i in np.linspace(-a * 0.5, a * 0.5, max(2, int(a / 4.0))):
            r = q + u * i
            B.g.box("det_clad_grey", (r[0], r[1], z0 + 0.2), (0.8, 0.5, 1.8), yaw=ang, group="phys")
            B.g.box(band, (r[0], r[1], z0 + 1.6), (0.84, 0.54, 0.35), yaw=ang)
    if sp.get("shop"):
        # the shop on the long side away from the nearest road
        sides = [c + v * (b + 8.0), c - v * (b + 8.0)]
        s = max(sides, key=lambda q: B.road_dist(float(q[0]), float(q[1])))
        sgn = 1.0 if np.allclose(s, sides[0]) else -1.0
        cs = c + v * sgn * (b + 1.5 + 5.5)
        R = [cs + u * x_ + v * y_ for x_, y_ in ((-9, -5.5), (9, -5.5), (9, 5.5), (-9, 5.5))]
        _shop(B, np.array(R), sp)
    return True


def _shop(B, P, sp):
    """the station's shop: one storey, glass front, a band in the brand's colours, flat roof"""
    P = _ccw(P)
    z_lo, floor = _ground(B, P)
    band = "det_fuel_%s" % sp.get("brand", "generic")
    u0 = 0.0
    n = len(P)
    mids = [(P[i] + P[(i + 1) % n]) / 2 for i in range(n)]
    front = int(np.argmin([B.road_dist(float(m[0]), float(m[1])) for m in mids]))
    for k in range(n):
        p0, p1 = P[k], P[(k + 1) % n]
        _wall(B, p0, p1, z_lo, floor + 0.3, "det_socle", 2.7, 2.7, "phys", u0)
        _wall(B, p0, p1, floor + 0.3, floor + 3.2, "det_lm_glass" if k == front else "det_wall_white", 3.0, 2.9, "phys", u0)
        u0 += _wall(B, p0, p1, floor + 3.2, floor + 4.2, band, 4.0, 1.0, "phys", u0)
    _cap(B, P, floor + 4.2, "det_concrete")
    return True


def _busstation(B, P, sp):
    """the bus station (aerial photo, Street View): a long two-storey flat-roofed block, glazed waiting hall below,
    a concrete platform roof on pillars along the side to the bays, raised platforms with kerbs under it"""
    import landmarks as LM
    P = _ccw(P)
    z_lo, floor = _ground(B, P)
    fh = 3.4
    top = floor + 2 * fh
    u0 = 0.0
    for k in range(len(P)):
        p0, p1 = P[k], P[(k + 1) % len(P)]
        _wall(B, p0, p1, z_lo, floor + 0.3, "det_socle", 2.7, 2.7, "phys", u0)
        _wall(B, p0, p1, floor + 0.3, floor + fh, "det_lm_glass", 3.0, 3.1, "phys", u0)
        u0 += _wall(B, p0, p1, floor + fh, top, "det_lm_office", 3.6, 3.3, "phys", u0)
        _wall(B, p0, p1, top, top + 0.8, "det_lm_parapet", 3.0, 3.0, "vis")
    _cap(B, P, top + 0.1, "det_concrete")
    c, a, b, th = _frame(P)
    u = np.array([math.cos(th), math.sin(th)])
    v = np.array([-u[1], u[0]])
    sides = [c + v * (b + 6.0), c - v * (b + 6.0)]
    s = min(sides, key=lambda q: B.road_dist(float(q[0]), float(q[1])))     # the bays are on the road side
    sgn = 1.0 if np.allclose(s, sides[0]) else -1.0
    cc = c + v * sgn * (b + 4.0)
    LM.canopy(B, cc, th, 2 * a + 6.0, 7.0, floor + 4.2, 0.45, "det_concrete", "det_lm_parapet", posts=max(4, int(a / 3.0)),
              post_mat="det_concrete")
    for j in (2.0, 5.5):
        q = c + v * sgn * (b + j)
        B.g.box("det_concrete", (q[0], q[1], z_lo), (2 * a + 4.0, 1.4, floor + 0.2 - z_lo), yaw=th, group="phys")
    k_, _ = LM.facing_edge(B, P)
    p0, p1 = P[k_], P[(k_ + 1) % len(P)]
    LM.sign_on_wall(B, p0, p1, top - 1.2, 0.9, 8.0, "det_sign_busstation", off=0.08)
    return True


def _gable(B, c, u, v, a, b, z, pitch, over, roof_mat, end_mat):
    """gable roof over the rectangle (centre c, axes u v right-handed, ridge along u), eaves `over` m out; the
    gable ends are vertical triangles over the end walls. -> ridge height above z"""
    A_, Bv = a + over, b + over
    h = Bv * math.tan(math.radians(pitch))
    Z = lambda p, zz: (float(p[0]), float(p[1]), float(zz))                 # noqa: E731
    E0, E1, E2, E3 = c - u * A_ - v * Bv, c + u * A_ - v * Bv, c + u * A_ + v * Bv, c - u * A_ + v * Bv
    R0, R1 = c - u * A_, c + u * A_
    sl = Bv / math.cos(math.radians(pitch))
    L = 2 * A_
    B.g.quad(roof_mat, Z(E0, z), Z(E1, z), Z(R1, z + h), Z(R0, z + h), uv=((0, 0), (L / 2.2, 0), (L / 2.2, sl / 2.2), (0, sl / 2.2)))
    B.g.quad(roof_mat, Z(E2, z), Z(E3, z), Z(R0, z + h), Z(R1, z + h), uv=((0, 0), (L / 2.2, 0), (L / 2.2, sl / 2.2), (0, sl / 2.2)))
    B.g.quad("det_soffit", Z(E1, z - 0.01), Z(E0, z - 0.01), Z(R0, z + h - 0.12), Z(R1, z + h - 0.12))
    B.g.quad("det_soffit", Z(E3, z - 0.01), Z(E2, z - 0.01), Z(R1, z + h - 0.12), Z(R0, z + h - 0.12))
    for sg in (-1, 1):
        q = c + u * sg * a
        p0, p1, pk = q - v * b, q + v * b, q
        uvt = ((0, 0), (2 * b / 2.0, 0), (b / 2.0, h / 2.0))
        B.g.tri(end_mat, Z(p0, z), Z(p1, z), Z(pk, z + h * b / Bv), uvt)
        B.g.tri(end_mat, Z(p1, z), Z(p0, z), Z(pk, z + h * b / Bv), uvt)
    return h


def _rects(P):
    """the footprint as right-angled wings (detail_build.rect_parts), each (centre, u, v, a, b) with a >= b"""
    import detail_build as DB
    parts = DB.rect_parts(P) or [P]
    out = []
    for R in parts:
        c, a, b, th = DB.min_rect(np.asarray(R, float))
        u = np.array([math.cos(th), math.sin(th)])
        out.append((np.asarray(c, float), u, np.array([-u[1], u[0]]), a, b))
    return out


def _windows(B, p0, p1, z0, h, w, every, mat="det_window"):
    e = p1 - p0
    L = float(np.hypot(*e))
    if L < w + 1.2:
        return
    d = e / L
    nrm = np.array([d[1], -d[0]]) * 0.05
    n = max(1, int((L - 1.0) / every))
    for k in range(n):
        s_ = (k + 0.5) * L / n
        a = p0 + d * (s_ - w / 2) + nrm
        b = p0 + d * (s_ + w / 2) + nrm
        B.g.quad(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z0 + h), (a[0], a[1], z0 + h))


def _kaszino(B, P, sp):
    """the Kaszino (Kispiac): one storey, white walls with windows, steep brown roof, little dark timber gables
    along the street side, a porch on red-brown posts along the street"""
    import landmarks as LM
    P = _ccw(P)
    z_lo, floor = _ground(B, P)
    eave = floor + 3.3
    u0 = 0.0
    for k in range(len(P)):
        p0, p1 = P[k], P[(k + 1) % len(P)]
        _wall(B, p0, p1, z_lo, floor + 0.35, "det_socle", 2.7, 2.7, "phys", u0)
        u0 += _wall(B, p0, p1, floor + 0.35, eave, "det_wall_white", 3.0, 3.0, "phys", u0)
        _windows(B, p0, p1, floor + 0.95, 1.4, 1.2, 3.2)
    kf, _ = LM.facing_edge(B, P)
    f0, f1 = P[kf], P[(kf + 1) % len(P)]
    fe = (f1 - f0) / max(np.hypot(*(f1 - f0)), 1e-9)
    fn = np.array([fe[1], -fe[0]])                                  # outward, towards the street
    fm = (f0 + f1) / 2
    pitch = 40.0
    rects = _rects(P)
    near = int(np.argmin([abs(float((c - fm) @ fn)) + 0.3 * abs(float((c - fm) @ fe)) for c, u, v, a, b in rects]))
    for i, (c, u, v, a, b) in enumerate(rects):
        _gable(B, c, u, v, a, b, eave, pitch, 0.45, "det_lm_roof_brown", "det_lm_timber")
        if i != near or abs(float(u @ fe)) < 0.8:
            continue
        sv = 1.0 if float(v @ fn) > 0 else -1.0
        dz, hw = 1.7, 1.3
        din = dz / math.tan(math.radians(pitch))
        for s_ in np.arange(-a + 2.5, a - 2.0, 5.5):
            q = c + u * s_ + v * sv * b
            qb = c + u * s_ + v * sv * (b - din)
            l_, r_ = q - u * hw, q + u * hw
            Z = lambda p, zz: (float(p[0]), float(p[1]), float(zz))         # noqa: E731
            uvt = ((0, 0), (1.3, 0), (0.65, 0.85))
            B.g.tri("det_lm_timber", Z(l_, eave), Z(r_, eave), Z(q, eave + dz), uvt)
            B.g.tri("det_lm_timber", Z(r_, eave), Z(l_, eave), Z(q, eave + dz), uvt)
            for e0 in (l_, r_):
                ex = e0 + (e0 - q) * 0.2
                B.g.tri("det_lm_roof_brown", Z(ex, eave - 0.1), Z(q, eave + dz + 0.1), Z(qb, eave + dz + 0.1), uvt)
                B.g.tri("det_lm_roof_brown", Z(q, eave + dz + 0.1), Z(ex, eave - 0.1), Z(qb, eave + dz + 0.1), uvt)
    # the porch along the street side: posts 2.3 m out, a lean-to roof from the eaves
    L = float(np.hypot(*(f1 - f0)))
    out_ = 2.3
    for s_ in np.linspace(0.4, L - 0.4, max(2, int(L / 2.8) + 1)):
        q = f0 + fe * s_ + fn * out_
        zq = B.ground(float(q[0]), float(q[1]))
        B.g.box("det_lm_porch", (q[0], q[1], min(zq, floor) - 0.2), (0.16, 0.16, floor + 2.6 - min(zq, floor) + 0.2), yaw=math.atan2(fe[1], fe[0]))
    a0, a1 = f0 + fn * 0.05, f1 + fn * 0.05
    b0, b1 = f0 + fn * (out_ + 0.4), f1 + fn * (out_ + 0.4)
    Z = lambda p, zz: (float(p[0]), float(p[1]), float(zz))                 # noqa: E731
    B.g.quad("det_lm_roof_brown", Z(b0, floor + 2.55), Z(b1, floor + 2.55), Z(a1, eave - 0.05), Z(a0, eave - 0.05),
             uv=((0, 0), (L / 2.2, 0), (L / 2.2, 1.2), (0, 1.2)), double=True)
    B.g.quad("det_lm_porch", Z(b0, floor + 2.35), Z(b1, floor + 2.35), Z(b1, floor + 2.6), Z(b0, floor + 2.6), double=True,
             uv=((0, 0), (L / 2.0, 0), (L / 2.0, 0.2), (0, 0.2)))
    B.g.box("det_concrete", (fm[0] + fn[0] * out_ / 2, fm[1] + fn[1] * out_ / 2, floor - 0.3), (L, out_ + 0.6, 0.35),
            yaw=math.atan2(fe[1], fe[0]), group="phys")
    return True


def _coop(B, P):
    """Coop Kft (Bode): grey clad two-storey hall, low blue sheet roof, glazed shop front and sign"""
    import landmarks as LM
    P = _ccw(P)
    z_lo, floor = _ground(B, P)
    top = floor + 7.0
    u0 = 0.0
    for k in range(len(P)):
        p0, p1 = P[k], P[(k + 1) % len(P)]
        _wall(B, p0, p1, z_lo, floor + 0.3, "det_socle", 2.7, 2.7, "phys", u0)
        u0 += _wall(B, p0, p1, floor + 0.3, top, "det_clad_grey", 3.0, 3.0, "phys", u0)
        _windows(B, p0, p1, floor + 4.0, 1.2, 2.4, 6.0)
    for c, u, v, a, b in _rects(P):
        _gable(B, c, u, v, a, b, top, 8.0, 0.3, "det_clad_blue", "det_clad_grey")
    k_, _ = LM.facing_edge(B, P)
    p0, p1 = P[k_], P[(k_ + 1) % len(P)]
    LM.sign_on_wall(B, p0, p1, floor + 0.3, 2.7, 8.0, "det_lm_glass", off=0.06)
    LM.sign_on_wall(B, p0, p1, top - 2.3, 1.5, 6.0, "det_lm_coop", off=0.1)
    return True


def _barrier(B, P, s_, w, open_=True):
    """a forestry barrier across the street line P at s_ m: two posts at the edges, the red-white boom (open: swung
    back along the verge; closed: across, collidable, with concrete blocks beyond the posts so it cannot be passed)"""
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    s_ = float(np.clip(s_, 1.0, max(float(L[-1]) - 1.0, 1.0)))
    q = np.array([np.interp(s_, L, P[:, 0]), np.interp(s_, L, P[:, 1])])
    t = np.array([np.interp(s_ + 1, L, P[:, 0]) - np.interp(s_ - 1, L, P[:, 0]),
                  np.interp(s_ + 1, L, P[:, 1]) - np.interp(s_ - 1, L, P[:, 1])])
    t /= max(np.linalg.norm(t), 1e-9)
    nv = np.array([-t[1], t[0]])
    yaw = math.atan2(t[1], t[0])
    half = w / 2 + 0.7
    hinge, catch = q + nv * half, q - nv * half
    for p_ in (hinge, catch):
        zp = B.ground(float(p_[0]), float(p_[1]))
        B.g.box("det_metal", (p_[0], p_[1], zp - 0.4), (0.14, 0.14, 1.5), yaw=yaw, group="phys")
        B.g.box("det_rail_x", (p_[0], p_[1], zp + 1.1), (0.16, 0.16, 0.12), yaw=yaw)
    zh = B.ground(float(hinge[0]), float(hinge[1])) + 0.95
    Lb = 2 * half
    if open_:
        m = hinge - t * (Lb / 2)                                   # swung back along the verge, away from the track
        B.g.box("det_rail_x", (m[0], m[1], zh), (Lb, 0.1, 0.1), yaw=yaw, uv_full=True)
    else:
        B.g.box("det_rail_x", (q[0], q[1], zh), (0.1, Lb, 0.1), yaw=yaw, uv_full=True, group="phys")
        for sg in (-1, 1):                                         # concrete road blocks beyond the posts
            for k in range(3):
                c_ = q + nv * sg * (half + 1.0 + k * 2.1)
                zc = B.ground(float(c_[0]), float(c_[1]))
                B.g.box("det_concrete", (c_[0], c_[1], zc - 0.2), (0.7, 2.0, 1.0), yaw=yaw, group="phys")


def build_barriers(B, elements, to_local):
    """trackcfg "barriers": a forestry barrier across a track (dict(way, at_m, open)); trackcfg "closures":
    (lat, lon, r) - the roads that leave the map there (cut at the edge of the open area: Nyirad, the south-west
    corner) end at a closed barrier"""
    import trackcfg as TC_
    n = 0
    els = {(e.get("type"), e.get("id")): e for e in elements or ()}
    S = getattr(B, "S", None)
    for bc in TC_.T.get("barriers") or ():
        e = els.get(("way", int(bc["way"])))
        g = [p for p in ((e or {}).get("geometry") or []) if p]
        if len(g) < 2:
            continue
        x, y = to_local(np.array([p["lon"] for p in g]), np.array([p["lat"] for p in g]))
        P = np.c_[np.ravel(x), np.ravel(y)]
        if bc.get("from_end"):                                    # counted from the way's last node
            P = P[::-1]
        w = 3.6
        if S and S.get("ways"):                                   # the built street line (moved onto the photo)
            pcs = [wy for wy in S["ways"] if int(wy.get("id", 0)) == int(bc["way"])]
            if pcs:
                wy = min(pcs, key=lambda q_: float(np.hypot(*(np.asarray(q_["P"])[0] - P[0]))))
                Q = np.asarray(wy["P"], float)
                if np.hypot(*(Q[-1] - P[0])) < np.hypot(*(Q[0] - P[0])):
                    Q = Q[::-1]
                P, w = Q, float(wy.get("w", w))
        _barrier(B, P, float(bc.get("at_m", 10.0)), w, bc.get("open", True))
        n += 1
    n_cl = 0
    if TC_.T.get("closures") and S and S.get("ways"):
        allp = np.vstack([np.c_[np.asarray(wy["P"], float), np.full(len(wy["P"]), i)] for i, wy in enumerate(S["ways"])])
        for la_, lo_, r_ in TC_.T["closures"]:
            cx, cy = to_local(np.array([lo_]), np.array([la_]))
            c = np.array([float(np.ravel(cx)[0]), float(np.ravel(cy)[0])])
            for i, wy in enumerate(S["ways"]):
                Q = np.asarray(wy["P"], float)
                if len(Q) < 3 or wy.get("cls") == "cycleway":
                    continue
                e = els.get(("way", int(wy.get("id", 0))))
                g = [p for p in ((e or {}).get("geometry") or []) if p]
                if len(g) < 2:
                    continue
                gx, gy = to_local(np.array([p["lon"] for p in g]), np.array([p["lat"] for p in g]))
                if float(np.hypot(np.ravel(gx) - c[0], np.ravel(gy) - c[1]).max()) < r_ + 120.0:
                    continue                                      # the OSM way stays in the village: not cut
                for end in (0, -1):
                    pe = Q[end]
                    de = float(np.hypot(*(pe - c)))
                    if de < r_ - 150.0 or de > r_ + 300.0:
                        continue
                    o_ = allp[allp[:, 2] != i]
                    if len(o_) and float(np.hypot(o_[:, 0] - pe[0], o_[:, 1] - pe[1]).min()) < 12.0:
                        continue                                  # another street goes on from here
                    Pq = Q if end == 0 else Q[::-1]
                    _barrier(B, Pq, 6.0, float(wy.get("w", 5.0)), open_=False)
                    n_cl += 1
    B.notes["barriers"] = n
    B.notes["closures"] = n_cl


# ------------------------------------------------------------------ extras
def build_extras(B, elements, to_local):
    import trackcfg as TC_
    if TC_.NAME != "ajka":                     # the neighbour regions built all of these once more, on their own wrong
        try:                                   # ground: rows of board stacks hung 35 m over Ajka (v99)
            build_barriers(B, elements, to_local)
        except Exception as e:  # noqa
            print("[track] barriers failed:", e)
        return
    n = 0
    els = {(e.get("type"), e.get("id")): e for e in elements or ()}
    for t in TRACED:
        ll = np.asarray(t["poly"], float)
        x, y = to_local(ll[:, 1], ll[:, 0])
        P = _ccw(np.c_[np.ravel(x), np.ravel(y)])
        # (v101: traced by hand on a photo: a wall stood half a metre in the lane beside it)
        Q_ = B._push_off(P, 0.6)
        if Q_ is not None and abs(float(np.ptp(Q_[:, 0]) - np.ptp(P[:, 0]))) < 0.01:
            P = Q_
        if t["kind"] == "vmk":
            z_lo, floor = _ground(B, P)
            u = 0.0
            for k in range(len(P)):
                p0, p1 = P[k], P[(k + 1) % len(P)]
                _wall(B, p0, p1, z_lo, floor + 0.3, "det_socle", 2.7, 2.7, "phys", u)
                _wall(B, p0, p1, floor + 0.3, floor + 4.2, "det_lm_brick", 2.0, 2.0, "phys", u)
                u += _wall(B, p0, p1, floor + 4.2, floor + 11.0, "det_lm_vmk", 4.0, 3.4, "phys", u)
                _wall(B, p0, p1, floor + 11.0, floor + 11.8, "det_lm_parapet", 3.0, 3.0, "vis")
            _cap(B, P, floor + 11.1, "det_concrete")
            # solar panels on the roof (the aerial photo)
            c = P.mean(0)
            e = (P[1] - P[0]) / max(np.hypot(*(P[1] - P[0])), 1e-9)
            yaw = math.atan2(e[1], e[0])
            for i in range(-3, 4):
                for j in range(-3, 4):
                    q = c + e * i * 6.0 + np.array([-e[1], e[0]]) * j * 6.0
                    if abs(i) + abs(j) <= 1:
                        continue
                    B.g.box("det_lm_glass", (q[0], q[1], floor + 11.15), (4.5, 1.6, 0.25), yaw=yaw)
            n += 1
        elif t["kind"] == "coop":
            if _coop(B, P):
                n += 1
    # the bread factory's vans, the timber yard's board stacks (Bode)
    try:
        import cars as CR
        for x_, y0_, y1_, yaw_ in BAKERY_VANS:
            for y_ in np.arange(y0_, y1_ - 0.1, -2.5):
                CR.car(B, (x_, float(y_)), yaw_, "van", 0)
                n += 1
        rng_ = np.random.default_rng(77)
        for x0_, x1_, y0_, y1_, len_, step_ in TIMBER_STACKS:
            for y_ in np.arange(y0_, y1_ + 0.1, -step_):
                for x_ in np.arange(x0_ + len_ / 2, x1_ - len_ / 2 + 0.1, len_ + 1.2):
                    if rng_.random() < 0.12:
                        continue                                      # a gap where a stack has gone
                    zg_ = B.ground(float(x_), float(y_))
                    h_ = float(rng_.uniform(0.8, 1.8))
                    wd_ = float(rng_.uniform(1.1, 1.4))
                    B.g.box("det_wood", (x_, y_, zg_), (len_ * 0.9, wd_ + 0.1, 0.14), group="phys")
                    B.g.box("det_lm_planks", (x_, y_, zg_ + 0.14), (len_, wd_, h_), tile=1.0, group="phys")
                    n += 1
    except Exception as e:  # noqa
        print("[track] Bode vans / timber stacks failed:", e)
    try:
        build_barriers(B, elements, to_local)
    except Exception as e:  # noqa
        print("[track] barriers failed:", e)
    # McDonald's: OSM has its plot as amenity=fast_food (no building tag), the outline is the restaurant
    e = els.get(("way", 1531381178))
    if e and e.get("geometry"):
        g = [p for p in e["geometry"] if p]
        x, y = to_local(np.array([p["lon"] for p in g]), np.array([p["lat"] for p in g]))
        P = np.c_[np.ravel(x), np.ravel(y)]
        if _mcd(B, _ccw(P), SPECS[1531381178]):
            n += 1
    # helipad on the hospital lawn
    for hx, hy in HELIPADS:
        zg = B.ground(hx, hy)
        B.g.box("det_concrete", (hx, hy, zg - 0.3), (22.0, 22.0, 0.36), group="phys")
        B.g.quad("det_lm_helipad", (hx - 10, hy - 10, zg + 0.07), (hx + 10, hy - 10, zg + 0.07), (hx + 10, hy + 10, zg + 0.07),
                 (hx - 10, hy + 10, zg + 0.07))
        n += 1
    # the Kispiac: an open market roof on posts over the plot, stall counters under it
    e = els.get(("way", KISPIAC))
    if e and e.get("geometry"):
        g = [p for p in e["geometry"] if p]
        x, y = to_local(np.array([p["lon"] for p in g]), np.array([p["lat"] for p in g]))
        P = _ccw(np.c_[np.ravel(x), np.ravel(y)])
        c, a, b, th = _frame(P)
        uu, vv = np.array([math.cos(th), math.sin(th)]), np.array([-math.sin(th), math.cos(th)])
        zg = B.ground(float(c[0]), float(c[1]))
        for k in np.linspace(-a + 1.0, a - 1.0, max(2, int(a / 3.0) + 1)):
            for s in (-1, 1):
                q = c + uu * k + vv * s * (b - 0.4)
                B.g.box("det_metal", (q[0], q[1], zg - 0.3), (0.15, 0.15, 3.3), yaw=th)
        _hip(B, c, th, a + 0.8, b + 0.8, zg + 3.0, 20.0, 0.0, "det_roof_iron")
        for k in np.linspace(-a + 2.0, a - 2.0, max(1, int(a / 2.5))):
            q = c + uu * k
            B.g.box("det_wood", (q[0], q[1], zg), (1.8, 1.0, 0.9), yaw=th)
        n += 1
    B.notes["ajka_landmark_extras"] = n
    try:                                         # v101: the power plant's side of the Gyar utca crossing (plant_yard.py)
        import plant_yard as PY_
        PY_.build(B, elements, to_local)
    except Exception as e:  # noqa
        import traceback
        print("[track] plant yard failed:", e)
        traceback.print_exc()


def beacon(B, x, y, z, size=0.55):
    """the red obstruction light on top of a radio tower (CSP: ext_config flashes det_beacon_red)"""
    B.g.box("det_beacon_red", (x, y, z), (size, size, size * 0.8))


# ------------------------------------------------------------------ textures
def make_textures(tex_dir):
    import os
    from PIL import Image, ImageDraw, ImageFilter
    rng = np.random.default_rng(1957)

    def save(im, k):
        im.save(os.path.join(tex_dir, "det_%s_diff.png" % k))

    def noise(im, amp=8):
        a = np.asarray(im, np.float32)
        a += rng.normal(0, amp, a.shape[:2])[..., None]
        return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    S = 256
    # gallery floor tile (3.0 m wide x 2.85 m high): white slab band at the bottom, brown brick, a window
    im = Image.new("RGB", (S, S), (120, 78, 58))
    d = ImageDraw.Draw(im)
    for yy in range(0, S, 8):
        for xx in range(-(yy // 8 % 2) * 8, S, 16):
            d.rectangle((xx, yy, xx + 14, yy + 6), fill=tuple(int(v) for v in (128 + rng.integers(-12, 12), 82 + rng.integers(-8, 8), 60)))
    d.rectangle((0, S - 34, S, S), fill=(228, 226, 220))
    d.rectangle((60, 60, 196, 186), fill=(52, 64, 74))
    d.rectangle((60, 60, 196, 66), fill=(210, 210, 205)); d.line((128, 60, 128, 186), fill=(200, 200, 198), width=4)
    save(noise(im, 5), "lm_gallery")
    # office / hospital floor tile (3.6 x 3.3 m): white band, a ribbon window
    for k, wall, glass in (("lm_office", (232, 228, 214), (70, 92, 110)), ("lm_hosp", (238, 238, 236), (84, 112, 128)),
                           ("lm_vmk", (240, 240, 236), (60, 74, 86))):
        im = Image.new("RGB", (S, S), wall)
        d = ImageDraw.Draw(im)
        d.rectangle((0, 90, S, 200), fill=glass)
        for xx in range(0, S, 64):
            d.rectangle((xx, 90, xx + 4, 200), fill=(200, 200, 198))
        d.rectangle((0, 196, S, 204), fill=(205, 205, 200))
        save(noise(im, 4), k)
    # the hospital (v98): a light green spandrel, a white line, a ribbon of white-framed windows; plain white; beige low block
    for k, wall, glass, sill in (("lm_hosp2", (150, 182, 150), (92, 112, 122), (240, 240, 238)), ("lm_hosp_low", (196, 188, 168), (70, 84, 94), (226, 222, 210))):
        im = Image.new("RGB", (S, S), wall)
        d = ImageDraw.Draw(im)
        d.rectangle((0, 40, S, 176), fill=glass)
        for xx in range(0, S, 64):
            d.rectangle((xx, 40, xx + 9, 176), fill=(236, 236, 234))
            if rng.random() < .5:
                d.rectangle((xx + 9, 40, xx + 63, 40 + int(rng.integers(25, 80))), fill=(214, 216, 212))     # blinds
        d.rectangle((0, 28, S, 42), fill=sill); d.rectangle((0, 174, S, 190), fill=sill)
        save(noise(im, 4), k)
    save(noise(Image.new("RGB", (128, 128), (232, 232, 228)), 5), "lm_hosp0")
    # school: yellow plaster, a tall window per 3.2 m bay
    im = Image.new("RGB", (S, S), (226, 186, 92))
    d = ImageDraw.Draw(im)
    d.rectangle((80, 40, 176, 200), fill=(236, 232, 222))
    d.rectangle((88, 48, 168, 192), fill=(56, 70, 82))
    d.line((128, 48, 128, 192), fill=(236, 232, 222), width=5); d.line((88, 110, 168, 110), fill=(236, 232, 222), width=5)
    d.rectangle((0, S - 18, S, S), fill=(205, 168, 84))
    save(noise(im, 6), "lm_school")
    # ribbed silver roof
    im = Image.new("RGB", (S, S), (196, 200, 204))
    d = ImageDraw.Draw(im)
    for xx in range(0, S, 16):
        d.rectangle((xx, 0, xx + 3, S), fill=(170, 174, 178))
    save(noise(im, 3), "lm_silver")
    for k, col in (("lm_mcd_dark", (58, 60, 62)), ("lm_red", (196, 22, 28)), ("lm_yellow", (255, 196, 0)),
                   ("lm_parapet", (214, 212, 206)), ("lm_roof_brown", (112, 70, 52)), ("beacon_red", (255, 20, 10))):
        save(noise(Image.new("RGB", (64, 64), col), 3), k)
    im = Image.new("RGB", (S, 64), (150, 104, 64))
    d = ImageDraw.Draw(im)
    for xx in range(0, S, 12):
        d.rectangle((xx, 0, xx + 8, 64), fill=(170, 118, 72))
    save(noise(im, 6), "lm_mcd_wood")
    # dark timber boards of the Kaszino's gables, the red-brown porch posts, the Coop sign
    im = Image.new("RGB", (S, S), (66, 44, 30))
    d = ImageDraw.Draw(im)
    for xx in range(0, S, 21):
        d.rectangle((xx, 0, xx + 2, S), fill=(44, 28, 18))
    save(noise(im, 6), "lm_timber")
    save(noise(Image.new("RGB", (64, 64), (128, 52, 40)), 5), "lm_porch")
    im = Image.new("RGB", (512, 128), (214, 26, 32))
    d = ImageDraw.Draw(im)
    try:
        from PIL import ImageFont
        fo = ImageFont.truetype("arialbd.ttf", 96)
    except Exception:  # noqa
        fo = None
    d.text((256, 64), "COOP", fill=(255, 255, 255), font=fo, anchor="mm")
    save(im, "lm_coop")
    # sawn boards stacked: pale pine faces with the board joints, darker end grain bands
    im = Image.new("RGB", (S, S), (212, 180, 128))
    d = ImageDraw.Draw(im)
    for yy in range(0, S, 16):
        d.line((0, yy, S, yy), fill=(150, 118, 74), width=2)
        for xx in range(int(rng.integers(0, 40)), S, 64):
            d.line((xx, yy, xx, yy + 16), fill=(170, 138, 92), width=1)
    save(noise(im, 9), "lm_planks")
    im = Image.new("RGB", (S, S), (190, 98, 70))
    d = ImageDraw.Draw(im)
    for yy in range(0, S, 10):
        for xx in range(-(yy // 10 % 2) * 12, S, 24):
            d.rectangle((xx, yy, xx + 21, yy + 7), fill=(196 + int(rng.integers(-15, 15)), 104, 74))
    save(noise(im, 4), "lm_brick")
    im = Image.new("RGB", (S, S), (54, 70, 84))
    d = ImageDraw.Draw(im)
    for xx in range(0, S, 64):
        d.rectangle((xx, 0, xx + 3, S), fill=(150, 156, 160))
    d.rectangle((0, 0, S, 4), fill=(150, 156, 160))
    save(im, "lm_glass")
    # helipad: grey with a white circle and H
    im = Image.new("RGB", (512, 512), (120, 122, 120))
    d = ImageDraw.Draw(im)
    d.ellipse((40, 40, 472, 472), outline=(245, 245, 245), width=22)
    d.rectangle((170, 140, 210, 372), fill=(245, 245, 245)); d.rectangle((302, 140, 342, 372), fill=(245, 245, 245))
    d.rectangle((170, 236, 342, 276), fill=(245, 245, 245))
    save(noise(im, 5).filter(ImageFilter.GaussianBlur(0.6)), "lm_helipad")
    import plant_yard as PY_
    PY_.make_textures(tex_dir)                             # v101: det_chips, det_yard
