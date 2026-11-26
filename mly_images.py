"""
mly_images.py - positions and headings of every Mapillary photo along the loop, from the public coverage tiles
(layer "image", z14). -> cache/mly_loop_images.json : [[id, lon, lat, compass, is_pano, captured_at], ...]
Token from mapillary_token.txt, never printed.
"""
import os
import json
import time
import urllib.request

import numpy as np

import mapillary
import mvt
import mly_tiles

CACHE = mly_tiles.CACHE
TDIR = os.path.join(CACHE, "mly_img_tiles")


def main():
    os.makedirs(TDIR, exist_ok=True)
    r = np.array(json.load(open(os.path.join(CACHE, "route.json"))))[:, :2]
    tiles = set()
    for lo, la in r:
        for dlo, dla in ((0, 0), (0.002, 0), (-0.002, 0), (0, 0.0015), (0, -0.0015)):
            tiles.add(mly_tiles.tile_of(lo + dlo, la + dla))
    tok = mapillary.token()
    out, n_err = {}, 0
    for x, y in sorted(tiles):
        fp = os.path.join(TDIR, "img_14_%d_%d.pbf" % (x, y))
        if not os.path.exists(fp):
            url = "https://tiles.mapillary.com/maps/vtp/mly1_public/2/14/%d/%d?access_token=%s" % (x, y, tok)
            try:
                data = urllib.request.urlopen(urllib.request.Request(url, headers=mapillary.UA), timeout=90).read()
            except Exception as e:  # noqa  (never print the URL)
                n_err += 1
                print("tile %d/%d failed: %s" % (x, y, type(e).__name__))
                continue
            open(fp, "wb").write(data)
            time.sleep(0.05)
        dec = mvt.decode(open(fp, "rb").read(), 14, x, y)
        for f in dec.get("image", []):
            p = f["props"]
            if f["coords"] and p.get("id") is not None:
                out[str(p["id"])] = [str(p["id"]), f["coords"][0][0], f["coords"][0][1], p.get("compass_angle"),
                                     bool(p.get("is_pano")), p.get("captured_at")]
    json.dump(list(out.values()), open(os.path.join(CACHE, "mly_loop_images.json"), "w"))
    pan = sum(1 for v in out.values() if v[4])
    print("tiles %d (%d failed), photos %d (%d panoramas)" % (len(tiles), n_err, len(out), pan))


if __name__ == "__main__":
    main()
