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
CACHE = os.path.join(HERE, "cache", "copernicus" + ("" if __import__("trackcfg").CRS == 32633 else "_%d" % __import__("trackcfg").CRS))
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
    q = {"bbox": "%d,%d,%d,%d" % (X0, Y0, X0 + n * RES, Y0 + n * RES), "bboxSR": __import__("trackcfg").CRS, "imageSR": __import__("trackcfg").CRS,
         "size": "%d,%d" % (n, n), "format": "tiff", "compression": "None", "pixelType": "U8",
         "interpolation": "RSP_NearestNeighbor", "f": "image"}
    url = BASE % LAYERS[layer] + "?" + urllib.parse.urlencode(q)
    data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180).read()
    a = np.asarray(Image.open(io.BytesIO(data))).astype(np.uint8)
    if a.shape != (n, n):
        raise RuntimeError("unexpected raster shape %s for %s" % (a.shape, layer))
    np.save(cp, a)
    return a


_DOWN = [False]


def _cached(layer):
    """every cached tile of `layer`: (X0, Y0, n, path) - tiles of earlier builds had their box's own origin"""
    import glob, re
    out = []
    for p in glob.glob(os.path.join(CACHE, "%s_*_*_*.npy" % layer)):
        m = re.match(r".*_(\d+)_(\d+)_(\d+)\.npy$", p)
        if m:
            out.append((int(m.group(1)), int(m.group(2)), int(m.group(3)), p))
    return out


def _worldcover_fill(layer, X0, Y0, nx, ny, miss, g, log):
    """pixels the EEA service could not give: from ESA WorldCover 10 m (tree cover -> 80 %, shrubs -> 30 %,
    broadleaved). Returns how many were filled"""
    import worldcover as WC
    from pyproj import Transformer
    tg = Transformer.from_crs(__import__("trackcfg").CRS, 4326, always_xy=True)
    rr, cc = np.nonzero(miss)
    xs, ys = X0 + (cc + 0.5) * RES, Y0 + (rr + 0.5) * RES
    lo, la = tg.transform(xs, ys)
    lo, la = np.asarray(lo), np.asarray(la)
    grid, west, north, step = WC.fetch(float(lo.min()) - 0.002, float(la.min()) - 0.002, float(lo.max()) + 0.002,
                                       float(la.max()) + 0.002, log=log)
    cls = WC.sampler(grid, west, north, step)(lo, la)
    if layer == "tcd":
        v = np.where(cls == WC.TREE, 80, np.where(cls == WC.SHRUB, 30, 0)).astype(np.uint8)
    else:
        v = np.where(cls == WC.TREE, 1, 0).astype(np.uint8)
    g[rr, cc] = v
    return len(rr)


def fetch(x0, y0, x1, y1, log=print):
    """grids covering the UTM box (absolute metres). Returns dict(tcd, dlt, X0, Y0 (south-west corner), res);
    arrays have row 0 = SOUTH (same orientation as the land-use raster). Built from every cached tile (whatever box
    it was fetched for), new tiles on a fixed 15 km grid only where nothing is cached; where the EEA service does
    not answer, ESA WorldCover fills in (log says so)"""
    X0 = int(math.floor(x0 / RES) * RES)
    Y0 = int(math.floor(y0 / RES) * RES)
    nx = int(math.ceil((x1 - X0) / RES))
    ny = int(math.ceil((y1 - Y0) / RES))
    out = {}
    step = TILE * RES
    for layer in LAYERS:
        g = np.zeros((ny, nx), np.uint8)
        have = np.zeros((ny, nx), bool)

        def paste(tX0, tY0, n, arr):
            a = arr[::-1]                                       # row 0 = south
            c0, r0 = int(round((tX0 - X0) / RES)), int(round((tY0 - Y0) / RES))
            cs, rs_ = max(0, c0), max(0, r0)
            ce, re_ = min(nx, c0 + n), min(ny, r0 + n)
            if ce <= cs or re_ <= rs_:
                return
            g[rs_:re_, cs:ce] = a[rs_ - r0:re_ - r0, cs - c0:ce - c0]
            have[rs_:re_, cs:ce] = True
        for tX0, tY0, n, p in _cached(layer):
            if tX0 < X0 + nx * RES and tX0 + n * RES > X0 and tY0 < Y0 + ny * RES and tY0 + n * RES > Y0:
                paste(tX0, tY0, n, np.load(p))
        n_new = n_fail = 0
        if not have.all():
            gx0 = int(math.floor(X0 / step) * step)
            gy0 = int(math.floor(Y0 / step) * step)
            for tY0 in range(gy0, Y0 + ny * int(RES), int(step)):
                for tX0 in range(gx0, X0 + nx * int(RES), int(step)):
                    c0, r0 = int((tX0 - X0) / RES), int((tY0 - Y0) / RES)
                    sub = have[max(0, r0):max(0, r0 + TILE), max(0, c0):max(0, c0 + TILE)]
                    if sub.size == 0 or sub.all() or _DOWN[0]:
                        continue
                    try:
                        paste(tX0, tY0, TILE, _tile(layer, tX0, tY0, TILE))
                        n_new += 1
                    except Exception as e:  # noqa
                        n_fail += 1
                        _DOWN[0] = True                         # the service is down: no more waiting on it
        n_wc = 0
        if not have.all():
            try:
                n_wc = _worldcover_fill(layer, X0, Y0, nx, ny, ~have, g, log)
            except Exception as e:  # noqa
                log("copernicus: %s - WorldCover fill failed too (%s)" % (layer, e))
        log("copernicus: %s from %d cached tiles, %d fetched, %d failed; %.1f %% of the box from WorldCover" % (
            layer, len(_cached(layer)), n_new, n_fail, 100.0 * n_wc / max(1, nx * ny)))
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
