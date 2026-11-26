"""
works.py - the elevated things of the works in Ajka (OSM): conveyor galleries (building=industrial, layer=1) on trestles
over roads and railways, overhead pipelines on racks, open roofs on posts; and big buildings clipped off the streets.
"""
import math

import numpy as np


def _free(B, p, road=1.0, rail=3.2):
    """nothing drivable here (asphalt, loop road, railway)"""
    p = np.asarray(p, float)
    if B.road_dist(float(p[0]), float(p[1])) < B.hw + road:
        return False
    if B.S is not None and B.S.get("net") is not None:
        import roadnet as NET
        if NET.field_at(B.S, p[None])[0] < road:
            return False
    rw = B.c.get("railway")
    if rw and rw.get("tracks"):
        for t in rw["tracks"]:
            P = t["P"]
            if ((P.min(0) - 10 < p) & (p < P.max(0) + 10)).all() and np.hypot(*(P - p).T).min() < rail + 1.5:
                return False
    return True


def _over(B, p):
    """height the underside has to clear at p: the road / ground there"""
    return B.ground(float(p[0]), float(p[1]))


def _quad2(g, mat, a, b, c, d, uv, group="vis"):
    g.quad(mat, a, b, c, d, uv=uv, group=group)


def gallery(B, P, clear=5.6, height=3.4):
    """covered conveyor bridge: a clad tube with a window band on steel trestles"""
    import detail_build as DB
    c, a, b, th = DB.min_rect(P)
    u = np.array([math.cos(th), math.sin(th)])
    v = np.array([-u[1], u[0]])
    L, hw = 2 * a, float(np.clip(b, 1.5, 3.5))
    s = np.linspace(0.0, L, max(3, int(L / 6.0) + 1))
    C = np.asarray(c)[None] - u * a + u * s[:, None]
    zg = np.array([max(_over(B, p), _over(B, p + v * hw), _over(B, p - v * hw)) for p in C])
    need = zg + np.array([clear if _free(B, p, 1.5) else clear + 0.8 for p in C])
    # the straight line over all of it that lies lowest: steps of slope
    best = None
    for k in np.linspace(-0.08, 0.08, 33):
        z0 = float((need - k * s).max())
        m = float((z0 + k * s - need).mean())
        if best is None or m < best[0]:
            best = (m, z0, k)
    z = best[1] + best[2] * s
    g = B.g
    for i in range(len(s) - 1):
        p0, p1 = C[i], C[i + 1]
        l0, l1 = s[i] / 4.0, s[i + 1] / 4.0
        for sd in (1.0, -1.0):
            q0, q1 = p0 + v * sd * hw, p1 + v * sd * hw
            A, Bq = (q1, q0) if sd > 0 else (q0, q1)
            zA, zB = (z[i + 1], z[i]) if sd > 0 else (z[i], z[i + 1])
            g.quad("det_clad_grey", (A[0], A[1], zA), (Bq[0], Bq[1], zB), (Bq[0], Bq[1], zB + height), (A[0], A[1], zA + height),
                   uv=((l0, 0), (l1, 0), (l1, height / 4.0), (l0, height / 4.0)))
            o = v * sd * 0.03                                 # window band
            f0, f1 = 0.18, 0.82
            w0, w1 = A + (Bq - A) * f0 + o, A + (Bq - A) * f1 + o
            za, zb = zA + (zB - zA) * f0 + height - 1.35, zA + (zB - zA) * f1 + height - 1.35
            g.quad("det_window", (w0[0], w0[1], za), (w1[0], w1[1], zb), (w1[0], w1[1], zb + 0.8), (w0[0], w0[1], za + 0.8), uv=((0, 0), (2, 0), (2, 1), (0, 1)))
        for dz, mat in ((0.0, "det_concrete"), (height, "det_roof_grey")):
            q = [p0 + v * hw, p0 - v * hw, p1 - v * hw, p1 + v * hw]
            zz = [z[i] + dz, z[i] + dz, z[i + 1] + dz, z[i + 1] + dz]
            g.quad(mat, *[(w[0], w[1], h) for w, h in zip(q, zz)], uv=((0, l0), (1, l0), (1, l1), (0, l1)), double=True)
    for e, sg in ((0, -1.0), (-1, 1.0)):
        p, ze = C[e], z[e]
        q0, q1 = p - v * hw * sg * -1, p + v * hw * sg * -1
        g.quad("det_clad_grey", (q0[0], q0[1], ze), (q1[0], q1[1], ze), (q1[0], q1[1], ze + height), (q0[0], q0[1], ze + height), double=True)
    yaw = math.atan2(u[1], u[0])
    n = 0
    t = 6.0
    while t < L - 3.0:
        for d in (0.0, 2.0, -2.0, 4.0, -4.0, 6.0, 8.0, 10.0):       # beside roads and rails, not on them
            p = np.asarray(c) - u * a + u * (t + d)
            if 2.0 < t + d < L - 2.0 and all(_free(B, p + v * o, 1.6) for o in (-hw - 0.8, 0.0, hw + 0.8)):
                zt = best[1] + best[2] * (t + d)
                for sd in (-1.0, 1.0):
                    q = p + v * sd * (hw - 0.2)
                    zq = B.ground(float(q[0]), float(q[1]))
                    g.box("det_metal", (q[0], q[1], zq - 0.4), (0.35, 0.35, zt - zq + 0.4), yaw=yaw, tile=2.0, group="phys")
                zq = B.ground(float(p[0]), float(p[1]))
                for f in (0.35, 0.72, 1.0):
                    zz = zq + (zt - zq) * f - 0.3
                    g.box("det_metal", (p[0], p[1], zz), (0.22, 2 * hw - 0.2, 0.26), yaw=yaw, tile=2.0)
                n += 1
                break
        t += 22.0
    B.notes["conveyor_galleries"] = B.notes.get("conveyor_galleries", 0) + 1
    B.notes["trestles"] = B.notes.get("trestles", 0) + n


def open_roof(B, P, h=3.6):
    """building=roof: a flat roof on posts (stands clear of the carriageway, posts beside it)"""
    import detail_build as DB
    c, a, b, th = DB.min_rect(P)
    u = np.array([math.cos(th), math.sin(th)])
    v = np.array([-u[1], u[0]])
    W = lambda x, y: np.asarray(c) + u * x + v * y                       # noqa: E731
    cs = [W(-a, -b), W(a, -b), W(a, b), W(-a, b)]
    over = not all(_free(B, q, 0.3) for q in cs + [np.asarray(c)])
    zt = max(B.ground(float(q[0]), float(q[1])) for q in cs + [np.asarray(c)]) + (max(h, 4.8) if over else h)
    g = B.g
    for dz, mat in ((0.0, "det_roof_grey"), (0.28, "det_roof_grey")):
        g.quad(mat, *[(q[0], q[1], zt + dz) for q in cs], uv=((0, 0), (a / 2, 0), (a / 2, b / 2), (0, b / 2)), double=True)
    for k in range(4):
        p, q = cs[k], cs[(k + 1) % 4]
        g.quad("det_metal", (p[0], p[1], zt), (q[0], q[1], zt), (q[0], q[1], zt + 0.28), (p[0], p[1], zt + 0.28))
    nx = max(2, int(round(2 * a / 6.0)) + 1)
    for x in np.linspace(-a + 0.4, a - 0.4, nx):
        for y in ((-b + 0.3, b - 0.3) if b > 1.2 else (0.0,)):
            q = W(x, y)
            if _free(B, q, 0.5, 2.0):
                zq = B.ground(float(q[0]), float(q[1]))
                g.box("det_metal", (q[0], q[1], zq - 0.3), (0.14, 0.14, zt - zq + 0.3), uv_full=True, group="phys")
    B.notes["open_roofs"] = B.notes.get("open_roofs", 0) + 1


def pipelines(B, elements, to_local):
    """overhead pipelines: two pipes on racks, high over every road"""
    n = 0.0
    for e in elements:
        t = e.get("tags", {})
        if e["type"] != "way" or t.get("man_made") != "pipeline" or t.get("location") not in ("overhead", "overground") or not e.get("geometry"):
            continue
        gm = [q for q in e["geometry"] if q]
        x, y = to_local(np.array([q["lon"] for q in gm]), np.array([q["lat"] for q in gm]))
        P = np.c_[x, y]
        if len(P) < 2 or min(B.road_dist(float(a), float(b)) for a, b in P) > 300.0:
            continue
        S = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        s = np.unique(np.r_[np.arange(0.0, S[-1], 9.0), S])
        C = np.c_[np.interp(s, S, P[:, 0]), np.interp(s, S, P[:, 1])]
        zg = np.array([B.ground(float(a), float(b)) for a, b in C])
        fr = np.array([_free(B, q, 1.5) for q in C])
        z = zg + 4.6
        for k in np.nonzero(~fr)[0]:
            z[max(0, k - 2):k + 3] = np.maximum(z[max(0, k - 2):k + 3], zg[k] + 5.6)
        for _ in range(4):
            z[1:-1] = np.maximum(z[1:-1], 0.5 * (z[:-2] + z[2:]))
        tg = np.gradient(C, axis=0)
        tg /= np.maximum(np.hypot(*tg.T), 1e-9)[:, None]
        nr = np.c_[-tg[:, 1], tg[:, 0]]
        sides = 7
        an = np.linspace(0, 2 * math.pi, sides, endpoint=False)
        for off, r in ((-0.45, 0.28), (0.4, 0.2)):
            V, F, U = [], [], []
            for k in range(len(C)):
                c = C[k] + nr[k] * off
                for q, w in enumerate(an):
                    V.append((c[0] + nr[k, 0] * r * math.cos(w), c[1] + nr[k, 1] * r * math.cos(w), z[k] + 0.35 + r * math.sin(w)))
                    U.append((q / sides * 2.0, s[k] / 2.0))
            for k in range(len(C) - 1):
                for q in range(sides):
                    a, b = k * sides + q, k * sides + (q + 1) % sides
                    F += [(a, b, b + sides), (a, b + sides, a + sides), (a, b + sides, b), (a, a + sides, b + sides)]
            B.g.add("det_metal", V, F, U, "vis")
        for k in range(len(C)):
            if not fr[k]:
                continue
            yaw = math.atan2(tg[k, 1], tg[k, 0])
            B.g.box("det_concrete", (C[k, 0], C[k, 1], zg[k] - 0.4), (0.3, 0.3, z[k] - zg[k] + 0.35), yaw=yaw, tile=2.0, group="phys")
            B.g.box("det_concrete", (C[k, 0], C[k, 1], z[k] - 0.18), (0.25, 1.7, 0.22), yaw=yaw, tile=2.0)
        n += float(S[-1])
    B.notes["pipe_racks_m"] = int(n)


def clip_off_roads(B, P, margin=0.9, res=0.5):
    """the parts of footprint P clear of every carriageway (list of polygons)"""
    import contourpy
    import roadnet as NET
    lo, hi = P.min(0) - 1.0, P.max(0) + 1.0
    if float(np.prod(hi - lo)) > 4e5:
        res = 1.0
    xs, ys = np.arange(lo[0], hi[0] + res, res), np.arange(lo[1], hi[1] + res, res)
    X, Y = np.meshgrid(xs, ys)
    Q = np.c_[X.ravel(), Y.ravel()]
    sd = NET.poly_sdf(Q[:, 0], Q[:, 1], P)
    f = np.full(len(Q), 12.0)
    m = sd < 1.5
    f[m] = NET.field_at(B.S, Q[m]) if B.S is not None and B.S.get("net") is not None else 12.0
    for k in np.nonzero(m)[0][::1]:
        i, d = B.nearest(float(Q[k, 0]), float(Q[k, 1]))
        f[k] = min(f[k], d - B.hw_at(i))
    G = np.maximum(sd, margin - f).reshape(X.shape)
    out = []
    for ln in contourpy.contour_generator(xs, ys, G, name="serial").lines(0.0):
        ln = np.asarray(ln, float)
        if len(ln) < 5 or np.hypot(*(ln[0] - ln[-1])) > 0.01:
            continue
        r = ln[:-1]
        r = r[NET._dp_keep(r, np.zeros(len(r), bool), 0.55)]
        a = 0.5 * (float(np.dot(r[:, 0], np.roll(r[:, 1], -1)) - np.dot(np.roll(r[:, 0], -1), r[:, 1])))
        if len(r) >= 3 and abs(a) > 40.0 and NET.poly_sdf(r[:1, 0], r[:1, 1], P)[0] < 1.0:
            out.append(r if a > 0 else r[::-1])
    return out


def springs(B, elements, to_local):
    """springs and wells by the road (Sarcsi-kut, Laszlo-forras): a stone well with a little roof, a bench, picnic tables"""
    import landmarks as LM
    import town_extras as TE
    n = 0
    for e in elements:
        t = e.get("tags", {})
        if e["type"] != "node" or "lon" not in e or not (t.get("natural") == "spring" or t.get("tourism") == "picnic_site"):
            continue
        x, y = to_local(np.array([e["lon"]]), np.array([e["lat"]]))
        p = np.array([float(x[0]), float(y[0])])
        if B.road_dist(*p) > B.hw + 60.0:
            continue
        for d in (0.0, 2.0, 4.0, 6.0, 9.0):                       # off the asphalt
            q = next((p + np.array([math.cos(a), math.sin(a)]) * d for a in np.linspace(0, 2 * math.pi, 9)
                      if _free(B, p + np.array([math.cos(a), math.sin(a)]) * d, 2.6)), None)
            if q is not None:
                break
        if q is None:
            continue
        zg = B.ground(float(q[0]), float(q[1]))
        if t.get("natural") == "spring":
            TE.cyl(B, "det_concrete", q, 0.85, 0.8, zg - 0.4, zg + 0.75, sides=14, cap=True, tile=1.5, group="phys")
            for sx in (-0.95, 0.95):
                B.g.box("det_wood", (q[0] + sx, q[1], zg - 0.3), (0.14, 0.14, 2.6), tile=1.0)
            for sy in (1.0, -1.0):
                B.g.quad("det_roof_grey", (q[0] - 1.35, q[1] + sy * 1.05, zg + 2.05), (q[0] + 1.35, q[1] + sy * 1.05, zg + 2.05),
                         (q[0] + 1.35, q[1], zg + 2.75), (q[0] - 1.35, q[1], zg + 2.75), double=True)
        else:
            for k in range(3):
                r = q + np.array([math.cos(k * 2.1), math.sin(k * 2.1)]) * (3.0 if k else 0.0)
                if _free(B, r, 1.5):
                    LM.picnic_table(B, r, 0.7 * k)
        n += 1
    B.notes["springs_picnics"] = n
