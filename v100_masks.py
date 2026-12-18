"""v100_masks.py - the ground each v100 region will have, before any build: open_region() of build_track.py on the new corridors, plus the band round the loop,
minus the regions built before it, plus its v99 ground. -> cache_v100/ground_<region>.npz (form of bridges/v99/fpgen.py: mask, z = LiDAR DTM minus the base). First tests itself on v99's papa."""
import json, math, os, re, sys, types
import numpy as np
from PIL import Image
H = os.path.dirname(os.path.abspath(__file__)); os.chdir(H); sys.path[:0] = [H, H + "/vendor"]; Image.MAX_IMAGE_PIXELS = None
from pyproj import Transformer
src = open("build_track.py", encoding="utf-8").read()
code = "\n".join(re.search(r"^def %s\(.*?(?=^def |^class |^# ---)" % f, src, re.S | re.M).group(0) for f in ("_grow", "open_region"))
TM = Transformer.from_crs(4326, 32633, always_xy=True); OX, OY = 689700., 5220500.
D = "cache_ajka/lechner/Veszprem_DTM_25m_opendata_V1"; Z = np.array(Image.open(D + ".tif"), float); a_, _, _, e_, ex, ey = [float(v) for v in open(D + ".tfw").read().split()]; TE = Transformer.from_crs(32633, 23700, always_xy=True)
class OA:                                                        # no download, no cache is written
    extend = staticmethod(lambda *a, **k: False); write_caches = staticmethod(lambda *a, **k: None)
def region(name, areas, forest=()):
    T = types.SimpleNamespace(T=dict(forest_roads=forest)); C = "cache_" + name
    g = dict(os=os, math=math, np=np, CACHE_DIR=C, TC=T, TOWN_CENTRES=[], load_json=lambda p: json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None)
    sys.modules["osm_api"] = OA; exec(code, g); R = np.array(json.load(open(C + "/route.json")))[:, :2]
    return g["open_region"](areas, R, TM, OX, OY, log=lambda *a: print("  ", *a)), np.c_[TM.transform(R[:, 0], R[:, 1])] - [OX, OY]
def band(P, rad, x0, y0, W, HH, c=20.):
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; q = np.arange(0, s[-1], 10.); Q = np.c_[np.interp(q, s, P[:, 0]), np.interp(q, s, P[:, 1])]; m = np.zeros((HH, W), bool); n = int(rad // c)
    k = np.array([(i, j) for i in range(-n, n + 1) for j in range(-n, n + 1) if i * i + j * j <= (rad / c) ** 2]); u = np.unique(np.floor((Q - [x0, y0]) / c).astype(int), axis=0)
    for dx, dy in k:
        a, b = u[:, 0] + dx, u[:, 1] + dy; ok = (a >= 0) & (b >= 0) & (a < W) & (b < HH); m[b[ok], a[ok]] = True
    return m
def load(f, X, Y):
    z = np.load(f); c = float(z["cell"]); j = np.floor((X - z["x0"]) / c).astype(int); i = np.floor((Y - z["y0"]) / c).astype(int); m = z["mask"]; k = (i >= 0) & (j >= 0) & (i < m.shape[0]) & (j < m.shape[1]); o = np.zeros(X.shape, bool); o[k] = m[i[k], j[k]]; return o
def make(name, areas, rad, minus, plus=()):
    r, P = region(name, areas); b = r["bbox"]; x0 = math.floor((min(b[0], P[:, 0].min()) - rad) / 20 - 8) * 20.; y0 = math.floor((min(b[1], P[:, 1].min()) - rad) / 20 - 8) * 20.
    W = int((max(b[2], P[:, 0].max()) + rad - x0) / 20) + 9; HH = int((max(b[3], P[:, 1].max()) + rad - y0) / 20) + 9; X, Y = np.meshgrid(x0 + 10 + 20. * np.arange(W), y0 + 10 + 20. * np.arange(HH))
    m = r["inside"](np.c_[X.ravel(), Y.ravel()]).reshape(X.shape) | band(P, rad, x0, y0, W, HH)
    for f in minus: m &= ~load(f, X, Y)
    for f in plus: m |= load(f, X, Y)
    u, v = TE.transform(X.ravel() + OX, Y.ravel() + OY); c = np.clip(np.rint((np.asarray(u) - ex) / a_).astype(int), 0, Z.shape[1] - 1); i = np.clip(np.rint((np.asarray(v) - ey) / e_).astype(int), 0, Z.shape[0] - 1); z = Z[i, c].reshape(X.shape)
    z = np.where(m & (z > 0), z - 145., np.nan); return dict(mask=m, z=z.astype("f4"), x0=x0, y0=y0, cell=20.), X, Y
A = "cache_ajka/terrain_footprint.npz"; S = "cache_shared/ground_%s.npz"
t, X, Y = make("papa", ["papa_corridor.json"], 400., [A, S % "ajka_ext"]); o = load(S % "papa", X, Y)
print("test on v99 papa: computed %.1f km2, built %.1f, computed but not built %.2f, built but not computed %.2f" % tuple(v.sum() * 4e-4 for v in (t["mask"], o, t["mask"] & ~o, o & ~t["mask"])))
zz = np.load(S % "papa"); print("test z: computed minus built, median and 5/95 %:", end=" ")
j = np.floor((X - zz["x0"]) / 20).astype(int); i = np.floor((Y - zz["y0"]) / 20).astype(int); k = t["mask"] & o; d = t["z"][k] - zz["z"][i[k], j[k]]; print(np.round(np.nanpercentile(d, [50, 5, 95]), 2))
new = {}
for n, ar, rad, mi in (("ajka_ext", ["south_ring_corridor.json", "south_corridor.json"], 400., [A]), ("bakony2", ["bakony_villages.json", "harskut_corridor.json", "v100_corridor.json"], 500., [A, "cache_v100/ground_ajka_ext.npz"]),
                       ("papa", ["papa_corridor.json", "links_corridor.json"], 400., [A, "cache_v100/ground_ajka_ext.npz", "cache_v100/ground_bakony2.npz"]), ("veszprem", ["veszprem_corridor.json"], 400., [A] + ["cache_v100/ground_%s.npz" % q for q in ("ajka_ext", "bakony2")])):
    g, X, Y = make(n, ar, rad, mi, [S % n] if os.path.exists(S % n) else []); np.savez_compressed("cache_v100/ground_%s.npz" % n, **g); old = load(S % n, X, Y).sum() if os.path.exists(S % n) else 0
    print("%s: %.1f km2 (v99 %.1f), without height %d cells" % (n, g["mask"].sum() * 4e-4, old * 4e-4, (g["mask"] & np.isnan(g["z"])).sum()), flush=True)
