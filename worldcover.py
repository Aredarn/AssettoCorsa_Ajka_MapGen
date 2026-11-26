"""
worldcover.py - ESA WorldCover 2021 (10 m land cover from Sentinel-1/2, CC BY 4.0) around the track.

OSM forest polygons are drawn coarsely and swallow the meadows / clearings along road 8301 (compared with
Street View 2024: km 2.7 and 6.7 have wide meadows where OSM has solid forest). WorldCover tells tree cover
from grass at 10 m. Reads only the needed 1024 px tiles of ESA's cloud-optimised GeoTIFF on AWS with HTTP range
requests (a few MB instead of the whole 3x3 degree file) and caches them in cache/worldcover/.

Classes: 10 tree cover, 20 shrubland, 30 grassland, 40 cropland, 50 built-up, 60 bare, 70 snow, 80 water,
90 herbaceous wetland, 95 mangroves, 100 moss.
Attribution: "ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021)".
"""
import os
import math
import struct
import zlib
import urllib.request

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache", "worldcover")
URL = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_%s_Map.tif"
UA = {"User-Agent": "bakony-ac-track-script/1.0"}
TREE, SHRUB, GRASS, CROP, BUILT, BARE, WATER, WETLAND = 10, 20, 30, 40, 50, 60, 80, 90


def _range(url, a, n):
    req = urllib.request.Request(url, headers=dict(UA, Range="bytes=%d-%d" % (a, a + n - 1)))
    return urllib.request.urlopen(req, timeout=120).read()


class _COG:
    def __init__(self, url):
        self.url = url
        h = _range(url, 0, 65536)
        if h[:2] != b"II":
            raise RuntimeError("big-endian TIFF not handled")
        magic = struct.unpack_from("<H", h, 2)[0]
        self.big = magic == 43
        self.buf = h
        off = struct.unpack_from("<Q", h, 8)[0] if self.big else struct.unpack_from("<I", h, 4)[0]
        tags = self._ifd(off)
        self.W, self.H = tags[256][0], tags[257][0]
        self.tw, self.th = tags[322][0], tags[323][0]
        self.comp = tags[259][0]
        self.pred = tags.get(317, [1])[0]
        self.offs, self.cnts = tags[324], tags[325]
        sx, sy = tags[33550][0], tags[33550][1]
        tie = tags[33922]
        self.x0, self.y0, self.sx, self.sy = tie[3], tie[4], sx, sy
        self.ntx = (self.W + self.tw - 1) // self.tw

    def _get(self, a, n):
        if a + n <= len(self.buf):
            return self.buf[a:a + n]
        return _range(self.url, a, n)

    def _ifd(self, off):
        b = self._get(off, 8)
        n = struct.unpack_from("<Q", b)[0] if self.big else struct.unpack_from("<H", b)[0]
        esz, hdr = (20, 8) if self.big else (12, 2)
        raw = self._get(off + hdr, n * esz)
        sizes = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 7: 1, 11: 4, 12: 8, 16: 8}
        fmt = {1: "B", 2: "B", 3: "H", 4: "I", 5: "II", 7: "B", 11: "f", 12: "d", 16: "Q"}
        tags = {}
        for k in range(n):
            e = raw[k * esz:(k + 1) * esz]
            if self.big:
                tag, typ, cnt = struct.unpack_from("<HHQ", e)
                inline, vo = e[12:20], struct.unpack_from("<Q", e, 12)[0]
                cap = 8
            else:
                tag, typ, cnt = struct.unpack_from("<HHI", e)
                inline, vo = e[8:12], struct.unpack_from("<I", e, 8)[0]
                cap = 4
            nbytes = sizes.get(typ, 1) * cnt
            data = inline[:nbytes] if nbytes <= cap else self._get(vo, nbytes)
            f = fmt.get(typ, "B")
            vals = list(struct.unpack("<" + f * cnt, data[:struct.calcsize("<" + f * cnt)])) if typ != 5 else []
            tags[tag] = vals
        return tags

    def tile(self, tx, ty):
        k = ty * self.ntx + tx
        os.makedirs(CACHE, exist_ok=True)
        cp = os.path.join(CACHE, "%s_%d_%d.npy" % (os.path.basename(self.url)[30:38], tx, ty))
        if os.path.exists(cp):
            return np.load(cp)
        raw = _range(self.url, self.offs[k], self.cnts[k])
        if self.comp in (8, 32946):
            raw = zlib.decompress(raw)
        elif self.comp != 1:
            raise RuntimeError("TIFF compression %d not handled" % self.comp)
        a = np.frombuffer(raw, np.uint8)[:self.tw * self.th].reshape(self.th, self.tw).copy()
        if self.pred == 2:
            a = np.cumsum(a, axis=1, dtype=np.uint8)
        np.save(cp, a)
        return a


def fetch(lon0, lat0, lon1, lat1, log=print):
    """class grid covering the box, row 0 = north. Returns (grid, west, north, deg_per_px)"""
    out = None
    tiles = set()
    for la in range(int(math.floor(lat0 / 3)) * 3, int(math.floor(lat1 / 3)) * 3 + 1, 3):
        for lo in range(int(math.floor(lon0 / 3)) * 3, int(math.floor(lon1 / 3)) * 3 + 1, 3):
            tiles.add((la, lo))
    if len(tiles) != 1:
        raise RuntimeError("box crosses a 3-degree WorldCover tile border (not handled)")
    la, lo = tiles.pop()
    name = "%s%02d%s%03d" % ("N" if la >= 0 else "S", abs(la), "E" if lo >= 0 else "W", abs(lo))
    cog = _COG(URL % name)
    c0 = int((lon0 - cog.x0) / cog.sx)
    c1 = int(math.ceil((lon1 - cog.x0) / cog.sx))
    r0 = int((cog.y0 - lat1) / cog.sy)
    r1 = int(math.ceil((cog.y0 - lat0) / cog.sy))
    grid = np.zeros((r1 - r0, c1 - c0), np.uint8)
    n_t = 0
    for ty in range(r0 // cog.th, (r1 - 1) // cog.th + 1):
        for tx in range(c0 // cog.tw, (c1 - 1) // cog.tw + 1):
            t = cog.tile(tx, ty)
            n_t += 1
            ya, xa = ty * cog.th, tx * cog.tw
            ys, ye = max(r0, ya), min(r1, ya + cog.th)
            xs, xe = max(c0, xa), min(c1, xa + cog.tw)
            grid[ys - r0:ye - r0, xs - c0:xe - c0] = t[ys - ya:ye - ya, xs - xa:xe - xa]
    log("worldcover: %s, %d tiles, %d x %d px" % (name, n_t, grid.shape[1], grid.shape[0]))
    return grid, cog.x0 + c0 * cog.sx, cog.y0 - r0 * cog.sy, cog.sx


def sampler(grid, west, north, step):
    def at(lon, lat):
        c = np.clip(((np.asarray(lon) - west) / step).astype(np.int64), 0, grid.shape[1] - 1)
        r = np.clip(((north - np.asarray(lat)) / step).astype(np.int64), 0, grid.shape[0] - 1)
        return grid[r, c]
    return at
