"""builds landmarks_v100 without Blender on the LiDAR ground and draws it (z-buffer, back faces left out like the game) -> cache_v100/crops/lm_<name>.jpg"""
import sys, json, math
sys.path[:0] = [".", "vendor"]
import numpy as np
from PIL import Image
from pyproj import Transformer
Image.MAX_IMAGE_PIXELS = None
import detail_build as DB, landmarks_v100 as L
F = Transformer.from_crs(4326, 32633, always_xy=True); E_ = Transformer.from_crs(32633, 23700, always_xy=True)
D = "cache_ajka/lechner/Veszprem_DTM_25m_opendata_V1"; Z = np.array(Image.open(D + ".tif"), float); a, _, _, e, x0, y0 = [float(v) for v in open(D + ".tfw").read().split()]


def ground(x, y):
    X, Y = E_.transform(x + 689700, y + 5220500); c, r = (X - x0) / a, (Y - y0) / e; i, j = int(r), int(c); v, u = r - i, c - j
    return float((Z[i, j] * (1 - u) + Z[i, j + 1] * u) * (1 - v) + (Z[i + 1, j] * (1 - u) + Z[i + 1, j + 1] * u) * v) - 145


def tl(lo, la):
    x, y = F.transform(lo, la); return np.asarray(x) - 689700, np.asarray(y) - 5220500


class B_:
    hw = 3.5

    def __init__(s): s.g = DB.Geo(); s.c = dict(base=145.0); s.notes = {}; s.S = None

    def ground(s, x, y): return ground(float(x), float(y))


COL = dict(det_wall_white=(236, 232, 220), det_stone=(196, 186, 166), det_window=(60, 70, 84), det_roof_c0=(178, 84, 56), det_roof_iron=(84, 92, 100), det_concrete=(190, 188, 180),
           det_metal=(60, 64, 66), det_soffit=(200, 190, 170), det_door=(90, 60, 40), det_asphalt=(90, 92, 95), g=(120, 140, 90))


def draw(B, name, eye, tgt, fov=50):
    W, H = 900, 600; eye, tgt = np.array(eye, float), np.array(tgt, float); f = tgt - eye; f /= np.linalg.norm(f); r = np.cross(f, (0, 0, 1)); r /= np.linalg.norm(r); u = np.cross(r, f); k = W / 2 / math.tan(math.radians(fov / 2))
    T = []
    for (m, gr), b in B.g.buf.items():
        V, Fc = np.vstack(b[0]), np.vstack(b[1]); T += [(m, V[t]) for t in Fc]
    im = np.zeros((H, W, 3)); im[:] = (170, 200, 225); zb = np.full((H, W), 1e9); sun = np.array([-.35, -.6, .72])
    for m, P in T:
        q = P - eye; x, y, d = q @ r, q @ u, q @ f
        if d.min() < .5: continue
        sx, sy = W / 2 + k * x / d, H / 2 - k * y / d; n = np.cross(P[1] - P[0], P[2] - P[0]); ln = np.linalg.norm(n)
        if ln < 1e-9: continue
        n /= ln
        if n @ (P[0] - eye) > 0: continue
        i0, i1, j0, j1 = max(0, int(sx.min())), min(W - 1, int(sx.max()) + 1), max(0, int(sy.min())), min(H - 1, int(sy.max()) + 1)
        if i0 > i1 or j0 > j1: continue
        X, Y = np.meshgrid(np.arange(i0, i1 + 1), np.arange(j0, j1 + 1)); de = (sy[1] - sy[2]) * (sx[0] - sx[2]) + (sx[2] - sx[1]) * (sy[0] - sy[2])
        if abs(de) < 1e-9: continue
        a_ = ((sy[1] - sy[2]) * (X - sx[2]) + (sx[2] - sx[1]) * (Y - sy[2])) / de; b_ = ((sy[2] - sy[0]) * (X - sx[2]) + (sx[0] - sx[2]) * (Y - sy[2])) / de; c_ = 1 - a_ - b_
        iz = a_ / d[0] + b_ / d[1] + c_ / d[2]; ok = (a_ >= 0) & (b_ >= 0) & (c_ >= 0) & (iz > 0); dd = np.where(ok, 1 / np.where(iz > 0, iz, 1), 1e9)
        s = zb[j0:j1 + 1, i0:i1 + 1]; w = dd < s; s[w] = dd[w]; im[j0:j1 + 1, i0:i1 + 1][w] = np.array(COL.get(m, (255, 0, 255))) * (.55 + .45 * max(0, n @ sun))
    Image.fromarray(im.clip(0, 255).astype("u1")).save("cache_v100/crops/lm_%s.jpg" % name, quality=90); print(name, "triangles", len(T))


def terrain(B, c, R, st=8.):
    xs, ys = np.arange(c[0] - R, c[0] + R, st), np.arange(c[1] - R, c[1] + R, st); G = [[ground(x, y) for x in xs] for y in ys]
    for j in range(len(ys) - 1):
        for i in range(len(xs) - 1): B.g.quad("g", (xs[i], ys[j], G[j][i]), (xs[i + 1], ys[j], G[j][i + 1]), (xs[i + 1], ys[j + 1], G[j + 1][i + 1]), (xs[i], ys[j + 1], G[j + 1][i]))


D_ = {r: json.load(open("cache_%s/osm_area.json" % r, encoding="utf8"))["elements"] for r in ("papa", "veszprem")}


def poly(r, i):
    g = next(e for e in D_[r] if e["id"] == i and e["type"] == "way")["geometry"]; return np.c_[tl([p["lon"] for p in g], [p["lat"] for p in g])]


B = B_(); L.build_building(B, 299825120, poly("papa", 299825120), {}); print({"/".join(k): b[3] for k, b in B.g.buf.items()}); terrain(B, (-3513, 24575), 150); z = ground(-3470, 24470)
draw(B, "papa", (-3458, 24462, z + 12), (-3512, 24580, z + 5)); draw(B, "papa_back", (-3600, 24680, z + 25), (-3512, 24580, z + 5))
B = B_()
for i in (193757809, 193761608, 193769395): L.build_building(B, i, poly("veszprem", i), {})
d1, d2 = [dict(P=poly("veszprem", i), w=9.5, ids=[i]) for i in (31024222, 31024223)]; zr = max(ground(*d1["P"][0]), ground(*d2["P"][-1])) + 145.3
print("ground under the viaduct's line:", [round(ground(*(d["P"][0] + (d["P"][-1] - d["P"][0]) * t))) + 145 for d in (d1, d2) for t in np.linspace(0, 1, 7)], "deck", round(zr, 1))
for d in (d1, d2): d["z"] = np.full(len(d["P"]), zr)
ST_ = [np.array([np.interp(np.arange(0, q[-1], 2.), q, P[:, k]) for k in (0, 1)]).T for P in [poly("veszprem", i) for i in (218598337, 152713223)] for q in [np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]]]; ST_ = np.vstack(ST_)
B.S = dict(decks=[d1, d2], sx=ST_[:, 0], sy=ST_[:, 1], shw=np.full(len(ST_), 2.6)); L.build(B, D_["veszprem"], tl); print(B.notes, {"/".join(k): b[3] for k, b in B.g.buf.items()})
for d in (d1, d2):
    A, C = d["P"][0], d["P"][-1]; t = (C - A) / np.hypot(*(C - A)); n = np.array([-t[1], t[0]]) * 5; zz = zr - 145
    for o in (1, -1): B.g.quad("det_asphalt", *[(q[0], q[1], zz + h) for q, h in ((A + n * o, -1.15), (C + n * o, -1.15), (C + n * o, .1), (A + n * o, .1))], double=True)
    B.g.quad("det_asphalt", *[(q[0], q[1], zz) for q in (A + n, A - n, C - n, C + n)], double=True)
terrain(B, (30450, -560), 480, 12.)
draw(B, "cathedral", (30545, -520, ground(30570, -520) + 22), (30592, -455, ground(30592, -455) + 14), 60); draw(B, "castle", (30880, -800, ground(30880, -800) + 30), (30690, -580, ground(30690, -580) + 8), 55)
draw(B, "tower", (30850, -760, ground(30799, -702) + 6), (30799, -702, ground(30799, -702) + 24), 60); draw(B, "viaduct", (29985, -530, ground(29985, -530) + 6), (30090, -465, zr - 160), 70); draw(B, "viaduct_e", (30190, -420, zr - 140), (30080, -450, zr - 155), 75)
im = Image.new("RGB", (1350, 1200))
for k, n in enumerate(("papa", "papa_back", "cathedral", "castle", "tower", "viaduct")): im.paste(Image.open("cache_v100/crops/lm_%s.jpg" % n).resize((675, 400)), (675 * (k % 2), 400 * (k // 2)))
im.save("cache_v100/crops/lm_all.jpg", quality=90)
