"""v100_crops.py <name,...|all> - aerial crops (measuring only) with a 10 m grid and the OSM ways / footprints over them -> cache_v100/crops/<name>.jpg; prints the photo's affine (px -> local m from `at`)."""
import json, os, sys
import numpy as np
from PIL import Image, ImageDraw
H = os.path.dirname(os.path.abspath(__file__)); os.chdir(H); sys.path[:0] = [H, H + "/vendor"]
from pyproj import Transformer
from aerial import Aerial
B = Transformer.from_crs(32633, 4326, always_xy=True); F = Transformer.from_crs(4326, 32633, always_xy=True)
LL = lambda x, y: B.transform(np.asarray(x) + 689700, np.asarray(y) + 5220500)
P = dict(papa_avia=("papa", 47.32801, 17.49708, 70), vp_omv_s=("veszprem", 47.0945, 17.91648, 70), vp_mol_e=("veszprem", 47.09883, 17.92794, 70), vp_mol_w=("veszprem", 47.10733, 17.86743, 80), vp_brenol=("veszprem", 47.06456, 17.87337, 70),
         vp_omv_e=("veszprem", 47.10474, 17.93070, 70), vp_orlen=("veszprem", 47.09834, 17.92911, 70), vp_shell=("veszprem", 47.10434, 17.93190, 70), vp_bus=("veszprem", 47.10076, 17.88885, 70),
         viaduct=("veszprem", 47.0974, 17.8961, 130), castle=("veszprem", 47.0966, 17.9036, 190), castle_s=("veszprem", 47.0950, 17.9055, 110), papa_castle=("papa", 47.3309, 17.4672, 130), chim_a=("veszprem", 47.0998, 17.88893, 60), chim_b=("veszprem", 47.08693, 17.9094, 60), chim_c=("veszprem", 47.11546, 17.86685, 70), chim_d=("veszprem", 47.08228, 17.90414, 70))
E = {}
for n in (list(P) if sys.argv[1] == "all" else sys.argv[1].split(",")):
    r, la, lo, h = P[n]; x, y = F.transform(lo, la); X, Y = round(x - 689700), round(y - 5220500)
    os.makedirs("cache_%s/aerial" % r, exist_ok=True); img, px = Aerial(LL, "cache_" + r).patch(X - h, Y - h, X + h, Y + h); K = 1500 / img.shape[1]
    im = Image.fromarray(img).resize((1500, int(img.shape[0] * K)), Image.LANCZOS); d = ImageDraw.Draw(im)
    def pl(Q): Q = np.asarray(Q, float); a, c = px(Q[:, 0], Q[:, 1]); return list(zip(np.asarray(a) * K, np.asarray(c) * K))
    step = 10 if h <= 80 else 20
    for g in range(-(h // step) * step, h + 1, step):
        for q in ([(X + g, Y - h), (X + g, Y + h)], [(X - h, Y + g), (X + h, Y + g)]): d.line(pl(q), fill=(255, 255, 255) if g == 0 else (120, 120, 120))
        for v in pl([(X + g, Y - h + 3), (X - h + 3, Y + g)]): d.text(v, str(g), fill=(255, 255, 0))
    if r not in E: E[r] = json.load(open("cache_%s/osm_area.json" % r, encoding="utf8"))["elements"]
    for e in E[r]:
        t = e.get("tags") or {}; g = [p for p in e.get("geometry") or [] if p]
        if e["type"] == "node" and t.get("amenity") == "fuel" or e["type"] != "way" or len(g) < 2: continue
        if not (t.get("highway") or t.get("building") or t.get("amenity") == "fuel" or t.get("barrier")): continue
        a, b = F.transform([p["lon"] for p in g], [p["lat"] for p in g]); Q = np.c_[a, b] - [689700, 5220500]
        if not (np.abs(Q - [X, Y]) < h).all(1).any(): continue
        c = (255, 90, 90) if t.get("highway") else (90, 200, 255) if t.get("building") else (90, 255, 90)
        d.line(pl(Q), fill=c, width=2); k = np.nonzero((np.abs(Q - [X, Y]) < h - 5).all(1))[0]; d.text(pl(Q[k[len(k) // 2]][None])[0] if len(k) else (0, 0), "%d %s" % (e["id"], t.get("highway") or t.get("building:levels") or ""), fill=c)
    g_ = np.array([(a, b) for a in (-60, 0, 60) for b in (-60, 0, 60)], float); q_ = np.array(pl(g_ + [X, Y])); A = np.linalg.lstsq(np.c_[q_, np.ones(9)], g_, rcond=None)[0]
    im.save("cache_v100/crops/%s.jpg" % n, quality=88); print(n, "at", (X, Y), "aff", A.round(6).tolist(), flush=True)
