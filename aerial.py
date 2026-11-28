"""aerial photos for MEASURING only (carriageway widths, bends, footprints): Bing aerial tiles (zoom 19, ~0.2 m/px
here), cached in cache_ajka/aerial. Nothing from them goes into the track's textures or files - only the numbers
measured on them (as OSM mappers trace on them).

    A = Aerial(to_lonlat, cache_dir)       # to_lonlat(x, y) local metres -> (lon, lat) arrays
    img, px = A.patch(x0, y0, x1, y1)      # RGB uint8 array of the box, px(x, y) -> (col, row) float pixel coords
"""
import math, os, time, io, urllib.request
import numpy as np

Z = 19
TILE = 256
URL = "https://ecn.t%d.tiles.virtualearth.net/tiles/a%s.jpeg?g=1"


def _quadkey(x, y, z):
    q = ""
    for i in range(z, 0, -1):
        d, m = 0, 1 << (i - 1)
        if x & m:
            d += 1
        if y & m:
            d += 2
        q += str(d)
    return q


def lonlat_to_px(lon, lat, z=Z):
    """global Web-Mercator pixel coordinates at zoom z"""
    n = TILE * (2 ** z)
    lat = np.clip(np.asarray(lat, float), -85.0, 85.0)
    x = (np.asarray(lon, float) + 180.0) / 360.0 * n
    y = (1.0 - np.arcsinh(np.tan(np.radians(lat))) / math.pi) / 2.0 * n
    return x, y


class Aerial:
    def __init__(self, to_lonlat, cache_dir, log=print):
        self.to_ll = to_lonlat
        self.dir = os.path.join(cache_dir, "aerial", str(Z))
        os.makedirs(self.dir, exist_ok=True)
        self.log = log
        self.mem = {}
        self.n_fetch = 0

    def tile(self, tx, ty):
        k = (tx, ty)
        if k in self.mem:
            return self.mem[k]
        fn = os.path.join(self.dir, "%d_%d.jpg" % (tx, ty))
        if not os.path.exists(fn):
            url = URL % ((tx + ty) % 4, _quadkey(tx, ty, Z))
            for attempt in range(3):
                try:
                    req = urllib.request.Request(url, headers={"User-Agent": "track-builder/1.0"})
                    data = urllib.request.urlopen(req, timeout=20).read()
                    with open(fn, "wb") as f:
                        f.write(data)
                    self.n_fetch += 1
                    break
                except Exception as e:  # noqa
                    if attempt == 2:
                        self.log("aerial: tile %d,%d failed: %s" % (tx, ty, e))
                        return None
                    time.sleep(1.0 + attempt)
        from PIL import Image
        im = np.asarray(Image.open(fn).convert("RGB"))
        if len(self.mem) > 4000:
            self.mem.clear()
        self.mem[k] = im
        return im

    def px(self, x, y):
        lon, lat = self.to_ll(np.asarray(x, float), np.asarray(y, float))
        return lonlat_to_px(lon, lat)

    def patch(self, x0, y0, x1, y1):
        """the aerial image of a local box; px(x, y) maps local points to (col, row) in it"""
        cx, cy = self.px(np.array([x0, x1, x0, x1]), np.array([y0, y0, y1, y1]))
        c0, c1 = int(math.floor(cx.min())), int(math.ceil(cx.max()))
        r0, r1 = int(math.floor(cy.min())), int(math.ceil(cy.max()))
        tx0, tx1, ty0, ty1 = c0 // TILE, c1 // TILE, r0 // TILE, r1 // TILE
        img = np.zeros(((ty1 - ty0 + 1) * TILE, (tx1 - tx0 + 1) * TILE, 3), np.uint8)
        for ty in range(ty0, ty1 + 1):
            for tx in range(tx0, tx1 + 1):
                t = self.tile(tx, ty)
                if t is not None and t.shape[:2] == (TILE, TILE):
                    img[(ty - ty0) * TILE:(ty - ty0 + 1) * TILE, (tx - tx0) * TILE:(tx - tx0 + 1) * TILE] = t
        img = img[r0 - ty0 * TILE:r1 - ty0 * TILE + 1, c0 - tx0 * TILE:c1 - tx0 * TILE + 1]

        def px(x, y):
            a, b = self.px(x, y)
            return a - c0, b - r0
        return img, px

    def sample(self, img, px, x, y):
        """bilinear RGB at local points (n,) -> (n, 3) float; NaN outside"""
        c, r = px(x, y)
        h, w = img.shape[:2]
        ok = (c >= 0) & (r >= 0) & (c < w - 1) & (r < h - 1)
        out = np.full((len(np.atleast_1d(c)), 3), np.nan)
        c, r = np.atleast_1d(c)[ok], np.atleast_1d(r)[ok]
        i, j = np.floor(r).astype(int), np.floor(c).astype(int)
        fr, fc = (r - i)[:, None], (c - j)[:, None]
        I = img.astype(float)
        out[ok] = (I[i, j] * (1 - fr) * (1 - fc) + I[i, j + 1] * (1 - fr) * fc + I[i + 1, j] * fr * (1 - fc) +
                   I[i + 1, j + 1] * fr * fc)
        return out


# ---------------------------------------------------------------- low zoom: the colour of fields and meadows
_LOW = {}


def low_tile(cache_dir, tx, ty, z=15):
    """one Bing aerial tile at a low zoom (z15: ~3.3 m/px here), cached in <cache>/aerial/<z>/"""
    k = (z, tx, ty)
    if k in _LOW:
        return _LOW[k]
    from PIL import Image
    d = os.path.join(cache_dir, "aerial", str(z))
    os.makedirs(d, exist_ok=True)
    fn = os.path.join(d, "%d_%d.jpg" % (tx, ty))
    if not os.path.exists(fn):
        url = URL % ((tx + ty) % 4, _quadkey(tx, ty, z))
        ok = False
        for attempt in range(3):
            try:
                data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "track-builder/1.0"}),
                                              timeout=20).read()
                open(fn, "wb").write(data)
                ok = True
                break
            except Exception:  # noqa
                time.sleep(1.5 * (attempt + 1))
        if not ok:
            _LOW[k] = None
            return None
    a = np.asarray(Image.open(fn).convert("RGB"), np.float32)
    _LOW[k] = a
    return a


def low_sample(cache_dir, lon, lat, z=15):
    """mean RGB of a 3x3 px window (~10 m) round each point at zoom z -> (n, 3), NaN where no tile"""
    x, y = lonlat_to_px(lon, lat, z)
    x, y = np.asarray(x).ravel(), np.asarray(y).ravel()
    tx, ty = (x // TILE).astype(np.int64), (y // TILE).astype(np.int64)
    out = np.full((len(x), 3), np.nan, np.float32)
    for a, b in np.unique(np.c_[tx, ty], axis=0):
        t = low_tile(cache_dir, int(a), int(b), z)
        if t is None:
            continue
        m = (tx == a) & (ty == b)
        px = np.clip((x[m] - a * TILE).astype(np.int64), 1, TILE - 2)
        py = np.clip((y[m] - b * TILE).astype(np.int64), 1, TILE - 2)
        acc = np.zeros((int(m.sum()), 3), np.float32)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                acc += t[py + dy, px + dx]
        out[m] = acc / 9.0
    return out
