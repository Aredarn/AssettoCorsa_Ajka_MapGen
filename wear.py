"""
wear.py - the back roads look and feel like back roads (Ajka's side streets, the village lanes, the forest road to the
Sarcsi-kut): an older, patched and cracked asphalt; potholes - real dips in the surface, 3-7 cm deep, the wheel feels
them - with their broken edges and wet grit drawn over them; long shallow undulations of a centimetre or so; repair
patches. The main roads keep their even, newer surface.
  potholes(S, L)          where (before the network is triangulated: their points go into the mesh)
  inner_points(S, ...)    those points for one tile
  apply(S, A)             the dips and the undulations on the settled surface heights
  decals(B, S)            pothole and patch decals
  make_textures(tex_dir)  det_street_old, det_pothole, det_patch
All of it generated here; nothing copied.
"""
import math

import numpy as np

BACK = ("residential", "unclassified", "living_street", "service")
UND_AMP = 0.011          # m, the undulations
SEED = 31


def is_back(w):
    if w.get("ring") or w["cls"] == "cycleway" or w.get("gravel"):
        return False                            # (gravel tracks: no asphalt patches or potholes)
    if w.get("touge"):
        return w["w"] < 4.7                     # the narrow forestry road; the Csinger roads stay even
    import paint_plan as PP                     # v103: the unpainted numbered roads too, and what OSM calls rough; new asphalt stays new
    if PP.on() and w["cls"] not in ("service", "living_street"):
        return PP.worn(w)
    return w["cls"] in BACK


def potholes(S, L, log=print):
    """S["potholes"]: (n, 4) x, y, radius, depth"""
    import streets as ST
    ST.tables(S)
    rng = np.random.default_rng(SEED)
    ways = S["ways"]
    out = []
    from mathutils import kdtree
    kd = kdtree.KDTree(len(S["sx"]))
    for j, (a, b) in enumerate(zip(S["sx"], S["sy"])):
        kd.insert((float(a), float(b), 0.0), j)
    kd.balance()
    for n, w in enumerate(ways):
        if not is_back(w) or len(w["P"]) < 3:
            continue
        P = w["P"]
        Lw = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        if Lw[-1] < 30.0:
            continue
        gap = 55.0 if w["cls"] == "service" else 120.0 if w.get("touge") else 75.0
        if w["cls"] not in BACK:
            gap = 220.0                         # (v103: a numbered back road: few potholes)
        s = rng.exponential(gap) + 12.0
        half = w["w"] / 2
        while s < Lw[-1] - 12.0:
            c = np.array([np.interp(s, Lw, P[:, 0]), np.interp(s, Lw, P[:, 1])])
            k = int(np.clip(np.searchsorted(Lw, s), 1, len(P) - 1))
            t = P[k] - P[k - 1]
            t /= max(float(np.hypot(*t)), 1e-9)
            nrm = np.array([-t[1], t[0]])
            lat = rng.choice([-1.0, 1.0]) * rng.uniform(0.15, 0.85) * max(0.2, half - 0.95)
            q = c + nrm * lat
            r = float(rng.uniform(0.3, 0.6))
            ok = True
            for _, j, d in kd.find_range((float(q[0]), float(q[1]), 0.0), 10.0):
                if int(S["swid"][j]) != n and d < float(S["shw"][j]) + 6.0:
                    ok = False                         # not in a junction
                    break
            if ok and L is not None and L["near"](q[None])[1][0] < 3.8 + 15.0:
                ok = False
            if ok:
                out.append((q[0], q[1], r, float(rng.uniform(0.035, 0.07))))
                # now and then a second one close by
                if rng.random() < 0.3:
                    q2 = q + t * rng.uniform(1.2, 3.0) + nrm * rng.uniform(-0.6, 0.6)
                    out.append((q2[0], q2[1], float(rng.uniform(0.2, 0.4)), float(rng.uniform(0.025, 0.05))))
            s += rng.exponential(gap) + 8.0
    S["potholes"] = np.array(out, float).reshape(-1, 4)
    log("back roads: %d potholes" % len(out))
    return S["potholes"]


def inner_points(S, x0, y0, x1, y1):
    """mesh points of the potholes in this box: centre, two rings and the rim"""
    H = S.get("potholes")
    if H is None or not len(H):
        return np.zeros((0, 2)), np.zeros((0, 2))
    m = (H[:, 0] > x0 + 1.5) & (H[:, 0] < x1 - 1.5) & (H[:, 1] > y0 + 1.5) & (H[:, 1] < y1 - 1.5)
    if not m.any():
        return np.zeros((0, 2)), np.zeros((0, 2))
    out = []
    for x, y, r, _ in H[m]:
        out.append([(x, y)])
        for f, k in ((0.55, 7), (1.0, 10), (1.45, 12)):
            a = np.linspace(0, 2 * math.pi, k, endpoint=False) + f
            out.append(np.c_[x + np.cos(a) * r * f, y + np.sin(a) * r * f])
    return np.vstack(out), H[m, :2]


def apply(S, V, A, owner_back, main_dist, loop_dist):
    """the dips and the undulations on the settled heights A (per vertex V)"""
    from mathutils import kdtree
    A = A.copy()
    H = S.get("potholes")
    n_p = 0
    if H is not None and len(H):
        kv = kdtree.KDTree(len(V))
        for i, (a, b) in enumerate(V):
            kv.insert((float(a), float(b), 0.0), i)
        kv.balance()
        for x, y, r, dep in H:
            for _, i, d in kv.find_range((float(x), float(y), 0.0), r * 1.5):
                if d < r:
                    A[i] -= dep * (1.0 - (d / r) ** 2) ** 0.8
                else:
                    A[i] += 0.004 * (1.0 - (d - r) / (0.5 * r))       # the broken edge stands a little
                n_p += 1
    x, y = V[:, 0], V[:, 1]
    und = (np.sin(x / 1.9 + 0.7 * np.sin(y / 5.3)) * np.sin(y / 2.3 + 1.3) * 0.6 +
           np.sin((x + y) / 1.4 + 0.4) * 0.4) * UND_AMP
    t = np.clip((main_dist - 0.5) / 6.0, 0, 1)
    t = t * t * (3 - 2 * t)
    tl = np.clip((loop_dist - 3.0) / 10.0, 0, 1)
    A += und * owner_back * t * tl
    return A, n_p


def decals(B, S):
    """pothole decals (following the dips) and repair patches"""
    import roadnet as NET
    rng = np.random.default_rng(SEED + 1)
    g = B.g
    H = S.get("potholes")
    n = 0
    if H is not None and len(H):
        for x, y, r, _ in H:
            k = 14
            a = np.linspace(0, 2 * math.pi, k, endpoint=False)
            rr = r * (1.25 + 0.18 * np.sin(a * 2 + rng.uniform(0, 6)) + 0.1 * np.sin(a * 3 + rng.uniform(0, 6)))
            ring = np.c_[x + np.cos(a) * rr, y + np.sin(a) * rr]
            mid = np.c_[x + np.cos(a) * rr * 0.55, y + np.sin(a) * rr * 0.55]
            P = np.vstack([[x, y], mid, ring])
            z = NET.height(B, S, P) + 0.005
            V = np.c_[P, z]
            rot = rng.uniform(0, 2 * math.pi)
            U = 0.5 + 0.5 * np.c_[np.cos(np.arctan2(P[:, 1] - y, P[:, 0] - x) + rot), np.sin(np.arctan2(P[:, 1] - y, P[:, 0] - x) + rot)] * \
                (np.hypot(P[:, 0] - x, P[:, 1] - y) / np.max(rr))[:, None]
            F = [(0, 1 + i, 1 + (i + 1) % k) for i in range(k)]
            F += [(1 + i, 1 + k + i, 1 + k + (i + 1) % k) for i in range(k)] + [(1 + i, 1 + k + (i + 1) % k, 1 + (i + 1) % k) for i in range(k)]
            g.add("det_pothole", V, F, U, "vis")
            n += 1
    m = 0
    for w in S["ways"]:
        if not is_back(w) or len(w["P"]) < 3:
            continue
        P = w["P"]
        Lw = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        s = rng.uniform(5, 40)
        while s < Lw[-1] - 6.0:
            k = int(np.clip(np.searchsorted(Lw, s), 1, len(P) - 1))
            t = P[k] - P[k - 1]
            t /= max(float(np.hypot(*t)), 1e-9)
            nn = np.array([-t[1], t[0]])
            c = np.array([np.interp(s, Lw, P[:, 0]), np.interp(s, Lw, P[:, 1])]) + nn * rng.uniform(-1, 1) * max(0.0, w["w"] / 2 - 1.3)
            la, lb = rng.uniform(0.8, 3.2), rng.uniform(0.6, min(1.8, w["w"] / 2))
            us, vs = np.linspace(-la / 2, la / 2, max(2, int(la / 0.5) + 1)), np.linspace(-lb / 2, lb / 2, max(2, int(lb / 0.5) + 1))
            Q = np.array([c + t * u + nn * v for u in us for v in vs])
            if (NET.field_at(S, Q) < -0.25).all():
                z = NET.height(B, S, Q) + 0.003
                V = np.c_[Q, z]
                nv = len(vs)
                F = []
                for i in range(len(us) - 1):
                    for j in range(nv - 1):
                        a0 = i * nv + j
                        F += [(a0, a0 + nv, a0 + nv + 1), (a0, a0 + nv + 1, a0 + 1)]
                F = np.array(F)
                d = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])[:, 2] < 0
                F[d] = F[d][:, [0, 2, 1]]
                g.add("det_patch", V, F, Q / 2.0, "vis")
                m += 1
            s += rng.exponential(34.0) + 6.0
    B.notes["potholes"] = n
    B.notes["road_patches"] = m


def make_textures(tex_dir):
    import os
    from PIL import Image, ImageDraw, ImageFilter
    rng = np.random.default_rng(SEED + 2)
    src = os.path.join(tex_dir, "det_street_diff.png")
    if os.path.exists(src):
        A = np.asarray(Image.open(src).convert("RGB"), np.float32)
        N = A.shape[0]
        # older: paler, greyer, the aggregate showing; cracks (sealed, darker) and a few older patches
        lum = A.mean(-1, keepdims=True)
        A = A * 0.55 + lum * 0.45 + 13.0
        im = Image.fromarray(np.clip(A, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(im)
        for _ in range(60):                               # cracks: wandering lines, tileable (drawn 3x3)
            x, y = rng.uniform(0, N), rng.uniform(0, N)
            ang = rng.uniform(0, 2 * math.pi)
            pts = [(x, y)]
            for _ in range(int(rng.integers(6, 26))):
                ang += rng.normal(0, 0.45)
                x, y = x + math.cos(ang) * 18, y + math.sin(ang) * 18
                pts.append((x, y))
            wdt = int(rng.integers(2, 5))
            col = (int(rng.integers(36, 50)),) * 3
            for ox in (-N, 0, N):
                for oy in (-N, 0, N):
                    d.line([(p[0] + ox, p[1] + oy) for p in pts], fill=col, width=wdt, joint="curve")
        for _ in range(2):                                # sealed joints (bitumen, wavy)
            x = rng.uniform(0, N)
            pts = [(x + 14 * math.sin(v / 90.0 + rng.uniform(0, 6)), v) for v in np.linspace(0, N, 40)]
            for ox in (-N, 0, N):
                d.line([(p[0] + ox, p[1]) for p in pts], fill=(44, 43, 45), width=int(rng.integers(5, 9)), joint="curve")
        im = im.filter(ImageFilter.GaussianBlur(0.7))
        A = np.asarray(im, np.float32)                     # worn patches: the surface paler where the binder has gone
        lo = np.asarray(Image.fromarray((rng.random((8, 8)) * 255).astype(np.uint8)).resize((N, N), Image.BICUBIC), np.float32) / 255.0
        A = A + (lo[..., None] - 0.5) * 16.0
        im = Image.fromarray(np.clip(A, 0, 255).astype(np.uint8))
        im.save(os.path.join(tex_dir, "det_street_old_diff.png"))
    # pothole: dark wet grit, broken asphalt rim, alpha outside
    M = 256
    yy, xx = np.mgrid[0:M, 0:M] / (M - 1) * 2 - 1
    r = np.hypot(xx, yy)
    noise = np.asarray(Image.fromarray((rng.random((32, 32)) * 255).astype(np.uint8)).resize((M, M), Image.BICUBIC), np.float32) / 255.0
    edge = 0.78 + 0.16 * (noise - 0.5)
    c = np.zeros((M, M, 4), np.float32)
    grit = 34 + 26 * rng.random((M, M))
    c[..., 0] = grit * 0.95
    c[..., 1] = grit * 0.92
    c[..., 2] = grit * 0.88
    rim = (r > edge - 0.12) & (r < edge)
    c[rim, :3] = (78 + 20 * rng.random((rim.sum(), 1))) * np.array([1.0, 0.98, 0.95])
    c[..., 3] = np.where(r < edge, 255, 0)
    Image.fromarray(c.astype(np.uint8)).save(os.path.join(tex_dir, "det_pothole_diff.png"))
    # repair patch: the same asphalt, newer - darker and blacker, the aggregate less bare (2 m tile)
    if os.path.exists(src):
        B_ = np.asarray(Image.open(src).convert("RGB").crop((0, 0, 512, 512)), np.float32)
        lumb = B_.mean(-1, keepdims=True)
        P = (B_ * 0.5 + lumb * 0.5) * 0.72 + 2.0
    else:
        P = np.full((512, 512, 3), (44, 43, 45), np.float32) + rng.normal(0, 5, (512, 512, 1))
    Image.fromarray(np.clip(P, 0, 255).astype(np.uint8)).save(os.path.join(tex_dir, "det_patch_diff.png"))
