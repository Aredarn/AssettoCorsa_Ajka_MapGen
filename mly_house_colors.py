"""
mly_house_colors.py - real wall and roof colours of the houses along the loop, sampled from Mapillary photos
(CC BY-SA 4.0, "(c) Mapillary contributors").

OpenStreetMap only has the outlines. For every building within REACH m of the road this
  1. picks up to MAX_PER photos that look at the building (camera 8-45 m away, building within the field of view),
  2. downloads their 256 px thumbnails (cache/mly_thumbs/, ~15 KB each),
  3. projects the footprint into the photo (camera heading and focal length from Mapillary) and takes the median
     colour of the band where the wall (1.7-2.7 m above ground) and the roof (3.7-4.9 m) should be, ignoring
     vegetation, sky and deep shadow,
  4. snaps the result to a palette of typical plaster / roof-tile colours.
-> cache/house_colors.json : {osm way id: {"wall": palette index or -1, "roof": index or -1, "n": photos used}}
It is a noisy estimate (trees, fences, wrong camera headings): only confident results are kept.
"""
import os
import io
import json
import math
import time
import urllib.request
import urllib.parse
import collections

import numpy as np
from PIL import Image
from pyproj import Transformer

import mapillary

HERE = os.path.dirname(os.path.abspath(__file__))
import trackcfg
CACHE = trackcfg.CACHE
THUMBS = os.path.join(CACHE, "mly_thumbs")
REACH = 45.0
MAX_PER = 4

from house_palette import WALLS, ROOFS      # noqa: E402


def _snap(rgb, palette):
    """nearest palette colour by hue / saturation, brightness counted less (exposure varies between photos)"""
    def feat(c):
        r, g, b = [v / 255.0 for v in c]
        mx, mn = max(r, g, b), min(r, g, b)
        sat = (mx - mn) / max(mx, 1e-6)
        return np.array([(r - b) * 1.6, (g - (r + b) / 2) * 1.6, sat * 0.8, (r + g + b) / 3 * 0.55])
    f = feat(rgb)
    d = [float(np.linalg.norm(f - feat(c))) for _, c in palette]
    return int(np.argmin(d))


def _band_colour(a, x0, x1, y0, y1, roof=False):
    H, W = a.shape[:2]
    x0, x1 = int(max(0, x0)), int(min(W, x1))
    y0, y1 = int(max(0, y0)), int(min(H, y1))
    if x1 - x0 < 4 or y1 - y0 < 2:
        return None
    p = a[y0:y1, x0:x1].reshape(-1, 3).astype(np.float32)
    r, g, b = p[:, 0], p[:, 1], p[:, 2]
    lum = p.mean(1)
    veg = (g > r * 1.04) & (g > b * 1.08)
    sky = (b > r * 1.12) & (lum > 120) | (lum > 244)
    dark = lum < (30 if roof else 55)
    ok = ~(veg | sky | dark)
    if ok.mean() < 0.4:
        return None
    return np.median(p[ok], axis=0)


def main():
    os.makedirs(THUMBS, exist_ok=True)
    tm = Transformer.from_crs(4326, trackcfg.CRS, always_xy=True)
    P = np.load(os.path.join(HERE, "out", "centerline_xyz.npy"))[:, :2] + np.load(os.path.join(HERE, "out", "origin.npy"))
    # road grid for distance tests
    cell = 50.0
    rg = collections.defaultdict(list)
    for k, (x, y) in enumerate(P[::3]):
        rg[(int(x // cell), int(y // cell))].append(k * 3)

    def road_dist(x, y):
        best = 1e9
        cx, cy = int(x // cell), int(y // cell)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for k in rg.get((cx + dx, cy + dy), ()):
                    best = min(best, math.hypot(P[k, 0] - x, P[k, 1] - y))
        return best
    # buildings
    seen = {}
    for fn in ("loop_osm.json", "zirc_osm.json", "csesznek_osm.json"):
        fp = os.path.join(CACHE, fn)
        if os.path.exists(fp):
            for e in json.load(open(fp, encoding="utf-8"))["elements"]:
                if e["type"] == "way" and "building" in e.get("tags", {}) and e.get("geometry"):
                    seen[e["id"]] = e
    blds = []
    for e in seen.values():
        g = [q for q in e["geometry"] if q]
        X, Y = tm.transform([q["lon"] for q in g], [q["lat"] for q in g])
        F = np.c_[X, Y]
        d = min(road_dist(x, y) for x, y in F)
        if d <= REACH:
            blds.append((e["id"], F))
    # photos
    imgs = [v for v in json.load(open(os.path.join(CACHE, "mly_loop_images.json"))) if v[3] is not None and not v[4]]
    IX, IY = tm.transform([v[1] for v in imgs], [v[2] for v in imgs])
    IX, IY = np.asarray(IX), np.asarray(IY)
    ig = collections.defaultdict(list)
    for k in range(len(imgs)):
        ig[(int(IX[k] // cell), int(IY[k] // cell))].append(k)
    want = {}                                                    # building id -> [(img index, D)]
    need = set()
    for bid, F in blds:
        c = F.mean(0)
        cand = []
        cx, cy = int(c[0] // cell), int(c[1] // cell)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for k in ig.get((cx + dx, cy + dy), ()):
                    v = F - np.array([IX[k], IY[k]])
                    D = float(np.hypot(v[:, 0], v[:, 1]).min())
                    if not 8.0 <= D <= 45.0:
                        continue
                    brg = math.degrees(math.atan2(c[0] - IX[k], c[1] - IY[k]))
                    rel = (brg - imgs[k][3] + 540) % 360 - 180
                    if abs(rel) < 24.0:
                        cand.append((abs(D - 18.0) + abs(rel) * 0.3 - (imgs[k][5] or 0) / 3.15e11, k, D))
        cand.sort()
        # different sequences / positions: skip photos closer than 6 m to an already chosen one
        chosen = []
        for _, k, D in cand:
            if all(math.hypot(IX[k] - IX[j], IY[k] - IY[j]) > 6.0 for j, _ in chosen):
                chosen.append((k, D))
            if len(chosen) >= MAX_PER:
                break
        if chosen:
            want[bid] = chosen
            need.update(k for k, _ in chosen)
    print("buildings within %.0f m of the road: %d, with photos looking at them: %d, photos needed: %d" % (
        REACH, len(blds), len(want), len(need)))
    # metadata + thumbnails (50 ids per request)
    mp = os.path.join(CACHE, "mly_thumb_meta.json")
    meta = json.load(open(mp)) if os.path.exists(mp) else {}
    ids = [imgs[k][0] for k in sorted(need) if imgs[k][0] not in meta]
    for a in range(0, len(ids), 50):
        chunk = ids[a:a + 50]
        try:
            d = mapillary._get("/images", {"image_ids": ",".join(chunk),
                                           "fields": "id,thumb_256_url,camera_parameters,camera_type,"
                                                     "computed_compass_angle,computed_geometry,width,height"})
        except Exception as e:  # noqa
            print("metadata request failed:", str(e)[:80])
            continue
        for it in d.get("data", []):
            meta[str(it["id"])] = it
        if a % 500 == 0:
            print("  metadata %d / %d" % (a, len(ids)))
            json.dump(meta, open(mp, "w"))
        time.sleep(0.1)
    json.dump(meta, open(mp, "w"))
    n_dl = 0
    for k in sorted(need):
        iid = imgs[k][0]
        fp = os.path.join(THUMBS, iid + ".jpg")
        if os.path.exists(fp) or iid not in meta or not meta[iid].get("thumb_256_url"):
            continue
        try:
            data = urllib.request.urlopen(urllib.request.Request(meta[iid]["thumb_256_url"], headers=mapillary.UA),
                                          timeout=40).read()
        except Exception:  # noqa
            continue
        if data[:2] == b"\xff\xd8":
            open(fp, "wb").write(data)
            n_dl += 1
            if n_dl % 400 == 0:
                print("  thumbnails %d" % n_dl)
    print("thumbnails downloaded: %d" % n_dl)
    # sampling
    out = {}
    for bid, F in blds:
        walls, roofs = [], []
        for k, D in want.get(bid, ()):
            iid = imgs[k][0]
            m = meta.get(iid)
            fp = os.path.join(THUMBS, iid + ".jpg")
            if not m or not os.path.exists(fp) or m.get("camera_type") not in ("perspective", "brown", None):
                continue
            try:
                a = np.asarray(Image.open(fp).convert("RGB"))
            except Exception:  # noqa
                continue
            H, W = a.shape[:2]
            cam = np.array([IX[k], IY[k]])
            hdg = imgs[k][3]
            cg = (m.get("computed_geometry") or {}).get("coordinates")
            if cg:
                cam = np.array(tm.transform(cg[0], cg[1]))
            if m.get("computed_compass_angle") is not None:
                hdg = m["computed_compass_angle"]
            cp = m.get("camera_parameters") or []
            f_px = (cp[0] if cp and 0.3 < cp[0] < 2.5 else 0.85) * max(W, H)
            v = F - cam
            dist = np.hypot(v[:, 0], v[:, 1])
            D = float(dist.min())
            if not 6.0 <= D <= 50.0:
                continue
            rel = (np.degrees(np.arctan2(v[:, 0], v[:, 1])) - hdg + 540) % 360 - 180
            if np.abs(rel).max() > 75:
                continue
            xs = W / 2 + f_px * np.tan(np.radians(rel))
            x0, x1 = xs.min(), xs.max()
            if x1 - x0 < 6:
                continue
            pad = 0.25 * (x1 - x0)
            x0, x1 = x0 + pad, x1 - pad
            Dm = float(np.median(dist))
            y = lambda h: H / 2 - f_px * (h - 1.6) / Dm               # noqa: E731  (camera ~1.6 m above the road)
            wc = _band_colour(a, x0, x1, y(2.7), y(1.7))
            rc = _band_colour(a, x0, x1, y(4.9), y(3.7), roof=True)
            if wc is not None:
                walls.append(wc)
            if rc is not None:
                roofs.append(rc)
        rec = {"wall": -1, "roof": -1, "n": len(want.get(bid, ()))}
        if len(walls) >= 2:                                         # at least two photos must have seen a wall
            idx = [_snap(c, WALLS) for c in walls]
            best, cnt = collections.Counter(idx).most_common(1)[0]
            if cnt >= max(2, (len(idx) + 1) // 2):
                rec["wall"] = best
        if len(roofs) >= 2:
            idx = [_snap(c, ROOFS) for c in roofs]
            best, cnt = collections.Counter(idx).most_common(1)[0]
            if cnt >= max(2, (len(idx) + 1) // 2):
                rec["roof"] = best
        if rec["wall"] >= 0 or rec["roof"] >= 0:
            out[str(bid)] = rec
    json.dump(out, open(os.path.join(CACHE, "house_colors.json"), "w"))
    wc = collections.Counter(WALLS[v["wall"]][0] for v in out.values() if v["wall"] >= 0)
    rc = collections.Counter(ROOFS[v["roof"]][0] for v in out.values() if v["roof"] >= 0)
    print("buildings with a wall colour: %d  %s" % (sum(wc.values()), dict(wc.most_common())))
    print("buildings with a roof colour: %d  %s" % (sum(rc.values()), dict(rc.most_common())))


if __name__ == "__main__":
    main()
