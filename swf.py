"""
swf.py - Copernicus HRL Small Woody Features 2021, 5 m (EEA, free and open, (c) European Union, Copernicus Land
Monitoring Service): hedgerows, tree rows, scrub strips and small tree patches - exactly the woody bands along
lowland roads that the 10 m Tree Cover Density layer does not see (road 7339 Ajka - Kolontar: Street View shows
a scrub hedge on both sides, tree cover density says 0 %).

Fetched from the EEA image service in UTM 33N at 5 m, nearest neighbour, cached as .npy (shared between maps).
"""
import os
import io
import math
import urllib.request
import urllib.parse

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache", "copernicus" + ("" if __import__("trackcfg").CRS == 32633 else "_%d" % __import__("trackcfg").CRS))
URL = ("https://image.discomap.eea.europa.eu/arcgis/rest/services/GioLandPublic/HRL_SmallWoodyFeatures_2021_005m/"
       "ImageServer/exportImage")
UA = {"User-Agent": "bakony-ac-track-script/1.0"}
RES = 5.0
TILE = 2000                     # px per request side (10 km)


def _tile(X0, Y0, n):
    os.makedirs(CACHE, exist_ok=True)
    cp = os.path.join(CACHE, "swf21_%d_%d_%d.npy" % (X0, Y0, n))
    if os.path.exists(cp):
        return np.load(cp)
    from PIL import Image
    q = {"bbox": "%d,%d,%d,%d" % (X0, Y0, X0 + n * RES, Y0 + n * RES), "bboxSR": __import__("trackcfg").CRS, "imageSR": __import__("trackcfg").CRS,
         "size": "%d,%d" % (n, n), "format": "tiff", "compression": "None", "pixelType": "U8",
         "interpolation": "RSP_NearestNeighbor", "f": "image"}
    data = urllib.request.urlopen(urllib.request.Request(URL + "?" + urllib.parse.urlencode(q), headers=UA),
                                  timeout=180).read()
    a = np.asarray(Image.open(io.BytesIO(data)))
    if a.ndim == 3:
        a = a[..., 0]
    a = a.astype(np.uint8)
    if a.shape != (n, n):
        raise RuntimeError("unexpected raster shape %s" % (a.shape,))
    np.save(cp, a)
    return a


def fetch(x0, y0, x1, y1, log=print):
    """-> dict(g (bool, row 0 = south: woody feature), X0, Y0, res) covering the UTM box (absolute metres)"""
    X0 = int(math.floor(x0 / RES) * RES)
    Y0 = int(math.floor(y0 / RES) * RES)
    nx = int(math.ceil((x1 - X0) / RES))
    ny = int(math.ceil((y1 - Y0) / RES))
    g = np.zeros((ny, nx), np.uint8)
    for ty in range(0, ny, TILE):
        for tx in range(0, nx, TILE):
            t = _tile(X0 + tx * RES, Y0 + ty * RES, TILE)[::-1]
            h, w = min(TILE, ny - ty), min(TILE, nx - tx)
            g[ty:ty + h, tx:tx + w] = t[:h, :w]
    vals, cnt = np.unique(g, return_counts=True)
    log("small woody features: %d x %d px at 5 m, values %s" % (nx, ny, dict(zip(vals.tolist(), cnt.tolist()))))
    return dict(g=g, X0=X0, Y0=Y0, res=RES)


def sampler(s):
    def at(px, py):
        c = np.clip(((np.asarray(px) - s["X0"]) / s["res"]).astype(np.int64), 0, s["g"].shape[1] - 1)
        r = np.clip(((np.asarray(py) - s["Y0"]) / s["res"]).astype(np.int64), 0, s["g"].shape[0] - 1)
        return s["g"][r, c]
    return at
