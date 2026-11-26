"""
mly_tiles.py - Mapillary detections (CC BY-SA) along the WHOLE loop from the public vector tiles:
  mly_map_feature_traffic_sign  recognised traffic signs with their type (speed limits, curve warnings, chevrons...)
  mly_map_feature_point         poles, street lights, benches, bins, crosswalk markings...
z14 tiles along the route, cached in cache/mly_feat_tiles/, decoded into cache/mly_loop_features.json as
[layer, value, [lon, lat]]. The token is read from mapillary_token.txt and never printed.
"""
import os
import json
import math
import time
import urllib.request

import numpy as np

import mapillary
import mvt

HERE = os.path.dirname(os.path.abspath(__file__))
import trackcfg
CACHE = trackcfg.CACHE
TDIR = os.path.join(CACHE, "mly_feat_tiles")
LAYERS = ("mly_map_feature_traffic_sign", "mly_map_feature_point")
Z = 14


def tile_of(lon, lat, z=Z):
    n = 2 ** z
    x = int((lon + 180.0) / 360.0 * n)
    y = int((1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n)
    return x, y


def main():
    os.makedirs(TDIR, exist_ok=True)
    r = np.array(json.load(open(os.path.join(CACHE, "route.json"))))[:, :2]
    tiles = set()
    for lo, la in r:
        for dlo, dla in ((0, 0), (0.002, 0), (-0.002, 0), (0, 0.0015), (0, -0.0015)):
            tiles.add(tile_of(lo + dlo, la + dla))
    tok = mapillary.token()
    out, n_get, n_err = [], 0, 0
    for layer in LAYERS:
        for x, y in sorted(tiles):
            fp = os.path.join(TDIR, "%s_%d_%d_%d.pbf" % (layer, Z, x, y))
            if not os.path.exists(fp):
                url = "https://tiles.mapillary.com/maps/vtp/%s/2/%d/%d/%d?access_token=%s" % (layer, Z, x, y, tok)
                try:
                    data = urllib.request.urlopen(urllib.request.Request(url, headers=mapillary.UA), timeout=60).read()
                except Exception as e:  # noqa  (never print the URL: it carries the token)
                    n_err += 1
                    print("tile %s %d/%d failed: %s" % (layer, x, y, type(e).__name__ + (" %s" % getattr(e, "code", ""))))
                    continue
                open(fp, "wb").write(data)
                n_get += 1
                time.sleep(0.05)
            data = open(fp, "rb").read()
            if not data:
                continue
            try:
                dec = mvt.decode(data, Z, x, y)
            except Exception as e:  # noqa
                print("decode failed", layer, x, y, type(e).__name__)
                continue
            for lname, feats in dec.items():
                for f in feats:
                    if f["coords"]:
                        out.append([lname, f["props"].get("value"), list(f["coords"][0])])
    json.dump(out, open(os.path.join(CACHE, "mly_loop_features.json"), "w"))
    print("tiles %d (%d downloaded, %d failed), features %d" % (len(tiles), n_get, n_err, len(out)))


if __name__ == "__main__":
    main()
