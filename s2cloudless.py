"""
s2cloudless.py - EOX Sentinel-2 cloudless mosaic (https://s2maps.eu, Sentinel-2 cloudless 2023 by EOX IT Services GmbH,
contains modified Copernicus Sentinel data 2023; CC BY-NC-SA 4.0) at zoom 14 (~6.5 m/px here), for the COLOUR of the
ground: which field is green, yellow, ripe or ploughed (the driver, v80: "the landscapes must match 1:1"; the crops
were a random pick per OSM field). Tiles cached in cache/s2cloudless/. Only colours are taken from it, never the
picture itself.
    sample(lon, lat) -> (n, 3) RGB 0-255
"""
import os
import math
import io
import time
import urllib.request

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache", "s2cloudless")
LAYER = "s2cloudless-2023_3857"
URL = "https://tiles.maps.eox.at/wmts/1.0.0/%s/default/g/%d/%d/%d.jpg"
UA = {"User-Agent": "bakony-ac-track-script/1.0"}
Z = 14
_tiles = {}


def _tile(tx, ty):
    key = (tx, ty)
    if key in _tiles:
        return _tiles[key]
    from PIL import Image
    os.makedirs(CACHE, exist_ok=True)
    fp = os.path.join(CACHE, "%s_%d_%d_%d.jpg" % (LAYER, Z, tx, ty))
    if not os.path.exists(fp):
        data = None
        for attempt in range(3):
            try:
                data = urllib.request.urlopen(urllib.request.Request(URL % (LAYER, Z, ty, tx), headers=UA),
                                              timeout=60).read()
                break
            except Exception:  # noqa
                time.sleep(2 * (attempt + 1))
        if data is None:
            _tiles[key] = None
            return None
        open(fp, "wb").write(data)
    a = np.asarray(Image.open(fp).convert("RGB"), np.float32)
    _tiles[key] = a
    return a


def sample(lon, lat):
    lon, lat = np.asarray(lon, float).ravel(), np.asarray(lat, float).ravel()
    n = 2 ** Z
    fx = (lon + 180.0) / 360.0 * n * 256.0
    fy = (1.0 - np.arcsinh(np.tan(np.radians(lat))) / math.pi) / 2.0 * n * 256.0
    tx, ty = (fx // 256).astype(np.int64), (fy // 256).astype(np.int64)
    out = np.full((len(lon), 3), np.nan, np.float32)
    keys = np.unique(np.c_[tx, ty], axis=0)
    for a, b in keys:
        t = _tile(int(a), int(b))
        if t is None:
            continue
        m = (tx == a) & (ty == b)
        px = np.clip((fx[m] - a * 256).astype(np.int64), 0, 255)
        py = np.clip((fy[m] - b * 256).astype(np.int64), 0, 255)
        out[m] = t[py, px]
    return out


# field colour classes -> crop (landuse.CROPS keys)
GREEN, DARK, GOLD, STRAW, BROWN = 0, 1, 2, 3, 4
CROP = {GREEN: "alfalfa", DARK: "maize", GOLD: "wheat", STRAW: "stubble", BROWN: "plowed"}


def classify(rgb):
    r, g, b = rgb[:, 0], rgb[:, 1], rgb[:, 2]
    exg = 2 * g - r - b
    lum = (r + g + b) / 3
    c = np.full(len(rgb), GOLD, np.int64)
    c[(r > g + 2) & (lum < 105)] = BROWN
    c[(lum >= 105) & (r >= b + 12) & (exg < 18)] = STRAW
    c[exg >= 16] = GREEN
    c[(exg >= 16) & (lum < 62)] = DARK
    c[~np.isfinite(lum)] = -1
    return c
