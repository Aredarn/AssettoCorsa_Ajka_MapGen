"""
mly_photos.py - reference photos of the Bakonykoppany -> Bakonybel road from Mapillary (CC BY-SA 4.0).

There are no 360 panoramas on this road, so for every ~250 m of road this takes the newest photo looking
forward (towards Bakonybel) and the newest one looking back, downloads the 1024 px thumbnail into
cache/mly_photos/, and writes cache/mly_photos/index.json with chainage, side offset and heading.
Contact sheets (cache/mly_photos/sheet_*.jpg) are made for looking through them quickly.

Token from mapillary_token.txt (never printed). Attribution: "(c) Mapillary contributors, CC BY-SA".
"""
import os
import json
import time
import urllib.request

import numpy as np
from PIL import Image, ImageDraw

import mapillary

HERE = os.path.dirname(os.path.abspath(__file__))
import trackcfg
CACHE = trackcfg.CACHE
OUT = os.path.join(CACHE, "mly_photos")
BIN_M = 250.0


def route_segment():
    """route polyline (lon, lat) between the Bakonykoppany and Bakonybel waypoints, in local metres too"""
    r = np.array(json.load(open(os.path.join(CACHE, "route.json"))))[:, :2]
    wp = {w["name"]: w for w in json.load(open(os.path.join(CACHE, "waypoints.json"), encoding="utf-8"))}
    lat0 = r[:, 1].mean()
    kx, ky = 111320.0 * np.cos(np.radians(lat0)), 111320.0

    def idx(w):
        return int(np.argmin(np.hypot((r[:, 0] - w["lon"]) * kx, (r[:, 1] - w["lat"]) * ky)))
    a, b = idx(wp["Bakonykoppány"]), idx(wp["Bakonybél"])
    seg = r[a:b + 1] if a < b else r[b:a + 1][::-1]
    xy = np.c_[(seg[:, 0] - seg[0, 0]) * kx, (seg[:, 1] - seg[0, 1]) * ky]
    return seg, xy, (seg[0], kx, ky)


def project(xy, p):
    """chainage, signed side offset (+ = left) and road heading (deg, compass) at the closest point"""
    best = None
    for i in range(len(xy) - 1):
        a, b = xy[i], xy[i + 1]
        d = b - a
        L2 = d @ d
        if L2 == 0:
            continue
        t = np.clip((p - a) @ d / L2, 0, 1)
        q = a + t * d
        dist = np.hypot(*(p - q))
        if best is None or dist < best[0]:
            side = np.sign(d[0] * (p - a)[1] - d[1] * (p - a)[0])
            best = (dist, i, t, side)
    dist, i, t, side = best
    cum = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]
    s = cum[i] + t * (cum[i + 1] - cum[i])
    d = xy[i + 1] - xy[i]
    hdg = np.degrees(np.arctan2(d[0], d[1])) % 360
    return s, side * dist, hdg


def main():
    os.makedirs(OUT, exist_ok=True)
    seg, xy, (o, kx, ky) = route_segment()
    tiles = json.load(open(os.path.join(CACHE, "mly_tile_images.json")))
    rows = []
    for k, (ll, props) in tiles.items():
        p = np.array([(ll[0] - o[0]) * kx, (ll[1] - o[1]) * ky])
        s, off, hdg = project(xy, p)
        if abs(off) > 9.0:
            continue
        rel = (props["compass_angle"] - hdg + 540) % 360 - 180
        if abs(rel) < 35:
            dirn = "fwd"
        elif abs(rel) > 145:
            dirn = "back"
        else:
            continue
        rows.append(dict(id=k, s=float(s), off=float(off), rel=float(rel), dir=dirn,
                         t=props["captured_at"], q=props.get("quality_score", 0.5), seq=props["sequence_id"]))
    picks = []
    total = float(np.hypot(*np.diff(xy, axis=0).T).sum())
    for b0 in np.arange(0, total, BIN_M):
        for dirn in ("fwd", "back"):
            c = [r for r in rows if b0 <= r["s"] < b0 + BIN_M and r["dir"] == dirn]
            if c:
                # newest first, then image quality
                picks.append(max(c, key=lambda r: (time.gmtime(r["t"] / 1000).tm_year, r["q"])))
    print("road %.1f km, %d usable photos, %d picked" % (total / 1000, len(rows), len(picks)))
    for n, r in enumerate(picks):
        fn = os.path.join(OUT, "%05d_%s_%s.jpg" % (r["s"], r["dir"], r["id"]))
        r["file"] = os.path.basename(fn)
        if os.path.exists(fn):
            continue
        meta = mapillary._get("/" + r["id"], {"fields": "thumb_1024_url,computed_altitude,altitude,camera_type"})
        r["alt"] = meta.get("altitude")
        req = urllib.request.Request(meta["thumb_1024_url"], headers=mapillary.UA)
        data = urllib.request.urlopen(req, timeout=60).read()
        if data[:2] != b"\xff\xd8":
            print("not a JPEG, skipped", r["id"])
            continue
        open(fn, "wb").write(data)
        time.sleep(0.1)
    json.dump(picks, open(os.path.join(OUT, "index.json"), "w"), indent=1)
    # contact sheets, 3x3 per sheet, captioned with chainage / direction / year
    for dirn in ("fwd", "back"):
        P = [r for r in picks if r["dir"] == dirn and os.path.exists(os.path.join(OUT, r["file"]))]
        for sh in range(0, len(P), 9):
            sheet = Image.new("RGB", (3 * 640, 3 * 480), (0, 0, 0))
            dr = ImageDraw.Draw(sheet)
            for j, r in enumerate(P[sh:sh + 9]):
                im = Image.open(os.path.join(OUT, r["file"])).convert("RGB")
                im.thumbnail((640, 480))
                x, y = (j % 3) * 640, (j // 3) * 480
                sheet.paste(im, (x, y))
                dr.rectangle((x, y, x + 300, y + 22), fill=(0, 0, 0))
                dr.text((x + 4, y + 4), "km %.2f %s %d" % (r["s"] / 1000, dirn, time.gmtime(r["t"] / 1000).tm_year),
                        fill=(255, 255, 0))
            sheet.save(os.path.join(OUT, "sheet_%s_%02d.jpg" % (dirn, sh // 9)), quality=85)


if __name__ == "__main__":
    main()
