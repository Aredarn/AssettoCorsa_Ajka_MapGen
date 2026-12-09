"""
fences.py - the street fences of the house-lined streets, plot by plot. (Before: each house got a random 7-14 m
stub from one of its corners, a random distance from a road that was not always its own - "very badly placed
everywhere".)

  Every family house is given to the street its front faces (the nearest one). Along each street side the houses
  are taken in order: the plot boundaries lie half way between neighbours (a plot is at most 30 m wide). The fence
  runs on ONE line along the street - behind the footpath in town, behind the verge in the villages; where a house
  stands on that line its wall is the frontage and the fence only fills the rest. The car gate (3.4 m) and the
  garden gate sit in the plot's free part; short side fences run back between the plots. Not on any road surface,
  not through a building, not in the town centres or in front of blocks of flats and shops.

  Styles (Hungarian villages, Street View): brick base and pillars with metal bars, plastered base with wooden
  boards, wire mesh on posts, a timber picket fence, a plastered wall, an open front garden. The bars, boards, mesh
  and pickets are cut-out textures (alpha), so the gardens show through.

  plot_fences(B, houses)   houses: [(P (n, 2), tags, levels)]
  make_textures(tex_dir), MATERIALS
All of it generated here; nothing copied.
"""
import math

import numpy as np

MATERIALS = ["det_fence_bars", "det_fence_boards", "det_fence_mesh", "det_fence_picket"]
SEG = 2.5                # m per fence segment (one texture repeat)
# name, weight, base material, base height, panel material, panel top, pillar material, pillar every n segments
STYLES = [
    ("brick_bars", 0.26, "det_red_brick", 0.55, "det_fence_bars", 1.55, "det_red_brick", 1),
    ("plaster_boards", 0.20, "det_wall_white", 0.45, "det_fence_boards", 1.45, "det_wall_white", 1),
    ("mesh", 0.24, "det_concrete", 0.12, "det_fence_mesh", 1.40, None, 0),
    ("picket", 0.12, None, 0.0, "det_fence_picket", 1.15, None, 0),
    ("wall", 0.08, "det_wall_white", 1.60, None, 0.0, "det_wall_white", 2),
    ("open", 0.10, None, 0.0, None, 0.0, None, 0),
]
HOUSE_KINDS = ("house", "residential", "yes", "detached", "semidetached_house", "farm", "bungalow", "terrace")


def _resample(P, step):
    P = np.asarray(P, float)
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    if L[-1] < 1e-6:
        return P[:1], np.zeros(1)
    s = np.arange(0, L[-1] + 1e-6, step)
    return np.c_[np.interp(s, L, P[:, 0]), np.interp(s, L, P[:, 1])], s


def _frame(P):
    d = np.gradient(P, axis=0)
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
    return d, np.c_[-d[:, 1], d[:, 0]]


def _in_poly(x, y, P):
    inside = False
    n = len(P)
    for i in range(n):
        x0, y0 = P[i]
        x1, y1 = P[(i + 1) % n]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            inside = not inside
    return inside


class _Grid:
    def __init__(self, polys, cell=40.0):
        self.cell, self.g, self.polys = cell, {}, polys
        for k, P in enumerate(polys):
            x0, y0 = np.floor(P.min(0) / cell).astype(int)
            x1, y1 = np.floor(P.max(0) / cell).astype(int)
            for i in range(x0, x1 + 1):
                for j in range(y0, y1 + 1):
                    self.g.setdefault((i, j), []).append(k)

    def inside(self, x, y, margin=0.0):
        for k in self.g.get((int(math.floor(x / self.cell)), int(math.floor(y / self.cell))), ()):
            P = self.polys[k]
            if (P.min(0) - margin <= (x, y)).all() and ((x, y) <= P.max(0) + margin).all():
                if _in_poly(x, y, P):
                    return True
                if margin > 0:
                    a, b = P, np.roll(P, -1, axis=0)
                    ab = b - a
                    t = np.clip(np.einsum("ij,ij->i", (x, y) - a, ab) / np.maximum(np.einsum("ij,ij->i", ab, ab), 1e-9), 0, 1)
                    if np.hypot(*(a + ab * t[:, None] - (x, y)).T).min() < margin:
                        return True
        return False


def plot_fences(B, houses, all_polys=()):
    """houses: [(P, tags, levels)] - the family houses; all_polys: every building outline (nothing goes through one)"""
    S = getattr(B, "S", None)
    rng = np.random.default_rng(97)
    streets = []                                   # (polyline, half width, town?)
    if S is not None:
        import streets as ST
        for w in S["ways"]:
            if w["cls"] in ("residential", "unclassified", "living_street", "tertiary", "secondary") and not w.get("touge") \
                    and not w.get("ring") and len(w["P"]) >= 2:
                streets.append((np.asarray(w["P"], float), w["w"] / 2, bool(w.get("town"))))
    # the loop road itself (the villages along it): in pieces of 300 m
    loop = np.c_[B.cx, B.cy]
    n = len(loop)
    for a in range(0, n, 150):
        idx = np.arange(a, min(a + 151, n + 1)) % n
        streets.append((loop[idx], float(np.median([B.hw_at(i) for i in idx[::10]])), False))
    if not streets:
        return 0
    # zero-length pieces (a street of one node, a loop piece of repeated points) cannot be framed
    streets = [st for st in streets if len(_resample(st[0], 2.0)[0]) >= 3]
    if not streets:
        return 0
    from mathutils import kdtree
    pts, own = [], []
    res = []
    for k, (P, half, town) in enumerate(streets):
        Q, s = _resample(P, 2.0)
        t, nrm = _frame(Q)
        res.append((Q, s, t, nrm))
        pts.append(Q)
        own.append(np.c_[np.full(len(Q), k), np.arange(len(Q))])
    pts, own = np.vstack(pts), np.vstack(own)
    kd = kdtree.KDTree(len(pts))
    for i, (x, y) in enumerate(pts):
        kd.insert((float(x), float(y), 0.0), i)
    kd.balance()
    centres = [tuple(c[:3]) for c in (B.c.get("city_centres") or ())]
    grid = _Grid([np.asarray(P, float) for P in all_polys] if all_polys else [np.asarray(h[0], float) for h in houses])
    # houses to their street and side
    sides = {}
    for P, tags, levels in houses:
        P = np.asarray(P, float)
        c = P.mean(0)
        if any(math.hypot(c[0] - cx, c[1] - cy) < cr for cx, cy, cr in centres):
            continue
        best = None
        for q in P:
            _, i, d = kd.find((float(q[0]), float(q[1]), 0.0))
            if best is None or d < best[0]:
                best = (d, i)
        d, i = best
        k, j = own[i]
        Q, s, t, nrm = res[k]
        half = streets[k][1]
        front = d - half                                   # from the carriageway's edge to the nearest wall
        if front < 0.8 or front > 28.0:
            continue
        sd = 1.0 if (c - Q[j]) @ nrm[j] > 0 else -1.0
        jj = np.argmin(np.hypot(Q[None, :, 0] - P[:, None, 0], Q[None, :, 1] - P[:, None, 1]), axis=1)
        s0, s1 = float(s[jj].min()), float(s[jj].max())
        sides.setdefault((k, sd), []).append((s0, s1, front, P))
    n_plot = 0
    walls = 0
    for (k, sd), hs in sides.items():
        Q, s, t, nrm = res[k]
        half, town = streets[k][1], streets[k][2]
        line = half + (2.9 if town else 2.0)
        hs.sort(key=lambda h: h[0])
        for m, (s0, s1, front, P) in enumerate(hs):
            lo = (hs[m - 1][1] + s0) / 2 if m > 0 and s0 - hs[m - 1][1] < 30.0 else s0 - min(8.0, 0.5 * (s1 - s0) + 4.0)
            hi = (s1 + hs[m + 1][0]) / 2 if m + 1 < len(hs) and hs[m + 1][0] - s1 < 30.0 else s1 + min(8.0, 0.5 * (s1 - s0) + 4.0)
            lo, hi = max(lo, s[0] + 4.0), min(hi, s[-1] - 4.0)
            if hi - lo < 4.0:
                continue
            st = STYLES[int(rng.choice(len(STYLES), p=[w for _, w, *_ in STYLES]))]
            if st[0] == "open":
                continue
            on_line = front + half < line + 1.0              # the house stands on the street line: its wall is the frontage
            off = min(line, front + half - 0.15) if on_line else line
            skip = (s0 - 0.3, s1 + 0.3) if on_line else None
            # the gates: in the larger free part of the frontage
            gaps = [(lo, s0 - 0.4), (s1 + 0.4, hi)]
            g0, g1 = max(gaps, key=lambda g: g[1] - g[0])
            gate = None
            if g1 - g0 > 4.2:
                gc = (g0 + g1) / 2
                gate = (gc - 1.7, gc + 1.7, gc + 1.9, gc + 2.9)       # car gate, garden gate beside it
            _run(B, Q, s, t, nrm, sd, off, lo, hi, st, skip, gate, grid, k)
            # side fences back from the frontage at the plot's ends (wire mesh, 7 m)
            for sb in (lo, hi):
                _side(B, Q, s, t, nrm, sd, off, sb, grid)
            n_plot += 1
    B.notes["plot_fences"] = n_plot
    return n_plot


def _at(Q, s, t, nrm, sv):
    i = int(np.clip(np.searchsorted(s, sv), 1, len(s) - 1))
    f = (sv - s[i - 1]) / max(s[i] - s[i - 1], 1e-9)
    p = Q[i - 1] * (1 - f) + Q[i] * f
    tt = t[i - 1] * (1 - f) + t[i] * f
    nn = nrm[i - 1] * (1 - f) + nrm[i] * f
    return p, tt / max(np.linalg.norm(tt), 1e-9), nn / max(np.linalg.norm(nn), 1e-9)


def _clear(B, x, y, grid, k_street):
    """not on a road surface (the network, the loop), not in a building"""
    S = getattr(B, "S", None)
    if S is not None and S.get("net") is not None:
        import roadnet as NET
        if NET.field_at(S, np.array([[x, y]]))[0] < 0.8:
            return False
    i, d = B.nearest(x, y)
    if d < B.hw_at(i) + 0.8:
        return False
    return not grid.inside(x, y, margin=0.25)


def _run(B, Q, s, t, nrm, sd, off, lo, hi, st, skip, gate, grid, k):
    name, _, base_mat, base_h, panel_mat, top, pil_mat, pil_every = st
    g = B.g
    ns = max(1, int(math.ceil((hi - lo) / SEG)))
    edges = np.linspace(lo, hi, ns + 1)
    pts = []
    for sv in edges:
        p, tt, nn = _at(Q, s, t, nrm, sv)
        q = p + nn * sd * off
        pts.append((q, tt, B.ground(float(q[0]), float(q[1]))))
    for i in range(ns):
        (a, ta, za), (b, tb, zb) = pts[i], pts[i + 1]
        mid_s = (edges[i] + edges[i + 1]) / 2
        if skip and skip[0] < mid_s < skip[1]:
            continue
        mid = (a + b) / 2
        if not (_clear(B, float(mid[0]), float(mid[1]), grid, k) and _clear(B, float(a[0]), float(a[1]), grid, k)
                and _clear(B, float(b[0]), float(b[1]), grid, k)):
            continue
        z0 = min(za, zb)
        Lseg = float(np.hypot(*(b - a)))
        in_gate = gate and (gate[0] - 0.05 < mid_s < gate[1] + 0.05 or gate[2] - 0.05 < mid_s < gate[3] + 0.05)
        if in_gate:
            # the gates: a metal sheet between pillars, 1.5 m high, set on the ground
            g.quad("det_metal", (a[0], a[1], z0 + 0.06), (b[0], b[1], z0 + 0.06), (b[0], b[1], z0 + 1.5), (a[0], a[1], z0 + 1.5),
                   uv=((0, 0), (Lseg / 2.0, 0), (Lseg / 2.0, 0.75), (0, 0.75)), double=True)
            continue
        if base_mat:
            hb = base_h if top or name == "wall" else base_h
            nrm2 = np.array([-(b - a)[1], (b - a)[0]]) / max(Lseg, 1e-9) * 0.11
            a1, b1, a2, b2 = a + nrm2, b + nrm2, a - nrm2, b - nrm2
            for (p0, p1) in ((a1, b1), (b2, a2)):
                g.quad(base_mat, (p0[0], p0[1], z0 - 0.25), (p1[0], p1[1], z0 - 0.25), (p1[0], p1[1], z0 + hb), (p0[0], p0[1], z0 + hb),
                       uv=((0, 0), (Lseg / 2.7, 0), (Lseg / 2.7, (hb + 0.25) / 2.7), (0, (hb + 0.25) / 2.7)))
            g.quad(base_mat if name != "wall" else "det_roof_clay", (a1[0], a1[1], z0 + hb), (b1[0], b1[1], z0 + hb),
                   (b2[0], b2[1], z0 + hb), (a2[0], a2[1], z0 + hb), uv=((0, 0), (Lseg / 2.7, 0), (Lseg / 2.7, 0.1), (0, 0.1)), double=True)
        if panel_mat:
            zb_ = z0 + (base_h if base_mat else 0.0)
            g.quad(panel_mat, (a[0], a[1], zb_), (b[0], b[1], zb_), (b[0], b[1], z0 + top), (a[0], a[1], z0 + top),
                   uv=((0, 0), (Lseg / SEG, 0), (Lseg / SEG, 1), (0, 1)), double=True)
        if pil_mat and pil_every and i % pil_every == 0:
            yaw = math.atan2(ta[1], ta[0])
            g.box(pil_mat, (a[0], a[1], z0 - 0.25), (0.36, 0.36, max(top, base_h) + 0.35), yaw=yaw, tile=1.0)
    if gate:                                                   # the gate pillars
        for sv in (gate[0], gate[1], gate[3]):
            p, tt, nn = _at(Q, s, t, nrm, sv)
            q = p + nn * sd * off
            if _clear(B, float(q[0]), float(q[1]), grid, k):
                zq = B.ground(float(q[0]), float(q[1]))
                g.box(pil_mat or "det_metal", (q[0], q[1], zq - 0.25), (0.3 if pil_mat else 0.08, 0.3 if pil_mat else 0.08, 1.85),
                      yaw=math.atan2(tt[1], tt[0]), tile=1.0)


def _side(B, Q, s, t, nrm, sd, off, sb, grid):
    p, tt, nn = _at(Q, s, t, nrm, sb)
    a = p + nn * sd * off
    for k in range(3):
        q0 = a + nn * sd * (k * 2.4)
        q1 = a + nn * sd * ((k + 1) * 2.4)
        mid = (q0 + q1) / 2
        if not _clear(B, float(mid[0]), float(mid[1]), grid, -1):
            return
        z0 = B.ground(float(q0[0]), float(q0[1]))
        z1 = B.ground(float(q1[0]), float(q1[1]))
        B.g.quad("det_fence_mesh", (q0[0], q0[1], z0 + 0.05), (q1[0], q1[1], z1 + 0.05), (q1[0], q1[1], z1 + 1.35),
                 (q0[0], q0[1], z0 + 1.35), uv=((0, 0), (0.96, 0), (0.96, 1), (0, 1)), double=True)


# ------------------------------------------------------------------ textures (RGBA: cut-out)
def make_textures(tex_dir):
    import os
    from PIL import Image, ImageDraw
    rng = np.random.default_rng(55)
    W, H = 512, 256
    # metal bars: two rails, vertical bars every ~11 cm, a post at the left edge
    for name, col in (("bars", (46, 52, 50)),):
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rectangle((0, 14, W, 26), fill=col + (255,))
        d.rectangle((0, H - 28, W, H - 16), fill=col + (255,))
        for x in range(12, W, 23):
            d.rectangle((x, 6, x + 5, H - 6), fill=col + (255,))
            d.polygon([(x - 2, 8), (x + 7, 8), (x + 2, 0)], fill=col + (255,))
        d.rectangle((0, 0, 9, H), fill=(60, 60, 60, 255))
        im.save(os.path.join(tex_dir, "det_fence_%s_diff.png" % name))
    # wooden boards (horizontal, small gaps)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    y = 4
    while y < H - 6:
        h = 30
        base = np.array([132, 96, 62]) * (0.85 + 0.25 * rng.random())
        d.rectangle((0, y, W, y + h), fill=tuple(int(v) for v in base) + (255,))
        for _ in range(18):
            gx = int(rng.integers(0, W))
            d.line((gx, y + 2, gx + int(rng.integers(20, 90)), y + int(rng.integers(3, h - 3))), fill=tuple(int(v * 0.8) for v in base) + (255,), width=1)
        y += h + 6
    d.rectangle((W // 2 - 6, 0, W // 2 + 6, H), fill=(110, 80, 52, 255))
    im.save(os.path.join(tex_dir, "det_fence_boards_diff.png"))
    # wire mesh (diamonds), a top wire, a post at the left edge
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    col = (82, 104, 86, 255)
    for x in range(-H, W + H, 18):
        d.line((x, 0, x + H, H), fill=col, width=2)
        d.line((x, H, x + H, 0), fill=col, width=2)
    d.rectangle((0, 2, W, 6), fill=(70, 70, 70, 255))
    d.rectangle((0, 0, 10, H), fill=(78, 80, 82, 255))
    im.save(os.path.join(tex_dir, "det_fence_mesh_diff.png"))
    # pickets: white-painted or brown slats with pointed tops, two rails
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pc = (226, 224, 214, 255) if rng.random() < 0.5 else (124, 88, 58, 255)
    d.rectangle((0, 60, W, 74), fill=pc)
    d.rectangle((0, H - 60, W, H - 46), fill=pc)
    for x in range(6, W, 42):
        d.polygon([(x, H), (x, 22), (x + 13, 4), (x + 26, 22), (x + 26, H)], fill=pc)
    im.save(os.path.join(tex_dir, "det_fence_picket_diff.png"))
