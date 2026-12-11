"""bld.py (v92) - what makes a house a house: windows, doors, gutters, chimneys, dormers, gable trim, hall and church parts.
One picture (det_bld, bld_tex.py) holds all of it, so a chunk of town costs one more draw call, not twenty. det_bldlit =
the same picture on the windows that are lit at night. Geometry is collected per building and added once (class Acc).
detail_build.house / _hall / _block_wall / church_tower call in here."""
import math

import numpy as np

MATERIALS = ("det_bld", "det_bldlit")
PX, NC = 2048, 8
CELLS = ["w_roll", "w_old", "w_mod", "w_wide", "w_shut", "w_closed", "w_dark", "w_bath",
         "w_pan", "w_balc", "w_attic", "w_stair", "w_church", "w_strip", "w_velux", "w_off",
         "d_wood", "d_white", "d_green", "d_grey", "d_block", "d_church", "d_steel", "d_double",
         "g_white", "g_brown", "g_grey", "r_blue", "r_grey", "r_red", "solar", "louvre",
         "brick", "plaster", "conc", "ac", "meter", "dish", "clock", "vent",
         "wooddark", "woodlight", "membrane", "copper", "slate", "dock", "stairs", "swatch"]
SW = dict(white=(238, 236, 230), cream=(226, 214, 188), gut_brown=(92, 58, 42), gut_grey=(128, 130, 130), gut_white=(224, 224, 220),
          gut_copper=(112, 150, 132), wood=(104, 70, 44), wood2=(150, 112, 72), soffit=(176, 148, 112), iron=(52, 54, 56),
          grey=(158, 154, 146), concd=(118, 114, 108), steel=(150, 154, 156), yellow=(222, 178, 40), red=(168, 44, 36), blue=(34, 70, 140),
          ridge0=(150, 76, 50), ridge1=(118, 60, 46), ridge2=(88, 62, 50), ridge3=(66, 66, 70), ridge4=(120, 120, 118), ridge5=(42, 42, 46),
          potred=(160, 84, 58), black=(24, 24, 26), green=(70, 104, 74), stone=(196, 186, 166), gold=(196, 160, 60), ral7016=(56, 62, 68),
          socle=(112, 100, 86), pink=(206, 168, 154))
SWN = list(SW)
WIN = {"w_roll": (1.25, 1.45), "w_old": (1.1, 1.5), "w_mod": (1.5, 1.45), "w_wide": (2.1, 1.45), "w_shut": (1.9, 1.45), "w_closed": (1.25, 1.45),
       "w_dark": (1.5, 1.4), "w_bath": (0.7, 0.7)}
STYLES = [(("w_roll", "w_roll", "w_closed"), .30), (("w_old",), .20), (("w_mod", "w_mod", "w_wide"), .24), (("w_shut",), .12),
          (("w_dark", "w_dark", "w_roll"), .14)]


def uv(cell, m=0.008):
    if cell in SW:
        i = SWN.index(cell)
        k = CELLS.index("swatch")
        c, r = k % NC, k // NC
        x, y = (c + (i % 8 + .5) / 8) / NC, (r + (i // 8 + .5) / 8) / NC
        e = .15 / 64
        return ((x - e, 1 - y - e), (x + e, 1 - y - e), (x + e, 1 - y + e), (x - e, 1 - y + e))
    k = CELLS.index(cell)
    c, r = k % NC, k // NC
    u0, u1, v0, v1 = (c + m) / NC, (c + 1 - m) / NC, 1 - (r + 1 - m) / NC, 1 - (r + m) / NC
    return ((u0, v0), (u1, v0), (u1, v1), (u0, v1))


_UV = {}


class Acc:
    """one building's triangles in the atlas"""

    def __init__(self):
        self.b = {}

    def poly(self, cell, pts, mat="det_bld"):
        """3 or 4 points, counter-clockwise from the front"""
        V, F, T = self.b.setdefault(mat, ([], [], []))
        n = len(V)
        if cell not in _UV:
            _UV[cell] = uv(cell)
        V.extend(pts)
        T.extend(_UV[cell][:len(pts)])
        F.append((n, n + 1, n + 2))
        if len(pts) == 4:
            F.append((n, n + 2, n + 3))

    def both(self, cell, pts, mat="det_bld"):
        self.poly(cell, pts, mat)
        self.poly(cell, list(pts)[::-1], mat)

    def flush(self, g, group="vis"):
        for mat, (V, F, T) in self.b.items():
            if F:
                g.add(mat, V, F, T, group)
        self.b = {}


class Fr:
    """a wall: t along it, o out of it, z up"""

    def __init__(self, p0, d):
        self.x, self.y, self.dx, self.dy = float(p0[0]), float(p0[1]), float(d[0]), float(d[1])

    def p(self, t, o, z):
        return (self.x + self.dx * t + self.dy * o, self.y + self.dy * t - self.dx * o, z)

    def q(self, A, cell, t0, t1, z0, z1, o=0.03, mat="det_bld"):
        A.poly(cell, [self.p(t0, o, z0), self.p(t1, o, z0), self.p(t1, o, z1), self.p(t0, o, z1)], mat)

    def box(self, A, cell, t0, t1, o0, o1, z0, z1, f="flrt"):
        """f: f(ront) l(eft) r(ight) t(op) b(ottom) k (back)"""
        p = self.p
        if "f" in f:
            A.poly(cell, [p(t0, o1, z0), p(t1, o1, z0), p(t1, o1, z1), p(t0, o1, z1)])
        if "r" in f:
            A.poly(cell, [p(t1, o1, z0), p(t1, o0, z0), p(t1, o0, z1), p(t1, o1, z1)])
        if "l" in f:
            A.poly(cell, [p(t0, o0, z0), p(t0, o1, z0), p(t0, o1, z1), p(t0, o0, z1)])
        if "t" in f:
            A.poly(cell, [p(t0, o1, z1), p(t1, o1, z1), p(t1, o0, z1), p(t0, o0, z1)])
        if "b" in f:
            A.poly(cell, [p(t0, o0, z0), p(t1, o0, z0), p(t1, o1, z0), p(t0, o1, z0)])
        if "k" in f:
            A.poly(cell, [p(t1, o0, z0), p(t0, o0, z0), p(t0, o0, z1), p(t1, o0, z1)])


def _lit(r, p=0.3):
    return "det_bldlit" if r.random() < p else "det_bld"


def style(r):
    """what this house's windows, door, gutters look like"""
    w = STYLES[int(r.choice(len(STYLES), p=[s[1] for s in STYLES]))][0]
    old = w[0] in ("w_old", "w_shut")
    return dict(win=w, door=str(r.choice(["d_wood", "d_green"] if old else (["d_grey"] if w[0] == "w_dark" else ["d_white", "d_wood"]))),
                gut=str(r.choice(["gut_brown", "gut_grey", "gut_white", "gut_copper"], p=[.45, .33, .17, .05])),
                gar=str(r.choice(["g_white", "g_brown", "g_grey"])), sill="grey" if r.random() < .6 else "white",
                wood="wood" if r.random() < .6 else "wood2", big=w[0] in ("w_mod", "w_dark"))


def house_wall(A, st, p0, d, L, floor, top, n_fl, front, near, mid, r):
    """openings of one wall of an ordinary house. front: the street side (the door, perhaps a garage)"""
    fr = Fr(p0, d)
    fh = (top - floor) / n_fl
    taken = []
    if front:
        td = L / 2
        if 9.5 < L < 17 and n_fl <= 2 and r.random() < .28:
            t = (L - 1.9) if r.random() < .5 else 1.9
            fr.q(A, st["gar"], t - 1.3, t + 1.3, floor - .22, floor + 2.0)
            taken.append((t - 1.5, t + 1.5))
            td = L * .42 if t > L / 2 else L * .58
        w = .55 if st["big"] else .5
        fr.q(A, st["door"], td - w, td + w, floor, floor + 2.12, .04)
        taken.append((td - .75, td + 1.05))
        if near:
            fr.box(A, "conc", td - .85, td + .85, .0, .95, floor - .5, floor - .02)
            fr.box(A, "conc", td - .85, td + .85, .95, 1.3, floor - .6, floor - .17)
            fr.q(A, "meter", td + .72, td + 1.0, floor + 1.1, floor + 1.5, .06)
            k = r.random()
            if k < .35:                                             # a small pitched porch roof on two posts
                z = floor + 2.35
                A.poly("ridge0", [fr.p(td - 1.2, 1.35, z), fr.p(td + 1.2, 1.35, z), fr.p(td + 1.2, .0, z + .45), fr.p(td - 1.2, .0, z + .45)])
                A.poly("soffit", [fr.p(td - 1.2, 0, z + .4), fr.p(td + 1.2, 0, z + .4), fr.p(td + 1.2, 1.35, z - .05), fr.p(td - 1.2, 1.35, z - .05)])
                fr.box(A, st["wood"], td - 1.2, td + 1.2, 1.3, 1.36, z - .1, z + .02, "f")
                for s in (-1, 1):
                    fr.box(A, st["wood"], td + s * 1.05 - .06, td + s * 1.05 + .06, 1.14, 1.26, floor - .4, z, "flrk")
            elif k < .8:                                            # a flat canopy
                fr.box(A, "conc" if k < .6 else "ral7016", td - .85, td + .85, 0, .9, floor + 2.4, floor + 2.5, "flrtb")
    n = int((L - .9) // (3.1 if st["big"] else 2.8))
    if n <= 0:
        if L > 1.7 and mid:                                          # a narrow wall: the bathroom window
            for fl in range(n_fl):
                fr.q(A, "w_bath", L / 2 - .35, L / 2 + .35, floor + fl * fh + 1.5, floor + fl * fh + 2.2)
        return
    for fl in range(n_fl):
        for k in range(n):
            t = (k + .5) * L / n
            c = st["win"][int(r.integers(len(st["win"])))]
            w, h = WIN[c]
            if w > L / n - .35:
                w *= (L / n - .35) / w
            h = min(h, fh - 1.15)
            if fl == 0 and any(t + w / 2 > a and t - w / 2 < b for a, b in taken):
                continue
            zb = floor + fl * fh + .9
            fr.q(A, c, t - w / 2, t + w / 2, zb, zb + h, .03, _lit(r))
            if near and fl < 3:
                fr.box(A, st["sill"], t - w / 2 - .07, t + w / 2 + .07, 0, .13, zb - .06, zb, "ft")
                fr.box(A, "white", t - w / 2 - .05, t + w / 2 + .05, 0, .07, zb + h - .02, zb + h + .1, "fb")
    if near and not front and r.random() < .16:
        t, z = L * r.uniform(.15, .85), floor + (n_fl - 1) * fh + 2.35
        fr.box(A, "steel", t - .4, t + .4, .05, .35, z, z + .5, "lrtb")
        fr.q(A, "ac", t - .4, t + .4, z, z + .5, .35)
    if near and r.random() < .15:                                   # a satellite dish on the wall
        t, z = L * r.uniform(.08, .2), top - .5
        h6 = [fr.p(t + .26 * math.cos(k_ * math.pi / 3), .4 + .12 * math.cos(k_ * math.pi / 3), z + .26 * math.sin(k_ * math.pi / 3)) for k_ in range(6)]
        A.both("steel", [h6[0], h6[1], h6[2], h6[3]])
        A.both("steel", [h6[3], h6[4], h6[5], h6[0]])


def roof(A, st, W, a, b, o, hip, z_eave, z_ridge, top, pitch, ridge_sw, near, mid, r, shed, full, zg):
    """the trim of a pitched roof: gutters, soffit, ridge and hip tiles, barge boards, chimney, dormer, roof windows"""
    Ax, B = a + o, b + o
    cs = [W(-Ax, -B, 0), W(Ax, -B, 0), W(Ax, B, 0), W(-Ax, B, 0)]
    tanp = math.tan(pitch)
    for k in range(4):
        if not hip and k % 2 == 1:
            continue
        p, q = cs[k], cs[(k + 1) % 4]
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        if L < .5:
            continue
        fr = Fr(p, ((q[0] - p[0]) / L, (q[1] - p[1]) / L))
        fr.q(A, st["wood"], 0, L, z_eave - .16, z_eave + .03, .0)
        if mid:
            A.poly("soffit", [fr.p(0, -o, z_eave - .12), fr.p(L, -o, z_eave - .12), fr.p(L, 0, z_eave - .12), fr.p(0, 0, z_eave - .12)])
            if near:
                fr.box(A, st["gut"], 0, L, 0, .12, z_eave - .06, z_eave + .05, "ftb")
            if near and full and k % 2 == 0 and not shed:
                fr.box(A, st["gut"], o + .12, o + .21, -o, -o + .1, zg - .1, z_eave - .05, "flr")      # a downpipe
    rl = max(a - b, 0.0) if hip else Ax
    if mid and rl > .3:
        for s in (-1, 1):                                            # ridge tiles
            q = [W(-rl, s * .16, z_ridge - .16 * tanp + .05), W(rl, s * .16, z_ridge - .16 * tanp + .05), W(rl, 0, z_ridge + .06), W(-rl, 0, z_ridge + .06)]
            A.poly(ridge_sw, q if s < 0 else [q[1], q[0], q[3], q[2]])
    if hip and near:
        for su in (-1, 1):
            for sv in (-1, 1):                                       # hip tiles: two thin strips folded over the hip line
                e0, e1 = np.array(W(su * Ax, sv * B, z_eave + .04)), np.array(W(su * rl, 0, z_ridge + .06))
                d = e1 - e0
                n = np.array([d[1], -d[0], 0.0])
                n *= .14 / max(math.hypot(n[0], n[1]), 1e-6)
                dn = np.array([0, 0, -.05])
                A.poly(ridge_sw, [tuple(e0 + n + dn), tuple(e0), tuple(e1), tuple(e1 + n + dn)][::-1])
                A.poly(ridge_sw, [tuple(e0), tuple(e0 - n + dn), tuple(e1 - n + dn), tuple(e1)][::-1])
    if not hip:
        rise = z_ridge - top
        for s in (1, -1):                                            # gable ends: barge boards, the attic window
            for sv in (1, -1):
                p0, p1 = W(s * (Ax + .02), sv * B, z_eave), W(s * (Ax + .02), 0, z_ridge)
                A.both(st["wood"], [(p0[0], p0[1], p0[2] - .2), (p0[0], p0[1], p0[2] + .02), (p1[0], p1[1], p1[2] + .02), (p1[0], p1[1], p1[2] - .2)])
            if not shed and rise > 1.5 and b > 2.0:
                w, h = (.5, 1.0) if rise > 2.0 else (.4, .7)
                zc, e = top + .3, s * (a + .03)
                A.poly("w_attic", [W(e, -s * w, zc), W(e, s * w, zc), W(e, s * w, zc + h), W(e, -s * w, zc + h)], _lit(r, .2))
    if shed:
        return

    def slope_z(v):
        return z_ridge - abs(v) * tanp
    ul = max(rl - .4, .2)
    n_ch = 2 if a > 7.5 and r.random() < .5 else (1 if r.random() < .9 else 0)

    def stack(u0, v0, s, z0, z1, cell, cap):
        for f0, f1 in (((-s, -s), (s, -s)), ((s, -s), (s, s)), ((s, s), (-s, s)), ((-s, s), (-s, -s))):
            A.poly(cell, [W(u0 + f0[0], v0 + f0[1], z0), W(u0 + f1[0], v0 + f1[1], z0), W(u0 + f1[0], v0 + f1[1], z1), W(u0 + f0[0], v0 + f0[1], z1)])
        if cap:
            A.poly(cell, [W(u0 - s, v0 - s, z1), W(u0 + s, v0 - s, z1), W(u0 + s, v0 + s, z1), W(u0 - s, v0 + s, z1)])
    for c in range(n_ch):
        u0, v0 = r.uniform(-.75, .75) * ul, r.uniform(.12, .4) * b * r.choice([-1, 1])
        zt = z_ridge + r.uniform(.45, .8)
        stack(u0, v0, .26, slope_z(v0) - .3, zt, "brick" if r.random() < .5 else "plaster", not mid)
        if mid:
            stack(u0, v0, .34, zt, zt + .1, "conc", True)
            if near:
                stack(u0, v0, .11, zt + .1, zt + .38, "potred", True)
    if not mid or b < 3.0:
        return

    def slopeq(u, v, w, l, cell, lift=.06, mat="det_bld"):
        """a flat thing on the slope: w along the ridge, l down the slope (horizontal run), at (u, v)"""
        sg = 1 if v >= 0 else -1
        v1, v0 = abs(v) + l / 2, abs(v) - l / 2
        q = [W(u - w / 2, sg * v1, slope_z(v1) + lift), W(u + w / 2, sg * v1, slope_z(v1) + lift), W(u + w / 2, sg * v0, slope_z(v0) + lift), W(u - w / 2, sg * v0, slope_z(v0) + lift)]
        if sg > 0:
            q = [q[1], q[0], q[3], q[2]]
        A.poly(cell, q, mat)
    k = r.random()
    sv = int(r.choice([-1, 1]))
    if k < .10 and ul > 1.6 and tanp > .3:                          # solar panels
        for j in range(int(min(4, (2 * ul) // 1.9))):
            slopeq(-ul + 1.0 + 1.9 * j, sv * b * .5, 1.85, min(1.9, b * .6), "solar", .1)
    elif k < .28 and near and tanp > .45:                            # roof windows
        for u in (-.5 * ul, .5 * ul)[:int(r.integers(1, 3))]:
            slopeq(u, sv * b * .55, .8, 1.0, "w_velux", .07, _lit(r, .2))
    elif k < .42 and tanp > .55 and z_ridge - top > 2.1 and ul > .6:   # a dormer
        vf = b * .72
        zb, zt = slope_z(vf), slope_z(vf) + 1.15
        zr = zt + .5
        if zr < z_ridge - .15:
            u0, w = r.uniform(-.4, .4) * ul, .85
            vb, vr = (z_ridge - zt) / tanp, (z_ridge - zr) / tanp
            f = lambda u, v, z: W(u0 + (-u if sv > 0 else u), sv * v, z)     # noqa: E731
            A.poly("plaster", [f(-w, vf, zb), f(w, vf, zb), f(w, vf, zt), f(-w, vf, zt)])
            A.poly("w_mod", [f(-.6, vf + .03, zb + .15), f(.6, vf + .03, zb + .15), f(.6, vf + .03, zt - .05), f(-.6, vf + .03, zt - .05)], _lit(r))
            A.poly("plaster", [f(-w, vf, zt), f(w, vf, zt), f(0, vf, zr)])
            for s in (-1, 1):
                A.both("plaster", [f(s * w, vf, zb), f(s * w, vf, zt), f(s * w, vb, zt)])
                e, dz = w + .2, .2 * .5 / w
                A.both(ridge_sw, [f(s * e, vf + .2, zt - dz), f(s * e, vb - .1, zt - dz), f(0, vr - .1, zr), f(0, vf + .2, zr)])
    if near and r.random() < .22:                                    # the old television aerial
        u, z = r.uniform(-.6, .6) * ul, z_ridge
        for q in ([W(u - .02, 0, z), W(u + .02, 0, z), W(u + .02, 0, z + 1.9), W(u - .02, 0, z + 1.9)],
                  [W(u, -.5, z + 1.75), W(u, .5, z + 1.75), W(u, .5, z + 1.79), W(u, -.5, z + 1.79)],
                  [W(u - .4, -.4, z + 1.74), W(u + .4, -.4, z + 1.74), W(u + .4, -.4, z + 1.78), W(u - .4, -.4, z + 1.78)],
                  [W(u - .3, .35, z + 1.74), W(u + .3, .35, z + 1.74), W(u + .3, .35, z + 1.78), W(u - .3, .35, z + 1.78)]):
            A.both("steel", q)


def tess(P):
    """triangles (indices) of a simple polygon of any shape, facing up"""
    from mathutils.geometry import tessellate_polygon
    from mathutils import Vector
    out = []
    for a, b, c in tessellate_polygon([[Vector((float(p[0]), float(p[1]), 0.0)) for p in P]]):
        s = (P[b][0] - P[a][0]) * (P[c][1] - P[a][1]) - (P[b][1] - P[a][1]) * (P[c][0] - P[a][0])
        out.append((a, b, c) if s > 0 else (a, c, b))
    return out


def _rect(P):
    import detail_build as DB
    c, a, b, th = DB.min_rect(P)
    return c, th, a, b


def flat_roof(B, A, P, z, zt, rm, near, mid, r, block=False):
    """a flat roof over the real outline, its parapet's inside and cap, and what stands on it"""
    P = np.asarray(P, float)
    B.g.add(rm, np.c_[P, np.full(len(P), z)], tess(P), P / 4.0)
    n = len(P)
    if mid:
        for i in range(n):
            p0, p1 = P[i], P[(i + 1) % n]
            L = float(np.hypot(*(p1 - p0)))
            if L < .6:
                continue
            fr = Fr(p0, (p1 - p0) / L)
            fr.box(A, "steel", 0, L, -.28, .05, zt - .05, zt + .04, "ftb" if near else "ft")
            A.poly("grey", [fr.p(L, -.26, z), fr.p(0, -.26, z), fr.p(0, -.26, zt), fr.p(L, -.26, zt)])
    c, th, a, b = _rect(P)
    ct, st = math.cos(th), math.sin(th)

    def W(u, v):
        return (c[0] + u * ct - v * st, c[1] + u * st + v * ct)

    def inside(q):
        x, y = q
        k = False
        for i in range(n):
            (x0, y0), (x1, y1) = P[i], P[(i + 1) % n]
            if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
                k = not k
        return k

    def put(u, v, w, dpt, h, cell, cap="membrane"):
        if not all(inside(W(u + su * (w / 2 + .3), v + sv * (dpt / 2 + .3))) for su in (-1, 1) for sv in (-1, 1)):
            return
        fr = Fr(W(u - w / 2, v - dpt / 2), (ct, st))
        fr.box(A, cell, 0, w, -dpt, 0, z, z + h, "flrk")
        fr.box(A, cap, -.1, w + .1, -dpt - .1, .1, z + h, z + h + .1, "flrtk")
    if block:
        m = max(1, int(2 * a // 18))
        for k in range(m):                                           # stair heads and vents
            u = -a + (k + .5) * 2 * a / m
            put(u, 0, 3.2, 2.6, 2.3, "plaster")
            if near:
                put(u + 4.5, b * .35, .6, .6, 1.1, "conc")
                put(u - 4.5, -b * .35, .6, .6, 1.1, "conc")
    elif mid:
        for k in range(int(np.clip(4 * a * b // 180, 1, 8))):
            u, v, t = r.uniform(-.75, .75) * a, r.uniform(-.65, .65) * b, r.random()
            if t < .4:
                put(u, v, 1.6, 1.1, .9, "vent", "steel")
            elif t < .75:
                put(u, v, 1.4, 1.4, .35, "conc", "w_off")
            else:
                put(u, v, .5, .5, 1.0, "steel", "steel")


# ---------------------------------------------------------------------------------------------- blocks of flats
def block_trim(A, fr, L, floor, top, near, mid, gable):
    if mid:
        fr.box(A, "conc", -.02, L + .02, 0, .18, top - .12, top + .28, "ftb" if near else "f")
    if near and gable and L > 5:
        for t in (.3, L - .3):
            fr.box(A, "steel", t - .06, t + .06, 0, .12, floor - .3, top, "flr")


# ---------------------------------------------------------------------------------------------- halls
def hall_wall(A, p0, d, L, floor, top, front, near, mid, r, clad, h):
    fr = Fr(p0, d)
    trim = {"det_clad_grey": "ral7016", "det_clad_blue": "white", "det_clad_red": "white"}.get(clad, "white")
    fr.box(A, trim, -.05, .22, 0, .05, floor + .8, top + .4, "fr")          # corner flashings
    fr.box(A, trim, L - .22, L + .05, 0, .05, floor + .8, top + .4, "fl")
    if mid:
        fr.box(A, trim, 0, L, 0, .08, top - .05, top + .42, "ftb" if near else "f")
        n = max(1, int(L // 16))
        for k in range(n + 1):
            t = float(np.clip(k * L / n, .5, L - .5))
            fr.box(A, "steel", t - .07, t + .07, 0, .14, floor - .3, top, "flr")
    if L < 8:
        return
    doors = []
    if front or (L > 30 and r.random() < .4):
        nd = int(np.clip(L // 20.0, 1, 5))
        dh = min(4.6, h - 3.0)
        c = str(r.choice(["r_blue", "r_grey", "r_red"], p=[.35, .5, .15]))
        dock = r.random() < .4
        for k in range(nd):
            t = (k + .5) * L / nd
            fr.q(A, c, t - 2.1, t + 2.1, floor - .05, floor + dh, .04)
            doors.append((t - 2.8, t + 2.8))
            if mid:
                for s in (-1, 1):
                    fr.box(A, trim, t + s * 2.2 - .12, t + s * 2.2 + .12, 0, .12, floor - .1, floor + dh + .15, "flr")
                fr.box(A, trim, t - 2.3, t + 2.3, 0, .14, floor + dh, floor + dh + .22, "ftb")
            if near:
                fr.box(A, "steel", t - 2.6, t + 2.6, 0, 1.5, floor + dh + .5, floor + dh + .6, "flrtb")
                for s in (-1, 1):
                    fr.box(A, "yellow", t + s * 2.55 - .09, t + s * 2.55 + .09, .5, .68, floor - .3, floor + 1.0, "flrtk")
                if dock:
                    fr.box(A, "dock", t - 2.0, t + 2.0, 0, .2, floor - .1, floor + .35, "ft")
        t = L * .5 / nd + 3.6
        if t < L - 1:
            fr.q(A, "d_steel", t - .5, t + .5, floor - .05, floor + 2.1, .05)
            if near:
                fr.box(A, "steel", t - .8, t + .8, 0, .9, floor + 2.3, floor + 2.38, "flrtb")
            doors.append((t - .9, t + .9))
    t, zb = 1.2, top - 2.5                                           # the high window strip
    while t + 3.0 <= L - 1.2:
        fr.q(A, "w_strip", t, t + 3.0, zb, zb + 1.25, .04)
        t += 3.2
    if L > 18 and h > 6.5:                                           # office windows at one end
        for k in range(int(min(6, L * .35 // 2.4))):
            t = L - 2.2 - 2.4 * k
            if not any(t + .8 > a and t - .8 < b for a, b in doors):
                fr.q(A, "w_off", t - .8, t + .8, floor + 1.0, floor + 2.5, .04, _lit(r, .3))
    if near and r.random() < .5:
        t = L * r.uniform(.2, .8)
        if not any(t + .8 > a and t - .8 < b for a, b in doors):
            fr.q(A, "louvre", t - .7, t + .7, floor + 3.0, floor + 4.2, .06)


def hall_roof(B, A, P, top, clad, near, mid, group):
    """a low gable over a rectangular hall, with skylight bands and ridge vents; False where the outline is no rectangle"""
    import detail_build as DB
    c, th, a, b = _rect(P)
    if DB.poly_area(P) < .93 * 4 * a * b or b > 22 or b < 3:
        return False
    ct, st = math.cos(th), math.sin(th)

    def W(u, v, z):
        return (c[0] + u * ct - v * st, c[1] + u * st + v * ct, z)
    rise = b * math.tan(math.radians(7.5))
    z0, o = top + .36, .25
    z1 = z0 + rise
    Ax, Bx, ze = a + o, b + o, z0 - o * rise / b
    for s in (1, -1):
        q = [W(-Ax, -s * Bx, ze), W(Ax, -s * Bx, ze), W(Ax, 0, z1), W(-Ax, 0, z1)]
        if s < 0:
            q = [q[1], q[0], q[3], q[2]]
        B.g.quad("det_roof_iron", *q, uv=((0, 0), (2 * Ax / 1.12, 0), (2 * Ax / 1.12, Bx / 1.12), (0, Bx / 1.12)), double=True)
        e = s * a
        B.g.tri(clad, W(e, -s * b, top), W(e, s * b, top), W(e, 0, z1), uv=((0, 0), (b / 2, 0), (b / 4, rise / 4)), group=group)
        if mid:
            m = max(1, int(2 * a // 9))
            f = lambda v: z1 - abs(v) * rise / b + .05                 # noqa: E731
            for k in range(m):                                       # skylight bands
                u = -a + (k + .5) * 2 * a / m
                v0, v1 = -s * b * .85, -s * b * .12
                q = [W(u - .6, v0, f(v0)), W(u + .6, v0, f(v0)), W(u + .6, v1, f(v1)), W(u - .6, v1, f(v1))]
                A.poly("w_off", q if s > 0 else [q[1], q[0], q[3], q[2]])
    if mid:
        m = int(np.clip(a // 5, 1, 8))
        for k in range(m):                                           # ridge ventilators
            u = -a + (k + .5) * 2 * a / m
            fr = Fr(W(u - .6, -.45, 0), (ct, st))
            fr.box(A, "vent", 0, 1.2, -.9, 0, z1 - .15, z1 + .6, "flrk")
            fr.box(A, "steel", -.12, 1.32, -1.02, .12, z1 + .6, z1 + .7, "flrt")
    return True


# ---------------------------------------------------------------------------------------------- churches
def church_wall(A, p0, d, L, floor, top, mid):
    fr = Fr(p0, d)
    n = int((L - 2.0) // 4.2)
    for k in range(n):
        t = (k + .5) * L / n
        fr.q(A, "w_church", t - .85, t + .85, floor + 2.3, floor + 6.1, .05)
        if mid:
            fr.box(A, "stone", t - .95, t + .95, 0, .18, floor + 2.18, floor + 2.3, "ft")
    if mid:
        for k in range(n + 1):                                        # pilasters
            t = float(np.clip(k * L / max(n, 1), .45, max(L - .45, .45)))
            if L < 16.0 and abs(t - L / 2) < 2.2:                     # (the door of the gable front stays free)
                continue
            fr.box(A, "white", t - .35, t + .35, 0, .28, floor + .5, top - .5, "flrt")
        fr.box(A, "white", -.1, L + .1, 0, .32, top - .55, top - .1, "ftb")
        fr.box(A, "stone", 0, L, 0, .12, floor + .5, floor + .68, "ft")


def church_tower(A, cx, cy, th, side, floor, h, r):
    """the tower's dress: pilasters, two cornices, bell openings, clocks, a baroque helm"""
    ct, st = math.cos(th), math.sin(th)
    s = side / 2

    def T(u, v, z):
        return (cx + u * ct - v * st, cy + u * st + v * ct, z)
    for k in range(4):
        c_, s_ = round(math.cos(k * math.pi / 2)), round(math.sin(k * math.pi / 2))      # this side's normal
        p0, p1 = T(c_ * s + s_ * s, s_ * s - c_ * s, 0), T(c_ * s - s_ * s, s_ * s + c_ * s, 0)
        fr = Fr(p0, ((p1[0] - p0[0]) / side, (p1[1] - p0[1]) / side))
        for t in (.3, side - .3):
            fr.box(A, "white", t - .3, t + .3, 0, .14, floor + .6, floor + h - .4, "flr")
        for z, e in ((floor + h * .52, .3), (floor + h - .5, .42)):
            fr.box(A, "white", -e, side + e, 0, e, z, z + .28, "ftb")
            fr.box(A, "white", -e * .5, side + e * .5, 0, e * .5, z - .25, z, "f")
        m = side / 2
        fr.q(A, "louvre", m - .65, m + .65, floor + h - 5.4, floor + h - 2.6, .05)
        fr.box(A, "stone", m - .75, m + .75, 0, .16, floor + h - 5.55, floor + h - 5.4, "ft")
        fr.q(A, "clock", m - .75, m + .75, floor + h - 2.35, floor + h - .85, .06)
        fr.q(A, "w_attic", m - .4, m + .4, floor + h * .36, floor + h * .36 + 1.5, .05)
        fr.q(A, "d_church", m - 1.0, m + 1.0, floor - .05, floor + 3.1, .06)
        fr.box(A, "stone", m - 1.25, m + 1.25, 0, 1.0, floor - .6, floor - .03)
    z, e = floor + h, s + .4                                          # the helm: rings of 8 points (square at the eaves)
    kind = int(r.integers(3))
    prof = [[(0, e), (.9, e * .86), (2.0, e * .9), (3.0, e * .72), (3.9, e * .36), (4.4, e * .3), (5.3, e * .42), (6.1, e * .3), (7.4, .06)],
            [(0, e), (1.1, e * .62), (2.4, e * .5), (9.5, .05)],
            [(0, e), (1.3, e * .8), (2.4, e * .45), (3.3, e * .4), (3.5, e * .48), (4.4, e * .38), (6.6, .06)]][kind]
    cell = ["copper", "slate", "copper"][kind] if r.random() < .75 else "slate"

    def ring(rad, zz, sq):
        out = []
        for k in range(8):
            a_ = (k - .5) * math.pi / 4
            f = rad / max(abs(math.cos(a_)), abs(math.sin(a_))) if sq else rad * 1.06
            out.append(T(f * math.cos(a_), f * math.sin(a_), zz))
        return out
    R = [ring(rd, z + zz, i == 0) for i, (zz, rd) in enumerate(prof)]
    for q0, q1 in zip(R[:-1], R[1:]):
        for k in range(8):
            j = (k + 1) % 8
            A.poly(cell, [q0[k], q0[j], q1[j], q1[k]])
    zt = z + prof[-1][0]
    A.both("gold", [T(-.05, 0, zt), T(.05, 0, zt), T(.05, 0, zt + 1.7), T(-.05, 0, zt + 1.7)])
    A.both("gold", [T(-.4, 0, zt + 1.1), T(.4, 0, zt + 1.1), T(.4, 0, zt + 1.2), T(-.4, 0, zt + 1.2)])
