"""
copernicus_trees.py - Copernicus High Resolution Layers (EEA, free and open, (c) European Union, Copernicus Land
Monitoring Service): 10 m Tree Cover Density 2018 (0-100 %) and Dominant Leaf Type 2018 (1 broadleaved,
2 coniferous) around the track.

They map the real forest far better than OSM outlines: the 15-30 m meadows along road 8301 that Street View shows
(km 4.0, km 6.7) are 0 % tree cover here, while OSM / WorldCover call them forest. Also every tree group, tree row
and garden tree outside the mapped woods is in it.

Fetched from the EEA image service (exportImage, UTM 33N, 10 m, nearest neighbour), in tiles, cached as .npy.
"""
import os
import io
import json
import math
import urllib.request
import urllib.parse

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache", "copernicus")
BASE = "https://image.discomap.eea.europa.eu/arcgis/rest/services/GioLandPublic/%s/ImageServer/exportImage"
LAYERS = {"tcd": "HRL_TreeCoverDensity_2018", "dlt": "HRL_DominantLeafType2018"}
UA = {"User-Agent": "bakony-ac-track-script/1.0"}
RES = 10.0
TILE = 1500                     # px per request side (15 km)


def _tile(layer, X0, Y0, n):
    """n x n px of `layer` with the lower-left corner (X0, Y0) in UTM 33N metres; row 0 = north"""
    os.makedirs(CACHE, exist_ok=True)
    cp = os.path.join(CACHE, "%s_%d_%d_%d.npy" % (layer, X0, Y0, n))
    if os.path.exists(cp):
        return np.load(cp)
    from PIL import Image
    q = {"bbox": "%d,%d,%d,%d" % (X0, Y0, X0 + n * RES, Y0 + n * RES), "bboxSR": 32633, "imageSR": 32633,
         "size": "%d,%d" % (n, n), "format": "tiff", "compression": "None", "pixelType": "U8",
         "interpolation": "RSP_NearestNeighbor", "f": "image"}
    url = BASE % LAYERS[layer] + "?" + urllib.parse.urlencode(q)
    data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180).read()
    a = np.asarray(Image.open(io.BytesIO(data))).astype(np.uint8)
    if a.shape != (n, n):
        raise RuntimeError("unexpected raster shape %s for %s" % (a.shape, layer))
    np.save(cp, a)
    return a


def fetch(x0, y0, x1, y1, log=print):
    """grids covering the UTM box (absolute metres). Returns dict(tcd, dlt, X0, Y0 (south-west corner), res);
    arrays have row 0 = SOUTH (same orientation as the land-use raster)"""
    X0 = int(math.floor(x0 / RES) * RES)
    Y0 = int(math.floor(y0 / RES) * RES)
    nx = int(math.ceil((x1 - X0) / RES))
    ny = int(math.ceil((y1 - Y0) / RES))
    out = {}
    for layer in LAYERS:
        g = np.zeros((ny, nx), np.uint8)
        for ty in range(0, ny, TILE):
            for tx in range(0, nx, TILE):
                t = _tile(layer, X0 + tx * RES, Y0 + ty * RES, TILE)[::-1]       # flip to row 0 = south
                h, w = min(TILE, ny - ty), min(TILE, nx - tx)
                g[ty:ty + h, tx:tx + w] = t[:h, :w]
        out[layer] = g
    v = out["tcd"]
    log("copernicus: tree cover %d x %d px at 10 m, %.0f %% of the box with > 30 %% cover" % (
        nx, ny, 100.0 * float(((v > 30) & (v <= 100)).mean())))
    out.update(X0=X0, Y0=Y0, res=RES)
    return out


def sampler(cop):
    """f(x_abs, y_abs) -> (tcd 0-100 (255 = no data -> 0), dlt 0/1/2)"""
    def at(px, py):
        c = np.clip(((np.asarray(px) - cop["X0"]) / cop["res"]).astype(np.int64), 0, cop["tcd"].shape[1] - 1)
        r = np.clip(((np.asarray(py) - cop["Y0"]) / cop["res"]).astype(np.int64), 0, cop["tcd"].shape[0] - 1)
        t = cop["tcd"][r, c].astype(np.int32)
        t[t > 100] = 0
        d = cop["dlt"][r, c]
        d = np.where(d > 2, 0, d)
        return t, d
    return at
