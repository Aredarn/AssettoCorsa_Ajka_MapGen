"""
landmarks.py - named places and street furniture from OpenStreetMap, built on top of detail_build's DetailBuilder.

Checked against Street View (2023-2024):
  * zebra crossings (highway=crossing nodes on the loop road): painted bars + blue crossing signs both sides
  * parking lots (amenity=parking / fuel / bus_station areas): drivable asphalt, levelled (build_track house pads)
  * Csesznek: the "Autos piheno" lay-by on road 82 below the castle (the photo stop), Szerpentin Bufe kiosk,
    toilets, picnic tables, brick bins
  * Zirc: Tesco (red cladding, blue band, TESCO sign, glass entrance), Penny / Coop, the bus station platform
    roof, the OIL! / MOL fuel stations (canopy + pumps), the Cistercian abbey church (Nagyboldogasszony-templom)
    with its two towers
  * benches and waste baskets
No Blender imports at module level (the CDT for lot surfaces imports mathutils lazily).
"""
import math
import numpy as np

SHOPS = []            # (name, bg rgb, fg rgb) of supermarket fascias found in the data, for detail_textures
BRAND_COL = {"penny": ((205, 22, 32), (255, 255, 255)), "coop": ((220, 30, 40), (255, 255, 255)),
             "spar": ((0, 120, 60), (255, 255, 255)), "lidl": ((0, 80, 170), (255, 220, 0)),
             "aldi": ((0, 50, 120), (255, 255, 255))}
ABBEY_NAMES = ("Nagyboldogasszony-templom",)
ZIRC_SQUARE = (47.26345, 17.87233)         # Rakoczi ter: the abbey church's facade faces it


EMPTY_LOTS = (29488908,)          # no parked cars: the drift place of spots.py (Papa, the big car park)

def _db():
    import detail_build
    return detail_build


def _ccw(P):
    P = np.asarray(P, float)
    if np.allclose(P[0], P[-1]):
        P = P[:-1]
    return P if _db().poly_area(P) > 0 else P[::-1]


# ------------------------------------------------------------------ geometry helpers
def wall(B, p0, p1, z0, z1, mat, tile=3.0, group="vis", u0=0.0):
    L = float(np.hypot(*(np.asarray(p1) - p0)))
    B.g.quad(mat, (p0[0], p0[1], z0), (p1[0], p1[1], z0), (p1[0], p1[1], z1), (p0[0], p0[1], z1),
             uv=((u0 / tile, z0 / tile), ((u0 + L) / tile, z0 / tile), ((u0 + L) / tile, z1 / tile), (u0 / tile, z1 / tile)),
             group=group)
    return L


def flat_cap(B, P, z, mat, tile=4.0, down=False):
    """flat polygon at height z (roof / canopy top), fan-free tessellation"""
    from mathutils import Vector
    from mathutils.geometry import tessellate_polygon
    tris = tessellate_polygon([[Vector((float(p[0]), float(p[1]), z)) for p in P]])
    for a, b, c in tris:
        pa, pb, pc = P[a], P[b], P[c]
        up = (pb[0] - pa[0]) * (pc[1] - pa[1]) - (pc[0] - pa[0]) * (pb[1] - pa[1]) > 0
        if up == down:
            pb, pc = pc, pb
        B.g.tri(mat, (pa[0], pa[1], z), (pb[0], pb[1], z), (pc[0], pc[1], z),
                uv=((pa[0] / tile, pa[1] / tile), (pb[0] / tile, pb[1] / tile), (pc[0] / tile, pc[1] / tile)))


def surface(B, P, mat, lift=0.05, group="road", spacing=4.0, tile=4.0):
    """a drivable surface over polygon P, draped on the ground (CDT with interior points every `spacing` m)"""
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    DB = _db()
    P = _ccw(P)
    # densify the outline
    pts = []
    for i in range(len(P)):
        a, b = P[i], P[(i + 1) % len(P)]
        k = max(1, int(np.hypot(*(b - a)) / spacing))
        for t in range(k):
            pts.append(a + (b - a) * t / k)
    nb = len(pts)
    x0, y0 = P.min(0)
    x1, y1 = P.max(0)
    gx, gy = np.meshgrid(np.arange(x0 + spacing / 2, x1, spacing), np.arange(y0 + spacing / 2, y1, spacing))
    G = np.c_[gx.ravel(), gy.ravel()]
    if len(G):
        G = G[DB.points_in_poly(G[:, 0], G[:, 1], P)]
    allp = np.vstack([np.array(pts), G]) if len(G) else np.array(pts)
    edges = [(i, (i + 1) % nb) for i in range(nb)]
    ov, _, of, _, _, _ = delaunay_2d_cdt([Vector(p) for p in allp.tolist()], edges, [], 0, 1e-5)
    ov = np.array([(v[0], v[1]) for v in ov])
    F = np.array([f for f in of if len(f) == 3], np.int64)
    if not len(F):
        return 0
    cen = ov[F].mean(1)
    keep = DB.points_in_poly(cen[:, 0], cen[:, 1], P)
    # never over the carriageway / its shoulder (a lot drawn up to the road edge would put a step on the road), nor
    # over an open-world street (a lot mapped up to a service road's centre line lay 1.1 m over half the road)
    keep &= np.array([B.nearest(cx_, cy_)[1] > B.hw + 0.5 for cx_, cy_ in cen])
    if getattr(B, "sidx", None) is not None:
        keep &= np.array([B.sidx.edge_dist(float(cx_), float(cy_)) > 0.3 for cx_, cy_ in cen])
    if getattr(B, "S", None) is not None and B.S.get("net") is not None:
        import roadnet as NET                              # nor over the one-piece network's corners and car parks
        keep &= NET.field_at(B.S, cen) > 0.05
    F = F[keep]
    if not len(F):
        return 0
    z = np.array([B.ground(px, py) + lift for px, py in ov])
    if group == "road":
        # lots / lay-bys near the road are flat at the height of the road beside them (the terrain under them is
        # levelled to the same height in build_track), so no grass pokes through and there are no steps
        nr = [B.nearest(px, py) for px, py in ov]
        rz = np.array([B.cz[i_] for i_, _ in nr]) + 0.04
        dd = np.array([d_ for _, d_ in nr])
        w = np.clip((dd - 40.0) / 30.0, 0, 1)
        z = rz * (1 - w) + z * w
        if getattr(B, "sidx", None) is not None:
            # beside an open-world street the lot is level with that street, not with the loop road 30 m away
            # (build_track levels the ground under the lot the same way)
            import streets as ST
            S = B.S
            zb = float(B.c.get("base", 0.0))
            de_loop = np.array([d_ - B.hw_at(i_) for i_, d_ in nr])
            qs = [B.sidx.query(float(px), float(py), 3) for px, py in ov]
            ks = np.array([k_ if k_ is not None else -1 for k_, _ in qs])
            de_st = np.array([d_ for _, d_ in qs]) - S["shw"][np.maximum(ks, 0)]
            use = (ks >= 0) & (de_st < de_loop)
            if use.any():
                zs = S["sz"][np.maximum(ks, 0)] - zb
                Hs = ST.surface_z(S, ov) - zb
                zs = np.where(np.isfinite(Hs), Hs, zs) + lift - 0.01
                z = np.where(use, zs, z)
    V = np.c_[ov, z]
    P3 = V[F]
    cz = (P3[:, 1, 0] - P3[:, 0, 0]) * (P3[:, 2, 1] - P3[:, 0, 1]) - (P3[:, 2, 0] - P3[:, 0, 0]) * (P3[:, 1, 1] - P3[:, 0, 1])
    F[cz < 0] = F[cz < 0][:, [0, 2, 1]]
    B.g.add(mat, V, F, ov / tile, group)
    return float(abs(DB.poly_area(P)))


def toward_road(B, c):
    i, d = B.nearest(*c)
    r = np.array([B.cx[i], B.cy[i]])
    if getattr(B, "sidx", None) is not None:              # open world: the side street the building faces
        rcx, rcy, _, _, _, _, _ = B.road_frame(float(c[0]), float(c[1]))
        r = np.array([rcx, rcy])
        d = float(np.hypot(*(r - np.asarray(c)[:2])))
    v = r - c
    n = np.linalg.norm(v)
    return (v / n if n > 1e-6 else np.array([1.0, 0.0])), d, i


def facing_edge(B, P):
    """index of the footprint edge whose outward normal points most towards the road, and that dot value"""
    c = P.mean(0)
    dirn, _, _ = toward_road(B, c)
    best, bk = -2, 0
    for k in range(len(P)):
        p0, p1 = P[k], P[(k + 1) % len(P)]
        e = p1 - p0
        L = np.hypot(*e)
        if L < 3:
            continue
        nrm = np.array([e[1], -e[0]]) / L
        s = float(nrm @ dirn) + 0.02 * min(L, 40) / 40
        if s > best:
            best, bk = s, k
    return bk, best


def box_building(B, P, h, wall_mat, roof_mat, group="vis", tile=3.0, band=None):
    """flat-roofed building on the real footprint; band = (z_from_top, mat) for a coloured fascia"""
    zg = np.array([B.ground(px, py) for px, py in P])
    z0 = float(zg.min()) - 0.4
    floor = float(np.median(zg)) + 0.15
    top = floor + h
    u = 0.0
    for k in range(len(P)):
        p0, p1 = P[k], P[(k + 1) % len(P)]
        if band:
            wall(B, p0, p1, z0, top - band[0], wall_mat, tile, group, u)
            wall(B, p0, p1, top - band[0], top, band[1], tile, group, u)
            u += float(np.hypot(*(p1 - p0)))
        else:
            u += wall(B, p0, p1, z0, top, wall_mat, tile, group, u)
    flat_cap(B, P, top, roof_mat)
    return floor, top


def sign_on_wall(B, p0, p1, z_bottom, h, w, mat, off=0.06):
    """a flat sign / window quad on the outside of wall p0->p1, centred"""
    e = p1 - p0
    L = np.hypot(*e)
    d = e / L
    nrm = np.array([d[1], -d[0]]) * off
    w = min(w, L - 0.6)
    a = p0 + d * (L / 2 - w / 2) + nrm
    b = p0 + d * (L / 2 + w / 2) + nrm
    B.g.quad(mat, (a[0], a[1], z_bottom), (b[0], b[1], z_bottom), (b[0], b[1], z_bottom + h), (a[0], a[1], z_bottom + h))


def canopy(B, c, yaw, Lx, Ly, z_under, thick, top_mat, edge_mat, posts=4, post_mat="det_metal"):
    ct, st = math.cos(yaw), math.sin(yaw)

    def W(u, v):
        return np.array([c[0] + u * ct - v * st, c[1] + u * st + v * ct])
    cs = [W(-Lx / 2, -Ly / 2), W(Lx / 2, -Ly / 2), W(Lx / 2, Ly / 2), W(-Lx / 2, Ly / 2)]
    flat_cap(B, np.array(cs), z_under + thick, top_mat)
    flat_cap(B, np.array(cs), z_under, top_mat, down=True)
    for k in range(4):
        wall(B, cs[k], cs[(k + 1) % 4], z_under, z_under + thick, edge_mat, tile=Lx if k % 2 == 0 else Ly)
    zg = B.ground(*c)
    us = np.linspace(-Lx / 2 + 1.0, Lx / 2 - 1.0, max(2, posts // 2))
    for u in us:
        for v in (-Ly / 2 + 0.8, Ly / 2 - 0.8):
            p = W(u, v)
            B.g.box(post_mat, (p[0], p[1], zg - 0.3), (0.3, 0.3, z_under - zg + 0.35), yaw=yaw, uv_full=True)


# ------------------------------------------------------------------ special buildings (replace the generic house)
def special_building(B, P, area, tags, dmin):
    name = tags.get("name", "")
    brand = (tags.get("brand") or "").lower()
    group = "phys" if dmin < 40.0 else "vis"
    P = _ccw(P)
    if brand == "tesco" or name.lower() == "tesco":
        floor, top = box_building(B, P, 7.6, "det_clad_red", "det_roof_grey", group, band=(1.5, "det_clad_blue"))
        k, _ = facing_edge(B, P)
        p0, p1 = P[k], P[(k + 1) % len(P)]
        sign_on_wall(B, p0, p1, top - 1.45, 1.35, 7.0, "det_shop_tesco", off=0.1)
        sign_on_wall(B, p0, p1, floor, 3.0, 11.0, "det_glass", off=0.05)
        B.notes["landmark_tesco"] = 1
        return True
    if tags.get("historic") in ("castle", "manor") or tags.get("building") in ("castle", "palace", "manor") \
            or "kastély" in name.lower():
        manor(B, P, tags, group)
        return True
    if tags.get("shop") in ("supermarket", "mall", "department_store", "doityourself") and area > 250.0:
        nm = tags.get("brand") or name or ("ABC" if tags.get("shop") == "supermarket" else "Bevásárlóközpont")
        bg, fg = BRAND_COL.get(brand.split()[0] if brand else "", ((40, 110, 60), (255, 255, 255)))
        if (nm, bg, fg) not in SHOPS:
            SHOPS.append((nm, bg, fg))
        from detail_textures import slugify
        floor, top = box_building(B, P, 6.0, "det_clad_grey", "det_roof_grey", group, band=(1.2, "det_clad_red"))
        k, _ = facing_edge(B, P)
        p0, p1 = P[k], P[(k + 1) % len(P)]
        sign_on_wall(B, p0, p1, top - 1.15, 1.05, 6.0, "det_shop_" + slugify(nm), off=0.1)
        sign_on_wall(B, p0, p1, floor, 2.8, 8.0, "det_glass", off=0.05)
        B.notes["landmark_shops"] = B.notes.get("landmark_shops", 0) + 1
        return True
    if name in ABBEY_NAMES:
        abbey_church(B, P, group)
        return True
    if tags.get("amenity") == "bus_station":
        floor, top = box_building(B, P, 3.6, "det_wall_white", "det_roof_grey", group)
        k, _ = facing_edge(B, P)
        p0, p1 = P[k], P[(k + 1) % len(P)]
        sign_on_wall(B, p0, p1, top - 1.0, 0.8, 7.0, "det_sign_busstation", off=0.1)
        sign_on_wall(B, p0, p1, floor + 0.2, 2.2, 6.0, "det_glass", off=0.05)
        # platform roof along the front, 3.5 m deep, over the bus bays
        e = p1 - p0
        L = np.hypot(*e)
        nrm = np.array([e[1], -e[0]]) / L
        c = (p0 + p1) / 2 + nrm * 4.5
        canopy(B, c, math.atan2(e[1], e[0]), max(18.0, L * 1.2), 3.6, floor + 3.2, 0.3, "det_roof_iron", "det_metal", posts=8)
        B.notes["landmark_bus_station"] = 1
        return True
    return False


def manor(B, P, tags, group):
    """baroque manor house / castle (Devecser, Esterházy-kastély): ochre plaster, white window frames on every
    floor, a tall hip roof over the real outline's rectangle"""
    DB = _db()
    try:
        levels = max(1.0, float(str(tags.get("building:levels", "2")).split(";")[0]))
    except ValueError:
        levels = 2.0
    fl_h = 3.8
    zg = np.array([B.ground(px, py) for px, py in P])
    floor = float(np.median(zg)) + 0.4
    z0 = float(zg.min()) - 0.4
    top = floor + levels * fl_h
    u = 0.0
    for k in range(len(P)):
        p0, p1 = P[k], P[(k + 1) % len(P)]
        L = wall(B, p0, p1, z0, floor + 0.6, "det_socle", 2.7, group, u)
        wall(B, p0, p1, floor + 0.6, top, "det_wall_yellow", 3.0, group, u)
        # windows: one row per floor, every 3 m, white frames
        e = p1 - p0
        if L > 3.0:
            d = e / L
            nrm = np.array([d[1], -d[0]]) * 0.04
            n_w = int((L - 1.5) // 3.0)
            for f in range(int(levels)):
                zb = floor + 1.0 + f * fl_h
                for j in range(n_w):
                    t = (j + 0.5) * L / n_w
                    a = p0 + d * (t - 0.6) + nrm
                    b = p0 + d * (t + 0.6) + nrm
                    B.g.quad("det_wall_white", (a[0], a[1], zb - 0.15), (b[0], b[1], zb - 0.15), (b[0], b[1], zb + 2.15),
                             (a[0], a[1], zb + 2.15))
                    a2, b2 = a + nrm, b + nrm
                    B.g.quad("det_window", (a2[0] + d[0] * 0.12, a2[1] + d[1] * 0.12, zb),
                             (b2[0] - d[0] * 0.12, b2[1] - d[1] * 0.12, zb),
                             (b2[0] - d[0] * 0.12, b2[1] - d[1] * 0.12, zb + 1.9),
                             (a2[0] + d[0] * 0.12, a2[1] + d[1] * 0.12, zb + 1.9))
        u += L
    # cornice and hip roof over the oriented rectangle
    c, a, b, th = DB.min_rect(P)
    ct, st = math.cos(th), math.sin(th)

    def W(u_, v_, z):
        return (c[0] + u_ * ct - v_ * st, c[1] + u_ * st + v_ * ct, z)
    o = 0.6
    A, Bv = a + o, b + o
    rise = min(b, 9.0) * math.tan(math.radians(42))
    r = max(a - b, 0.0)
    ze, zr_ = top, top + rise
    cs = [W(-A, -Bv, ze), W(A, -Bv, ze), W(A, Bv, ze), W(-A, Bv, ze)]
    rg = [W(-r, 0, zr_), W(r, 0, zr_)]
    mat = "det_roof_c3"
    B.g.quad(mat, cs[0], cs[1], rg[1], rg[0], uv=((0, 0), (2 * A / 2.0, 0), ((A + r) / 2.0, rise / 2.0), ((A - r) / 2.0, rise / 2.0)), double=True)
    B.g.quad(mat, cs[2], cs[3], rg[0], rg[1], uv=((0, 0), (2 * A / 2.0, 0), ((A + r) / 2.0, rise / 2.0), ((A - r) / 2.0, rise / 2.0)), double=True)
    B.g.tri(mat, cs[1], cs[2], rg[1], uv=((0, 0), (2 * Bv / 2.0, 0), (Bv / 2.0, rise / 2.0)))
    B.g.tri(mat, cs[3], cs[0], rg[0], uv=((0, 0), (2 * Bv / 2.0, 0), (Bv / 2.0, rise / 2.0)))
    B.g.tri(mat, cs[1], rg[1], cs[2], uv=((0, 0), (Bv / 2.0, rise / 2.0), (2 * Bv / 2.0, 0)))
    B.g.tri(mat, cs[3], rg[0], cs[0], uv=((0, 0), (Bv / 2.0, rise / 2.0), (2 * Bv / 2.0, 0)))
    flat_cap(B, _ccw(np.array([q[:2] for q in cs])), ze - 0.02, "det_wall_white", down=True)
    B.notes["landmark_manor"] = B.notes.get("landmark_manor", 0) + 1


def pitch(B, P, tags):
    """sports pitch: lawn (or a hard court) with white goal frames on the short ends for football"""
    DB = _db()
    sport = tags.get("sport", "soccer")
    surf = "det_lawn" if tags.get("surface") in (None, "grass", "artificial_turf") else "det_asphalt"
    surface(B, P, surf, lift=0.04, group="vis", spacing=5.0, tile=3.0)
    if sport not in ("soccer", "football"):
        return
    c, a, b, th = DB.min_rect(P)
    if a < 15.0:
        return
    ct, st = math.cos(th), math.sin(th)
    gw = 7.3 if a > 40 else 5.0
    for sgn in (-1, 1):
        u = sgn * (a - 1.5)
        for v in (-gw / 2, gw / 2):
            p = (c[0] + u * ct - v * st, c[1] + u * st + v * ct)
            B.g.box("det_wall_white", (p[0], p[1], B.ground(*p) - 0.1), (0.12, 0.12, 2.54), yaw=th, uv_full=True)
        p = (c[0] + u * ct, c[1] + u * st)
        B.g.box("det_wall_white", (p[0], p[1], B.ground(*p) + 2.32), (0.12, gw, 0.12), yaw=th, uv_full=True)
    B.notes["pitches"] = B.notes.get("pitches", 0) + 1


def cemetery(B, P, rng, cap=1500):
    """village cemetery: rows of graves (stone slab + headstone) facing the same way, a cross in the middle"""
    DB = _db()
    c, a, b, th = DB.min_rect(P)
    ct, st = math.cos(th), math.sin(th)
    n = 0
    for u in np.arange(-a + 2.0, a - 1.5, 2.4):
        for v in np.arange(-b + 2.0, b - 1.5, 3.4):
            if abs(v) < 1.6:                          # the main path down the middle
                continue
            p = np.array([c[0] + u * ct - v * st, c[1] + u * st + v * ct])
            if not DB.points_in_poly(np.array([p[0]]), np.array([p[1]]), P)[0] or rng.random() < 0.18:
                continue
            zg = B.ground(*p)
            B.g.box("det_stone" if rng.random() < 0.7 else "det_concrete", (p[0], p[1], zg - 0.1), (1.0, 2.0, 0.32),
                    yaw=th + math.pi / 2, tile=1.0)
            h = rng.uniform(0.7, 1.3)
            hs = p + np.array([-st, ct]) * (0.95 if v < 0 else -0.95)       # headstone at the path end
            B.g.box("det_stone", (hs[0], hs[1], zg), (0.7, 0.14, h), yaw=th, tile=1.0)
            n += 1
            if n >= cap:
                break
        if n >= cap:
            break
    zc = B.ground(*c)
    B.g.box("det_stone", (c[0], c[1], zc - 0.1), (0.35, 0.35, 5.0), yaw=th, tile=1.0)
    B.g.box("det_stone", (c[0], c[1], zc + 3.6), (0.3, 2.0, 0.3), yaw=th, tile=1.0)
    B.notes["graves"] = B.notes.get("graves", 0) + n


def abbey_church(B, P, group):
    """Zirc Cistercian abbey church: ochre baroque nave, steep roof, two front towers with dark helmets"""
    DB = _db()
    c, a, b, th = DB.min_rect(P)
    ct, st = math.cos(th), math.sin(th)

    def W(u, v, z=0.0):
        return (c[0] + u * ct - v * st, c[1] + u * st + v * ct, z)
    # facade end: the short end nearer Rakoczi ter
    lo, la = ZIRC_SQUARE
    sx, sy = B.c["to_local"](np.array([lo]), np.array([la]))
    sq = np.array([float(sx[0]), float(sy[0])])
    e1, e2 = np.array(W(-a, 0)[:2]), np.array(W(a, 0)[:2])
    fs = -1.0 if np.hypot(*(e1 - sq)) < np.hypot(*(e2 - sq)) else 1.0
    zg = B.ground(*c)
    z0, top = zg - 0.5, zg + 17.0
    cs = [W(-a, -b), W(a, -b), W(a, b), W(-a, b)]
    for k in range(4):
        p0, p1 = np.array(cs[k][:2]), np.array(cs[(k + 1) % 4][:2])
        wall(B, p0, p1, z0, top, "det_wall_yellow", 2.0, group)
    rise = b * 1.25
    # steep gable roof along the nave
    for sgn in (1, -1):
        q = [W(-a, sgn * b, top), W(a, sgn * b, top), W(a, 0, top + rise), W(-a, 0, top + rise)]
        if sgn < 0:
            q = [W(a, -b, top), W(-a, -b, top), W(-a, 0, top + rise), W(a, 0, top + rise)]
        B.g.quad("det_roof_iron", *q, uv=((0, 0), (2 * a / 2.0, 0), (2 * a / 2.0, rise / 2.0), (0, rise / 2.0)), double=True)
    for sgn in (1, -1):                                  # gable walls
        B.g.tri("det_wall_yellow", W(sgn * a, -sgn * b, top), W(sgn * a, sgn * b, top), W(sgn * a, 0, top + rise),
                uv=((0, 0), (2 * b / 2, 0), (b / 2, rise / 2)))
    # windows: tall arched-looking dark openings along the nave
    for sgn in (1, -1):
        for u in np.arange(-a + 6.0, a - 4.0, 5.5):
            p = np.array(W(u, sgn * (b + 0.05))[:2])
            B.g.box("det_window", (p[0], p[1], zg + 5.5), (1.4, 0.1, 5.0), yaw=th, uv_full=True)
    # two towers at the facade end, inside the footprint corners
    tw = min(6.5, b * 0.9)
    for sgn in (1, -1):
        u = fs * (a - tw / 2)
        v = sgn * (b - tw / 2)
        p = W(u, v)
        B.g.box("det_wall_yellow", (p[0], p[1], z0), (tw, tw, 36.0 - (z0 - zg)), yaw=th, tile=2.0)
        B.g.box("det_wall_white", (p[0], p[1], zg + 35.5), (tw + 0.4, tw + 0.4, 0.6), yaw=th, tile=1.0)   # cornice
        for k in range(4):                                # belfry openings
            ang = th + k * math.pi / 2
            ox, oy = math.cos(ang) * (tw / 2 + 0.03), math.sin(ang) * (tw / 2 + 0.03)
            B.g.box("det_wire", (p[0] + ox, p[1] + oy, zg + 29.0), (1.3, 0.06, 3.6), yaw=ang + math.pi / 2, uv_full=True)
        # baroque helmet: drum, onion (two stacked tapered boxes), lantern, spire, cross
        B.g.box("det_roof_iron", (p[0], p[1], zg + 36.1), (tw * 0.8, tw * 0.8, 2.2), yaw=th, tile=1.0)
        B.g.box("det_roof_iron", (p[0], p[1], zg + 38.3), (tw * 0.55, tw * 0.55, 2.0), yaw=th, tile=1.0)
        B.g.box("det_roof_iron", (p[0], p[1], zg + 40.3), (tw * 0.3, tw * 0.3, 1.8), yaw=th, tile=1.0)
        apex = (p[0], p[1], zg + 46.0)
        base = [W(u + du, v + dv, zg + 42.1) for du, dv in ((-1.2, -1.2), (1.2, -1.2), (1.2, 1.2), (-1.2, 1.2))]
        for k in range(4):
            B.g.tri("det_roof_iron", base[k], base[(k + 1) % 4], apex, uv=((0, 0), (1, 0), (0.5, 2)))
        B.g.box("det_metal", (apex[0], apex[1], apex[2] - 0.1), (0.1, 0.1, 1.8), yaw=th, uv_full=True)
        B.g.box("det_metal", (apex[0], apex[1], apex[2] + 1.0), (0.8, 0.1, 0.1), yaw=th, uv_full=True)
    # facade gable between the towers, a little higher than the nave roof
    fu = fs * (a + 0.05)
    B.g.quad("det_wall_yellow", W(fu, -b + tw, top), W(fu, b - tw, top), W(fu, b - tw, top + rise + 2.5),
             W(fu, -b + tw, top + rise + 2.5), uv=((0, 0), (1, 0), (1, 1), (0, 1)), double=True)
    door = W(fs * (a + 0.08), 0, zg)
    B.g.box("det_door", (door[0], door[1], zg), (0.12, 2.6, 4.2), yaw=th, uv_full=True)
    B.notes["landmark_abbey"] = 1


# ------------------------------------------------------------------ crossings, lots, kiosks, furniture
def crossings(B, nodes):
    """painted zebra (bars 0.5 m wide, 0.5 m apart, 4 m long, parallel to the road) + crossing signs"""
    n = 0
    for px, py in nodes:
        i, d = B.nearest(px, py)
        if d > B.hw + 1.0:
            continue
        tx, ty, nx, ny = B.tx[i], B.ty[i], B.nx[i], B.ny[i]
        cx, cy = B.cx[i], B.cy[i]
        step = B.c["step"]
        k = int(2.0 / step) + 1
        za, zb = B.cz[(i - k) % B.N] + 0.014, B.cz[(i + k) % B.N] + 0.014
        hw_i = B.hw_at(i)
        u = -hw_i + 0.45
        while u + 0.5 <= hw_i - 0.35:
            for (a_, b_) in ((u, u + 0.5),):
                p = [(cx + nx * a_ - tx * 2.0, cy + ny * a_ - ty * 2.0, za), (cx + nx * a_ + tx * 2.0, cy + ny * a_ + ty * 2.0, zb),
                     (cx + nx * b_ + tx * 2.0, cy + ny * b_ + ty * 2.0, zb), (cx + nx * b_ - tx * 2.0, cy + ny * b_ - ty * 2.0, za)]
                # counter-clockwise from above
                cz = (p[1][0] - p[0][0]) * (p[2][1] - p[0][1]) - (p[2][0] - p[0][0]) * (p[1][1] - p[0][1])
                if cz < 0:
                    p = p[::-1]
                B.g.quad("det_paint", *p)
            u += 1.0
        # signs: right side for our direction (facing us), left side for the other direction
        B.board("det_sign_crossing", "det_signback", (i - int(1.5 / step)) % B.N, -(B.hw + 1.0), -1, 0.6, 0.6, 1.9, posts=1)
        B.board("det_sign_crossing", "det_signback", (i + int(1.5 / step)) % B.N, B.hw + 1.0, 1, 0.6, 0.6, 1.9, posts=1)
        n += 1
    B.notes["crossings"] = n


def kiosk(B, p, yaw, w, d, h, wall_mat, roof_mat, sign_mat=None, group="vis"):
    zg = B.ground(*p)
    B.g.box(wall_mat, (p[0], p[1], zg - 0.3), (w, d, h + 0.3), yaw=yaw, tile=2.0)
    ct, st = math.cos(yaw), math.sin(yaw)

    def W(u, v, z):
        return (p[0] + u * ct - v * st, p[1] + u * st + v * ct, z)
    o = 0.4
    top, rise = zg + h, d * 0.35
    for sgn in (1, -1):
        q = [W(-w / 2 - o, sgn * (d / 2 + o), top - 0.1), W(w / 2 + o, sgn * (d / 2 + o), top - 0.1),
             W(w / 2 + o, 0, top + rise), W(-w / 2 - o, 0, top + rise)]
        B.g.quad(roof_mat, *q, uv=((0, 0), (w / 2.5, 0), (w / 2.5, 1), (0, 1)), double=True)
    for sgn in (1, -1):
        B.g.tri(wall_mat, W(sgn * w / 2, -sgn * d / 2, top), W(sgn * w / 2, sgn * d / 2, top), W(sgn * w / 2, 0, top + rise),
                uv=((0, 0), (1, 0), (0.5, 0.5)))
    if sign_mat:
        a, b = W(-w * 0.45, -d / 2 - 0.08, top - 0.9), W(w * 0.45, -d / 2 - 0.08, top - 0.9)
        B.g.quad(sign_mat, (b[0], b[1], top - 0.9), (a[0], a[1], top - 0.9), (a[0], a[1], top - 0.15), (b[0], b[1], top - 0.15),
                 uv=((0, 0), (1, 0), (1, 1), (0, 1)), double=True)
        # serving hatch
        a, b = W(-w * 0.3, -d / 2 - 0.05, zg + 1.0), W(w * 0.3, -d / 2 - 0.05, zg + 1.0)
        B.g.quad("det_glass", (b[0], b[1], zg + 1.0), (a[0], a[1], zg + 1.0), (a[0], a[1], zg + 2.0), (b[0], b[1], zg + 2.0),
                 double=True)


def picnic_table(B, p, yaw):
    zg = B.ground(*p)
    B.g.box("det_wood", (p[0], p[1], zg + 0.72), (1.9, 0.75, 0.06), yaw=yaw, tile=1.0)
    ct, st = math.cos(yaw), math.sin(yaw)
    for v in (-0.65, 0.65):
        q = (p[0] - v * st, p[1] + v * ct)
        B.g.box("det_wood", (q[0], q[1], zg + 0.42), (1.9, 0.28, 0.05), yaw=yaw, tile=1.0)
    for u in (-0.75, 0.75):
        q = (p[0] + u * ct, p[1] + u * st)
        B.g.box("det_wood", (q[0], q[1], zg - 0.1), (0.08, 1.6, 0.85), yaw=yaw, tile=1.0)


def bench(B, p, yaw):
    zg = B.ground(*p)
    B.g.box("det_wood", (p[0], p[1], zg + 0.42), (1.7, 0.42, 0.06), yaw=yaw, tile=1.0)
    ct, st = math.cos(yaw), math.sin(yaw)
    q = (p[0] - 0.22 * -st, p[1] - 0.22 * ct)
    B.g.box("det_wood", (q[0], q[1], zg + 0.5), (1.7, 0.05, 0.45), yaw=yaw, tile=1.0)
    for u in (-0.7, 0.7):
        r = (p[0] + u * ct, p[1] + u * st)
        B.g.box("det_metal", (r[0], r[1], zg - 0.1), (0.06, 0.4, 0.52), yaw=yaw, uv_full=True)


def build_extras(B, elements, to_local, extra_cross=()):
    """everything that is not a building outline"""
    def node_xy(e):
        X, Y = to_local(np.array([e["lon"]]), np.array([e["lat"]]))
        return np.array([float(X[0]), float(Y[0])])

    def way_xy(e):
        g = [p for p in (e.get("geometry") or []) if p]
        if len(g) < 4:
            return None
        X, Y = to_local(np.array([p["lon"] for p in g]), np.array([p["lat"] for p in g]))
        P = np.c_[X, Y]
        return P if np.allclose(P[0], P[-1]) else None
    cross, lots, n_lot, area_lot = [], [], 0, 0.0
    fuel_done = []
    try:
        import ajka_landmarks as AL_
        fuel_done += AL_.fuel_skip(to_local)          # stations modelled from the aerial photo
    except Exception:  # noqa
        pass
    for e in elements:
        t = e.get("tags", {})
        if e["type"] == "node":
            p = node_xy(e)
            if t.get("highway") == "crossing" and (t.get("crossing") in ("uncontrolled", "zebra", "marked",
                                                                          "traffic_signals")
                                                    or t.get("crossing:markings") or t.get("crossing_ref") == "zebra"):
                cross.append(p)
            elif t.get("amenity") == "fast_food" and "fe" in (t.get("name") or "").lower():
                dirn, d, _ = toward_road(B, p)
                yaw = math.atan2(dirn[1], dirn[0]) - math.pi / 2
                sign = "det_sign_bufe" if "Szerpentin" in t.get("name", "") else None
                kiosk(B, p, yaw, 6.0, 4.0, 2.9, "det_wood", "det_roof_clay", sign)
                B.notes["kiosks"] = B.notes.get("kiosks", 0) + 1
            elif t.get("amenity") == "toilets":
                dirn, _, _ = toward_road(B, p)
                kiosk(B, p, math.atan2(dirn[1], dirn[0]), 2.6, 2.2, 2.5, "det_wood", "det_roof_iron")
            elif t.get("tourism") == "picnic_site":
                dirn, _, _ = toward_road(B, p)
                yaw = math.atan2(dirn[1], dirn[0])
                for k, off in enumerate((-4.0, 0.0, 4.0)):
                    q = p + np.array([-dirn[1], dirn[0]]) * off - dirn * 3.0
                    picnic_table(B, q, yaw + math.pi / 2)
                for k in range(3):                                  # the red-brown brick bins of the lay-by
                    q = p + np.array([-dirn[1], dirn[0]]) * (k * 9.0 - 9.0) + dirn * 2.0
                    B.g.box("det_red_brick", (q[0], q[1], B.ground(*q) - 0.2), (0.45, 0.45, 1.05), yaw=yaw, tile=1.0)
            elif t.get("amenity") == "bench":
                dirn, d, _ = toward_road(B, p)
                if d < 60:
                    bench(B, p, math.atan2(dirn[1], dirn[0]) - math.pi / 2)
            elif t.get("amenity") == "waste_basket":
                B.g.box("det_metal", (p[0], p[1], B.ground(*p) - 0.1), (0.4, 0.4, 0.95), uv_full=True)
            elif t.get("amenity") == "fuel":
                if not any(np.hypot(*(p - q)) < 40 for q in fuel_done):
                    fuel_station(B, p, None, t)
                    fuel_done.append(p)
        elif e["type"] == "way" and (t.get("leisure") == "pitch" or t.get("landuse") == "cemetery"):
            P = way_xy(e)
            if P is None or len(P) < 5 or B.road_dist(*P[:-1].mean(0)) > 200:
                continue
            if t.get("leisure") == "pitch":
                pitch(B, _ccw(P), t)
            else:
                cemetery(B, _ccw(P), np.random.default_rng(int(e["id"]) % (2 ** 32)))
        elif e["type"] == "way":
            if t.get("amenity") in ("parking", "bus_station") or (t.get("amenity") == "fuel" and "building" not in t):
                if t.get("amenity") == "parking" and ("building" in t or t.get("parking") in (
                        "underground", "multi-storey", "rooftop")):
                    continue                                 # (a garage: its building stands there, no plate on the slope)
                P = way_xy(e)
                if P is None or len(P) < 4:
                    continue
                dmin = B.road_dist(*P.mean(0))
                if dmin > 160:
                    continue
                if B.S is not None and B.S.get("net") is not None and int(e["id"]) in B.S.get("lot_ids", ()):
                    a = float(abs(_db().poly_area(P[:-1])))         # part of the one-piece network (roadnet.py)
                else:
                    a = surface(B, P[:-1], "det_asphalt", lift=0.05, group="road")
                n_lot += 1
                area_lot += a
                if t.get("amenity") == "fuel" and "building" not in t and not t.get("bakony:fuel"):
                    # a station mapped only as its forecourt (Ajka OMV): canopy, pumps and pylon on it
                    c = P[:-1].mean(0)
                    if not any(np.hypot(*(c - q)) < 40 for q in fuel_done):
                        fuel_station(B, c, None, t)
                        fuel_done.append(c)
                if t.get("amenity") == "parking" and a > 0 and int(e["id"]) not in EMPTY_LOTS:
                    import cars
                    _, dl_ = B.nearest(*P[:-1].mean(0))
                    lt_ = next((l_ for l_ in (B.S or {}).get("lots") or () if l_["id"] == int(e["id"])), None)
                    clear_ = None
                    if lt_ is not None and lt_["bld"]:          # not into the shop standing on it
                        import roadnet as NET
                        clear_ = lambda q_, lt_=lt_: any(NET.poly_sdf([q_[0]], [q_[1]], b_)[0] < 2.6 for b_ in lt_["bld"])  # noqa: E731
                    rng_ = np.random.default_rng(int(e["id"]) % (2 ** 32))
                    my_ = []
                    if lt_ is not None:
                        import roadnet as NET
                        my_ = [b_ for b_ in NET.bays(B.S) if B.S["lots"][b_["lot"]] is lt_]
                    if len(my_) >= 3:                                # in the painted bays
                        n_cars = cars.park_bays(B, my_, rng_, fill=0.32 if dl_ < 160 else 0.2)
                    else:
                        n_cars = cars.park(B, P[:-1], rng_, keep_clear=clear_,
                                           fill=0.4 if dl_ < 160 else 0.22)        # side-street lots: fewer cars
                    B.notes["parked_cars"] = B.notes.get("parked_cars", 0) + n_cars
            if t.get("amenity") == "fuel" and "building" in t:
                P = way_xy(e)
                if P is not None:
                    c = P[:-1].mean(0)
                    if not any(np.hypot(*(c - q)) < 40 for q in fuel_done):
                        fuel_station(B, c, P[:-1], t)
                        fuel_done.append(c)
    n_osm = len(cross)
    for p in extra_cross:                                  # zebra markings seen by Mapillary that OSM does not have
        if all(np.hypot(*(p - q)) > 25.0 for q in cross):
            cross.append(p)
    B.notes["crossings_from_mapillary"] = len(cross) - n_osm
    crossings(B, cross)
    B.notes["lots"] = n_lot
    B.notes["lot_m2"] = int(area_lot)


def fuel_station(B, p, shop_poly, tags=None):
    """canopy over two pump islands between the shop and the road, in the brand's colours (MOL, Shell, OMV,
    MPetrol: city.FUEL), with a price pylon at the road"""
    import city as CT
    key = CT.fuel_key(tags)
    band = "det_fuel_%s" % key
    dirn, d, i = toward_road(B, p)
    # the road the station faces: the loop or an open-world street (road_frame)
    rcx, rcy, rtx, rty, _, _, rhw = B.road_frame(float(p[0]), float(p[1]))
    if shop_poly is not None:
        half = float(np.abs((shop_poly - p) @ dirn).max())
        c = p + dirn * (half + 9.0)
    else:
        c = p.copy()
    # keep the canopy (16 x 9 m) off every carriageway
    for _ in range(20):
        if B.road_dist(float(c[0]), float(c[1])) >= B.hw + 6.5:
            break
        c = c - dirn * 0.8
    yaw = math.atan2(rty, rtx)
    zg = B.ground(*c)
    canopy(B, c, yaw, 16.0, 9.0, zg + 4.8, 0.7, "det_concrete", band, posts=4)
    # price pylon by the road edge, brand panel on both faces
    q = np.array([rcx, rcy]) - dirn * (rhw + 2.2) + np.array([rtx, rty]) * 10.0
    if B.road_dist(float(q[0]), float(q[1])) >= B.hw + 1.2:
        zq = B.ground(float(q[0]), float(q[1]))
        B.g.box("det_clad_grey", (q[0], q[1], zq - 0.3), (1.5, 0.35, 6.3), yaw=yaw, uv_full=True)
        ct_, st_ = math.cos(yaw), math.sin(yaw)
        for s_ in (-1.0, 1.0):
            o_ = np.array([-st_, ct_]) * 0.19 * s_
            a_ = q + o_ + np.array([ct_, st_]) * 0.72 * s_          # faces outwards (away from the pylon)
            b_ = q + o_ - np.array([ct_, st_]) * 0.72 * s_
            B.g.quad(band, (a_[0], a_[1], zq + 4.6), (b_[0], b_[1], zq + 4.6), (b_[0], b_[1], zq + 5.9), (a_[0], a_[1], zq + 5.9))
            B.g.quad("det_signback", (a_[0], a_[1], zq + 1.4), (b_[0], b_[1], zq + 1.4), (b_[0], b_[1], zq + 4.4), (a_[0], a_[1], zq + 4.4))
    B.notes["fuel_" + key] = B.notes.get("fuel_" + key, 0) + 1
    ct, st = math.cos(yaw), math.sin(yaw)
    for v in (-2.2, 2.2):
        q = (c[0] - v * st, c[1] + v * ct)
        B.g.box("det_concrete", (q[0], q[1], zg - 0.1), (9.0, 1.2, 0.35), yaw=yaw, tile=1.0)
        for u in (-2.5, 2.5):
            r = (q[0] + u * ct, q[1] + u * st)
            B.g.box("det_clad_grey", (r[0], r[1], zg + 0.25), (0.9, 0.5, 1.7), yaw=yaw, tile=1.0)
    if shop_poly is None:                                  # node-only station: a small shop behind the canopy
        al = np.array([rtx, rty])
        for s in [c - dirn * 13.0] + [c + al * a_ - dirn * b_ for a_, b_ in ((16.0, 4.0), (-16.0, 4.0), (17.0, 0.0), (-17.0, 0.0),
                                                                              (14.0, 10.0), (-14.0, 10.0), (0.0, 17.0), (0.0, 21.0))]:
            cs = [s + al * u_ * 5.8 + dirn * v_ * 4.4 for u_ in (-1, 0, 1) for v_ in (-1, 0, 1)]
            if all(B.road_dist(float(q_[0]), float(q_[1])) > B.hw + 0.6 for q_ in cs):
                kiosk(B, s, yaw, 10.0, 7.0, 3.4, "det_wall_white", "det_roof_grey", None)
                break
    lot = [c + np.array([u * ct - v * st, u * st + v * ct]) for u, v in ((-12, -8), (12, -8), (12, 8), (-12, 8))]
    surface(B, np.array(lot), "det_asphalt", lift=0.04, group="road")
    B.notes["fuel_stations"] = B.notes.get("fuel_stations", 0) + 1
