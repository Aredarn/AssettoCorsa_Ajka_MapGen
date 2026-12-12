"""aerial_trees.py - single trees, tree rows, scrub belts and hedges beside the country roads, measured on the Bing
aerial photo (z19, ~0.2 m/px; aerial.py's tile cache). Only positions and sizes are measured: nothing of the photo
goes into the track.

Why: the 10 m Copernicus tree cover (copernicus_trees.py) does not see the one-tree-wide rows and scrub belts beside
the roads (Mapillary: dense belts at the real roads, open grass on the track).

Where: 52 m either side of the centre line of the country roads (the loop route.json, east_corridor.json,
sw_corridor.json lines, road 7309 and road 8 Devecser - Herend), not in the built-up areas (building density).

How (per 8 x 8 tile block, worked at half resolution ~0.41 m/px):
  * canopy mask: pixels darker than the open ground of the block (its 62nd percentile of brightness in the band) and
    green (G >= R, G >= B) - the shaded half of the crowns and their cast shadows on the grass; plus the lit green
    texture next to it on the sun side (the lit half of the crowns)
  * woods dropped: whatever survives a 12 m opening (the 10 m Copernicus layer already has those) - also drops dark
    crop fields
  * sun azimuth per block (the photos are mosaics): the direction in which the dark blobs have lit texture before
    them (the crowns) and smooth grass behind them (the shadow tips)
  * crowns: peaks of the distance-to-edge map, non-maximum suppressed (r_i + r_j) * 0.8 apart - one per round tree,
    an even string of them along a row
  * height: the dark blob through the crown along the sun azimuth is the shaded half crown plus the cast shadow:
    length l = r + (h - r) / tan(e) + r / sin(e) (sun elevation e, calibrated on Street View: SUN_ELEV)
  * belts: connected canopy of >= 25 m2 that is not a single round crown -> outline polygon (1 m steps, simplified)

Output cache_ajka/roadside_trees.json:
  {"trees": [[lon, lat, crown_m, height_m], ...], "belts": [[[lon, lat], ...], ...], "belt_h": [m, ...],
   "trees_tcd": [Copernicus 10 m tree cover % at each tree], "meta": {...}}

    python aerial_trees.py                 # all corridors (fetches the missing z19 tiles first)
    python aerial_trees.py --prefetch      # only fetch the tiles
    python aerial_trees.py --debug DIR [--near lon,lat ...]   # overlay PNGs of the blocks
"""
import json
import math
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import aerial  # noqa: E402

os.environ.setdefault("TRACK", "ajka")          # the map (trackcfg); before v86 always Ajka
import trackcfg as TC  # noqa: E402
CACHE = TC.CACHE
OUT = os.path.join(CACHE, "roadside_trees.json")
Z = aerial.Z
T = aerial.TILE
BAND = 52.0             # m from the centre line
BLOCK = 8               # tiles per block side
MARGIN = 1              # tiles of context round a block
DS = 2                  # downsample: work at ~0.41 m/px
SUN_AZ = 350.0          # shadow azimuth (degrees from north): a 20 kV pole beside road 8 (47.1207, 17.4826) casts
SUN_ELEV = 50.0         # its ~10.8 m shadow NNW (45 deg for a 10.5 m pole); raised to 50 after the Street View check of
TREE_HC = 1.3           # five tree rows (12-15 m) that came out 7-8 m. Trees (>= 4 m): height >= TREE_HC x crown
LIT_M = 5.0             # m: the lit half crowns are looked for this far sunwards of the shade
LIT_K = 1.12            # ... up to this x the reference brightness, rough (std > LIT_TEX)
LIT_TEX = 6.0
TEX_MIN = 7.0           # blob mean brightness std (~2 m window): crowns are rough, dark grass patches smooth
DARK_PCT = 62.0         # the brightness reference: this percentile of the band in the block
DARK_K = 0.74           # canopy: darker than DARK_K x the reference
COP_WOOD = 60           # Copernicus tree cover % of the woods it already has
WOOD_R = 12.0           # m: canopy that survives an opening of this radius is wood (Copernicus has it)
MIN_BLOB = 2.0          # m2
BELT_MIN = 25.0         # m2
WOOD_SHADOW = 12.0      # m: a wood's cast shadow on the open ground beside it
BELT_EDGE_W = 4.0       # m: belts touching a wood must be at least this wide on average
TREE_MIN_CROWN = 1.6    # m: single crowns outside the belts
ROW_TREE_H = 4.0        # crowns inside a belt kept as trees from this height ...
ROW_TREE_CROWN = 3.0    # ... and this crown
URBAN_N = 6             # buildings within URBAN_R of a point -> built-up
URBAN_R = 60.0


# ----------------------------------------------------------------------------------------------- geometry
def ll_to_px(lon, lat):
    return aerial.lonlat_to_px(lon, lat, Z)


def px_to_ll(x, y):
    n = T * (2 ** Z)
    lon = np.asarray(x, float) / n * 360.0 - 180.0
    lat = np.degrees(np.arctan(np.sinh(math.pi * (1.0 - 2.0 * np.asarray(y, float) / n))))
    return lon, lat


def mpp(lat):
    """metres per z19 pixel"""
    return 156543.03392 * math.cos(math.radians(lat)) / (2 ** Z)


def _len_m(line):
    a = np.asarray(line, float)
    return float(np.hypot(np.diff(a[:, 0]) * 76000.0, np.diff(a[:, 1]) * 111200.0).sum())


def corridor_lines():
    """[(name, Nx2 lon/lat array)] of the country roads"""
    out = []
    r = json.load(open(os.path.join(CACHE, "route.json"), encoding="utf-8"))
    out.append(("loop", np.asarray(r, float)))
    for f in (TC.T.get("country_corridors") or {}).get("files") or ():
        d = json.load(open(os.path.join(CACHE, f), encoding="utf-8"))
        for i, l in enumerate(d["lines"]):
            if len(l) >= 2:
                out.append(("%s:%d" % (f.split("_")[0], i), np.asarray(l, float)))
    d = json.load(open(os.path.join(CACHE, "osm_area.json"), encoding="utf-8"))
    for e in d["elements"]:
        t = e.get("tags", {})
        if e["type"] != "way" or "highway" not in t or "geometry" not in e:
            continue
        g = np.array([[p["lon"], p["lat"]] for p in e["geometry"]], float)
        if TC.NAME != "ajka":
            continue
        if t.get("ref") == "7309":
            out.append(("7309:%d" % e["id"], g))
        elif t.get("ref") == "8" and t["highway"] in ("primary", "trunk") and 17.44 <= g[:, 0].mean() <= 17.78:
            out.append(("8:%d" % e["id"], g))
    return out


def _densify(line, step_m=8.0):
    a = np.asarray(line, float)
    pts = [a[:1]]
    for p, q in zip(a[:-1], a[1:]):
        n = max(1, int(math.ceil(math.hypot((q[0] - p[0]) * 76000.0, (q[1] - p[1]) * 111200.0) / step_m)))
        f = (np.arange(1, n + 1) / n)[:, None]
        pts.append(p + (q - p) * f)
    return np.concatenate(pts)


def buildings_px():
    """centroids of every building (OSM + Microsoft) in global z19 px"""
    c = []
    for f in ("osm_area.json", "ms_buildings_area.json", "ms_buildings_add.json", "town_osm.json"):
        fn = os.path.join(CACHE, f)
        if not os.path.exists(fn):
            continue
        d = json.load(open(fn, encoding="utf-8"))
        for e in d.get("elements", []):
            if e.get("type") == "way" and "building" in e.get("tags", {}) and e.get("geometry"):
                g = e["geometry"]
                c.append((sum(p["lon"] for p in g) / len(g), sum(p["lat"] for p in g) / len(g)))
    fn = os.path.join(CACHE, "ms_buildings_near.json")
    if os.path.exists(fn):
        for b in json.load(open(fn, encoding="utf-8")):
            g = np.asarray(b["ring"], float)
            c.append((g[:, 0].mean(), g[:, 1].mean()))
    c = np.unique(np.round(np.asarray(c, float), 6), axis=0)
    x, y = ll_to_px(c[:, 0], c[:, 1])
    return np.c_[x, y]


class Urban:
    """built-up test: >= URBAN_N building centroids within URBAN_R m (grid count, 20 m cells)"""
    def __init__(self, bpx, lat0=47.08):
        self.cell = 20.0 / mpp(lat0)
        self.k = int(round(URBAN_R / 20.0))
        k = np.floor(bpx / self.cell).astype(np.int64)
        self.cnt = {}
        for a, b in k:
            self.cnt[(a, b)] = self.cnt.get((a, b), 0) + 1

    def grid(self, X0, Y0, W, H, s):
        """bool (H, W) of a block whose pixel (0, 0) is global (X0, Y0) and pixel size s (z19 px)"""
        cx0, cy0 = int(X0 // self.cell) - self.k - 1, int(Y0 // self.cell) - self.k - 1
        cx1, cy1 = int((X0 + W * s) // self.cell) + self.k + 1, int((Y0 + H * s) // self.cell) + self.k + 1
        G = np.zeros((cy1 - cy0 + 1, cx1 - cx0 + 1), np.int32)
        for (a, b), n in self.cnt.items():
            if cx0 <= a <= cx1 and cy0 <= b <= cy1:
                G[b - cy0, a - cx0] += n
        # disc sum of radius k cells
        S = np.zeros_like(G)
        for dy in range(-self.k, self.k + 1):
            for dx in range(-self.k, self.k + 1):
                if dx * dx + dy * dy <= self.k * self.k + self.k:
                    S += np.roll(np.roll(G, dy, 0), dx, 1)
        U = S >= URBAN_N
        yy = ((Y0 + (np.arange(H) + 0.5) * s) // self.cell).astype(int) - cy0
        xx = ((X0 + (np.arange(W) + 0.5) * s) // self.cell).astype(int) - cx0
        return U[yy[:, None], xx[None, :]]


class Cop:
    """Copernicus 10 m tree cover (copernicus_trees.py) at global z19 pixels"""
    def __init__(self, lines, log=print):
        from pyproj import Transformer
        import copernicus_trees as CT
        self.tr = Transformer.from_crs(4326, TC.CRS, always_xy=True)
        a = np.concatenate([l for _, l in lines])
        X, Y = self.tr.transform(a[:, 0], a[:, 1])
        self.cop = CT.fetch(np.min(X) - 200, np.min(Y) - 200, np.max(X) + 200, np.max(Y) + 200, log=log)
        self.at = CT.sampler(self.cop)

    def tcd(self, gx, gy):
        lon, lat = px_to_ll(gx, gy)
        X, Y = self.tr.transform(np.ravel(lon), np.ravel(lat))
        t, _ = self.at(np.asarray(X), np.asarray(Y))
        return np.asarray(t).reshape(np.shape(gx))


# ----------------------------------------------------------------------------------------------- tiles
def needed_tiles(lines, band=BAND + 6.0):
    tiles = set()
    for _, l in lines:
        p = _densify(l, 8.0)
        x, y = ll_to_px(p[:, 0], p[:, 1])
        r = band / mpp(float(p[:, 1].mean()))
        for dx in np.arange(-r, r + 1, T / 2.0):
            for dy in np.arange(-r, r + 1, T / 2.0):
                if dx * dx + dy * dy <= (r + T / 2.0) ** 2:
                    tiles.update(zip(((x + dx) // T).astype(int).tolist(), ((y + dy) // T).astype(int).tolist()))
    return tiles


def prefetch(A, tiles, threads=8, log=print):
    todo = [t for t in sorted(tiles) if not os.path.exists(os.path.join(A.dir, "%d_%d.jpg" % t))]
    log("aerial_trees: %d tiles, %d to fetch" % (len(tiles), len(todo)))
    if not todo:
        return
    t0 = time.time()
    done = [0]

    def one(t):
        A.tile(*t)
        A.mem.clear()
        done[0] += 1
        if done[0] % 500 == 0:
            log("  %d / %d (%.0f s)" % (done[0], len(todo), time.time() - t0))
    with ThreadPoolExecutor(threads) as ex:
        list(ex.map(one, todo))


# ----------------------------------------------------------------------------------------------- morphology
def _shift(a, dy, dx, fill=False):
    out = np.full_like(a, fill)
    H, W = a.shape
    ys, yd = (slice(0, H - dy), slice(dy, H)) if dy >= 0 else (slice(-dy, H), slice(0, H + dy))
    xs, xd = (slice(0, W - dx), slice(dx, W)) if dx >= 0 else (slice(-dx, W), slice(0, W + dx))
    out[yd, xd] = a[ys, xs]
    return out


def _win1d(a, r, axis, op):
    """op (np.logical_and / np.logical_or / np.minimum / np.maximum) over the window [i - r, i + r] along axis"""
    if r <= 0:
        return a
    n = 2 * r + 1
    cur, w = a, 1
    fill = op is np.logical_and or op is np.minimum
    fv = (True if a.dtype == bool else a.max()) if fill else (False if a.dtype == bool else a.min())
    while w < n:
        s = min(w, n - w)
        sh = _shift(cur, -s, 0, fv) if axis == 0 else _shift(cur, 0, -s, fv)
        cur = op(cur, sh)
        w += s
    return _shift(cur, r, 0, fv) if axis == 0 else _shift(cur, 0, r, fv)


def erode(m, r):
    return _win1d(_win1d(m, r, 0, np.logical_and), r, 1, np.logical_and)


def dilate(m, r):
    return _win1d(_win1d(m, r, 0, np.logical_or), r, 1, np.logical_or)


def erode_disc(m, r):
    """octagon-ish erosion: alternate plus and square steps of radius 1"""
    for i in range(r):
        if i % 2 == 0:
            m = m & _shift(m, 1, 0) & _shift(m, -1, 0) & _shift(m, 0, 1) & _shift(m, 0, -1)
        else:
            m = erode(m, 1)
    return m


def dilate_disc(m, r):
    return ~erode_disc(~m, r)


def dist_map(m, kmax=24):
    """approximate Euclidean distance (px) to the outside (octagonal steps), capped at kmax"""
    d = np.zeros(m.shape, np.float32)
    cur = m.copy()
    for i in range(kmax):
        if not cur.any():
            break
        d += cur
        cur = (cur & _shift(cur, 1, 0) & _shift(cur, -1, 0) & _shift(cur, 0, 1) & _shift(cur, 0, -1)) if i % 2 == 0 \
            else erode(cur, 1)
    return d


def box_mean(a, r):
    """mean over a (2r+1)^2 window (integral image)"""
    p = np.pad(a.astype(np.float64), ((r + 1, r), (r + 1, r)), mode="edge")
    c = p.cumsum(0).cumsum(1)
    n = 2 * r + 1
    s = c[n:, n:] - c[:-n, n:] - c[n:, :-n] + c[:-n, :-n]
    return (s / (n * n)).astype(np.float32)


def label(mask):
    """8-connected components: (labels int32 (0 = background), n)"""
    H, W = mask.shape
    m = np.pad(mask.astype(np.int8), ((0, 0), (1, 1)))
    d = np.diff(m, axis=1)
    r0, c0 = np.nonzero(d == 1)
    r1, c1 = np.nonzero(d == -1)
    n = len(r0)
    if n == 0:
        return np.zeros((H, W), np.int32), 0
    parent = np.arange(n)

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    rowstart = np.searchsorted(r0, np.arange(H + 1))
    for row in range(1, H):
        a0, a1 = rowstart[row - 1], rowstart[row]
        b0, b1 = rowstart[row], rowstart[row + 1]
        i, j = a0, b0
        while i < a1 and j < b1:
            if c0[i] <= c1[j] and c0[j] <= c1[i]:          # overlap incl. diagonal touch
                ri, rj = find(i), find(j)
                if ri != rj:
                    parent[max(ri, rj)] = min(ri, rj)
            if c1[i] < c1[j]:
                i += 1
            else:
                j += 1
    roots = np.array([find(i) for i in range(n)])
    _, lab = np.unique(roots, return_inverse=True)
    lab = lab + 1
    out = np.zeros(H * W, np.int32)
    lens = c1 - c0
    starts = r0 * W + c0
    idx = np.repeat(starts - np.concatenate([[0], np.cumsum(lens)[:-1]]), lens) + np.arange(lens.sum())
    out[idx] = np.repeat(lab, lens)
    return out.reshape(H, W), int(lab.max())


def outline(mask):
    """outer boundary of a single blob as an (n, 2) array of (col, row) pixel-corner points (Moore tracing on the
    pixel edges), counter-clockwise in image coordinates"""
    H, W = mask.shape
    m = np.pad(mask, 1)
    ys, xs = np.nonzero(m)
    i = np.lexsort((xs, ys))[0]
    y, x = int(ys[i]), int(xs[i])                 # top-left pixel: its top edge is on the outer boundary
    # walk the pixel-edge graph: state = corner (cx, cy) and direction
    start = (x, y)
    pts = [start]
    cx, cy, dx, dy = x, y, 1, 0                   # along the top edge to the right (blob below)

    def inside(px, py):
        return 0 <= py < H + 2 and 0 <= px < W + 2 and m[py, px]
    for _ in range(4 * (H + 2) * (W + 2)):
        cx, cy = cx + dx, cy + dy
        if (cx, cy) == start:
            break
        pts.append((cx, cy))
        # pixels round the corner relative to the heading: left-ahead / right-ahead
        # heading (dx, dy); the blob is on the right hand side (image y down)
        if dx == 1:
            la, ra = (cx, cy - 1), (cx, cy)
        elif dx == -1:
            la, ra = (cx - 1, cy), (cx - 1, cy - 1)
        elif dy == 1:
            la, ra = (cx, cy), (cx - 1, cy)
        else:
            la, ra = (cx - 1, cy - 1), (cx, cy - 1)
        if inside(*la):
            dx, dy = dy, -dx                      # turn left
        elif inside(*ra):
            pass                                  # straight on
        else:
            dx, dy = -dy, dx                      # turn right
    p = np.asarray(pts, float) - 1.0
    return p


def simplify(p, tol):
    """Douglas-Peucker on a closed ring"""
    if len(p) < 4:
        return p
    keep = np.zeros(len(p), bool)
    keep[0] = True
    far = int(np.argmax(((p - p[0]) ** 2).sum(1)))
    keep[far] = True
    stack = [(0, far), (far, len(p))]
    while stack:
        a, b = stack.pop()
        q = p[a:b + 1] if b < len(p) else np.vstack([p[a:], p[:1]])
        if len(q) <= 2:
            continue
        s, e = q[0], q[-1]
        v = e - s
        L = math.hypot(*v)
        if L < 1e-9:
            d = np.hypot(*(q - s).T)
        else:
            d = np.abs(v[0] * (q[:, 1] - s[1]) - v[1] * (q[:, 0] - s[0])) / L
        k = int(np.argmax(d[1:-1])) + 1
        if d[k] > tol:
            keep[a + k] = True
            stack += [(a, a + k), (a + k, b)]
    return p[keep]


# ----------------------------------------------------------------------------------------------- one block
def block_image(A, bx, by):
    """RGB float of the block with margin at half resolution; global z19 px of its (0, 0) corner; valid mask"""
    n = BLOCK + 2 * MARGIN
    img = np.zeros((n * T, n * T, 3), np.uint8)
    ok = np.zeros((n * T, n * T), bool)
    for j in range(n):
        for i in range(n):
            tx, ty = bx * BLOCK - MARGIN + i, by * BLOCK - MARGIN + j
            fn = os.path.join(A.dir, "%d_%d.jpg" % (tx, ty))
            if not os.path.exists(fn):
                continue
            try:
                t = A.tile(tx, ty)
            except Exception:  # noqa  (a broken file)
                t = None
            if t is not None and t.shape[:2] == (T, T):
                img[j * T:(j + 1) * T, i * T:(i + 1) * T] = t
                ok[j * T:(j + 1) * T, i * T:(i + 1) * T] = True
    A.mem.clear()
    f = img.astype(np.float32).reshape(n * T // DS, DS, n * T // DS, DS, 3).mean((1, 3))
    ok = ok.reshape(n * T // DS, DS, n * T // DS, DS).all((1, 3))
    X0, Y0 = (bx * BLOCK - MARGIN) * T, (by * BLOCK - MARGIN) * T
    return f, ok, X0, Y0


def band_masks(lines_px, X0, Y0, W, H, m_px):
    """band (<= BAND m from a centre line) and road (<= 4 m) masks of the block, from the lines in global z19 px"""
    from PIL import Image, ImageDraw
    band = Image.new("L", (W, H), 0)
    road = Image.new("L", (W, H), 0)
    wide = Image.new("L", (W, H), 0)
    db, dr, dw = ImageDraw.Draw(band), ImageDraw.Draw(road), ImageDraw.Draw(wide)
    ww = int(round(22.0 / m_px))
    wb = int(round(2 * BAND / m_px))
    wr = max(1, int(round(8.0 / m_px)))
    pad = BAND / m_px * DS + 10
    for P in lines_px:
        if (P[:, 0].max() < X0 - pad or P[:, 0].min() > X0 + W * DS + pad or
                P[:, 1].max() < Y0 - pad or P[:, 1].min() > Y0 + H * DS + pad):
            continue
        q = [tuple(v) for v in ((P - [X0, Y0]) / DS)]
        db.line(q, fill=255, width=wb, joint="curve")
        dr.line(q, fill=255, width=wr, joint="curve")
        dw.line(q, fill=255, width=ww, joint="curve")
        for v in (q[0], q[-1]):
            rb, rr = wb / 2.0, wr / 2.0
            db.ellipse([v[0] - rb, v[1] - rb, v[0] + rb, v[1] + rb], fill=255)
            dr.ellipse([v[0] - rr, v[1] - rr, v[0] + rr, v[1] + rr], fill=255)
    return np.asarray(band) > 0, np.asarray(road) > 0, np.asarray(wide) > 0


def detect_block(A, bx, by, lines_px, urban, cop=None, debug=None):
    img, ok, X0, Y0 = block_image(A, bx, by)
    H, W = ok.shape
    lon_c, lat_c = px_to_ll(X0 + W * DS / 2.0, Y0 + H * DS / 2.0)
    m_px = mpp(float(lat_c)) * DS
    band, road, wide = band_masks(lines_px, X0, Y0, W, H, m_px)
    if not band.any():
        return [], [], None
    urb = urban.grid(X0, Y0, W, H, DS)
    R, G, B = img[..., 0], img[..., 1], img[..., 2]
    L = (R + G + B) / 3.0
    work = band & ok & ~urb
    core = np.zeros_like(ok)
    c0 = MARGIN * T // DS
    core[c0:H - c0, c0:W - c0] = True
    if (work & core).sum() < 400:
        return [], [], None
    # Copernicus tree cover in 4 px cells: its woods (a WOOD_R opening of >= COP_WOOD %) are the build's already
    f = 4
    Hc, Wc = H // f, W // f
    gy_, gx_ = np.mgrid[0:Hc, 0:Wc]
    tcd_c = cop.tcd(X0 + (gx_ * f + f / 2.0) * DS, Y0 + (gy_ * f + f / 2.0) * DS) if cop is not None else         np.zeros((Hc, Wc), int)
    tcd = np.zeros((H, W), np.int16)
    tcd[:Hc * f, :Wc * f] = np.repeat(np.repeat(tcd_c, f, 0), f, 1)
    rc = max(1, int(round(WOOD_R / m_px / f)))
    cw = tcd_c >= COP_WOOD
    cop_wood_c = dilate_disc(erode_disc(cw, rc), rc + 1)
    # brightness reference: the open ground of the band (outside the Copernicus tree cover)
    op = work & ~road & (tcd < 30)
    if op.sum() < 2000:
        op = work & ~road
    ref = float(np.percentile(L[op], DARK_PCT)) if op.sum() > 400 else float(np.percentile(L[ok], DARK_PCT))
    Ls = box_mean(L, 1)
    green = (G >= R * 0.97) & (G >= B * 1.02) & (L > 12)
    # deep crown shade reads blue-black on these photos: very dark and not reddish counts too
    deep = (Ls < 0.5 * ref) & (G >= R * 0.92) & (L > 8)
    # ... but near the road (11 m: two-lane road 8, its verges) shade on the asphalt is neutral grey: crowns there
    # must be greener than red
    deep &= ~wide | (G >= R + 3)
    D = (Ls < DARK_K * ref) & (green | deep) & ok & ~road
    # local texture (std of brightness over ~1.2 m)
    tex = np.sqrt(np.maximum(box_mean(L * L, 1) - box_mean(L, 1) ** 2, 0))
    # clean: close small gaps, open specks
    D = erode_disc(dilate_disc(D, 1), 1)
    D = dilate_disc(erode_disc(D, 2), 2)
    az, conf = math.radians(SUN_AZ), 0.0
    u = np.array([math.sin(az), -math.cos(az)])
    # the lit half crowns: green texture within ~2.5 m sunwards of the dark blobs
    lit = green & ok & (tex > LIT_TEX) & (Ls < LIT_K * ref) & ~D & ~road
    sun_side = np.zeros_like(D)
    for k in range(1, int(LIT_M / m_px) + 1):
        sun_side |= _shift(D, int(round(-u[1] * k)), int(round(-u[0] * k)))
    C = D | (lit & sun_side)
    C = erode_disc(dilate_disc(C, 1), 1)
    # woods: what survives a WOOD_R opening (in 2 m cells for speed)
    Cc = C[:Hc * f, :Wc * f].reshape(Hc, f, Wc, f).mean((1, 3)) > 0.5
    wood_c = dilate_disc(erode_disc(Cc, rc), rc + 1) | cop_wood_c
    wood = np.zeros_like(C)
    wood[:Hc * f, :Wc * f] = np.repeat(np.repeat(wood_c, f, 0), f, 1)
    Cn = C & ~wood & work
    Dn = D & ~wood & work
    lab, n = label(Cn)
    if n == 0:
        return [], [], dict(az=math.degrees(az), conf=conf, ref=ref)
    area = np.bincount(lab.ravel(), minlength=n + 1) * m_px * m_px
    tex2 = np.sqrt(np.maximum(box_mean(L * L, 2) - box_mean(L, 2) ** 2, 0))
    mtex = np.bincount(lab.ravel(), tex2.ravel(), minlength=n + 1) / np.maximum(area / (m_px * m_px), 1)
    small = (area < MIN_BLOB) | (mtex < TEX_MIN)
    small[0] = True
    Cn &= ~small[lab]
    lab[small[lab]] = 0
    # crowns: distance peaks of the canopy, greedy non-maximum suppression
    dist = dist_map(Cn, 30)
    ds_ = box_mean(dist, 1)
    pk = (dist >= 3) & (ds_ >= _win1d(_win1d(ds_, 2, 0, np.maximum), 2, 1, np.maximum) - 1e-4)
    ys, xs = np.nonzero(pk & core)
    order = np.argsort(-ds_[ys, xs])
    acc = []
    cell = {}
    cs = 8
    for i in order:
        y, x = int(ys[i]), int(xs[i])
        r = float(dist[y, x]) + 0.5
        bad = False
        for gy in range(y // cs - 3, y // cs + 4):
            for gx in range(x // cs - 3, x // cs + 4):
                for (yy, xx, rr) in cell.get((gy, gx), ()):
                    if (yy - y) ** 2 + (xx - x) ** 2 < (0.8 * (r + rr)) ** 2:
                        bad = True
                        break
                if bad:
                    break
            if bad:
                break
        if not bad:
            acc.append((y, x, r))
            cell.setdefault((y // cs, x // cs), []).append((y, x, r))
    # height from the dark blob along the sun azimuth through each crown
    te, se = math.tan(math.radians(SUN_ELEV)), math.sin(math.radians(SUN_ELEV))
    # the shadow may run on over the asphalt (trees south of a road): dark road pixels count there
    SH = D | (wide & (Ls < 0.6 * ref) & ~green)
    stepmax = int(40.0 / m_px)
    trees = []
    peaks_in = {}
    for (y, x, r) in acc:
        def walk(sg):
            k = 0
            while k < stepmax:
                yy = int(round(y + sg * u[1] * (k + 1)))
                xx = int(round(x + sg * u[0] * (k + 1)))
                if not (0 <= yy < H and 0 <= xx < W) or wood[yy, xx] or not (SH[yy, xx] or (sg < 0 and Cn[yy, xx])):
                    break
                k += 1
            return k
        tn, tt = min(walk(-1), int(r + 2.0 / m_px)), walk(+1)
        rm = r * m_px
        ell = (tn + tt + 1) * m_px                       # sun-side crown edge to shadow tip
        # sphere crown of radius r, centre at h - r: its shadow ellipse reaches (h - r)/tan e + r/sin e from the
        # trunk; the blob starts r sunwards of the trunk: ell = r + (h - r)/tan e + r/sin e
        h = rm + max(0.0, ell - rm - rm / se) * te
        if h >= 4.0:                                     # a tree: at least the usual crown / height ratio
            h = max(h, min(TREE_HC * 2 * rm, 22.0))
        h = float(np.clip(h, 1.0, 30.0))
        cy_, cx_ = y - u[1] * (tn - r), x - u[0] * (tn - r)     # crown centre: r from the sun-side edge
        if not (0 <= int(cy_) < H and 0 <= int(cx_) < W) or road[int(cy_), int(cx_)] or not core[int(cy_), int(cx_)]                 or wood[int(cy_), int(cx_)]:
            continue
        trees.append([X0 + (cx_ + 0.5) * DS, Y0 + (cy_ + 0.5) * DS, 2 * rm, h])
        peaks_in.setdefault(int(lab[y, x]), []).append(len(trees) - 1)
    # belts: components that are not one round crown
    belts = []
    in_belt = set()
    near_wood = dilate(wood, int(round(2.0 / m_px)))
    edge_l = np.bincount(lab.ravel(), near_wood.ravel(), minlength=n + 1) > 0
    # mean width of a component: a strip of width w has a mean distance to its edge of w / 4
    mdist = np.bincount(lab.ravel(), dist.ravel(), minlength=n + 1) / np.maximum(
        np.bincount(lab.ravel(), minlength=n + 1), 1)
    # the cast shadow of a wood on the grass beyond it (up to WOOD_SHADOW m along the sun azimuth) is no belt
    shz = np.zeros_like(wood)
    for k in range(1, int(WOOD_SHADOW / m_px) + 1, 2):
        shz |= _shift(wood, int(round(u[1] * k)), int(round(u[0] * k)))
    shz &= ~wood
    in_shz = np.bincount(lab.ravel(), shz.ravel(), minlength=n + 1) / np.maximum(
        np.bincount(lab.ravel(), minlength=n + 1), 1)
    wood_shadow = set(np.nonzero(edge_l & (in_shz > 0.6))[0].tolist())
    for l in range(1, n + 1):
        if area[l] < BELT_MIN or small[l] or l in wood_shadow:
            continue
        # thin strips along a wood edge are its shade on the verge, not a belt (mean width < BELT_EDGE_W)
        if edge_l[l] and 4.0 * mdist[l] * m_px < BELT_EDGE_W:
            continue
        sl = np.nonzero(lab == l)
        y0, y1, x0, x1 = sl[0].min(), sl[0].max(), sl[1].min(), sl[1].max()
        npk = len(peaks_in.get(l, []))
        ext = max(y1 - y0, x1 - x0) * m_px
        if npk <= 1 and ext < 12.0:
            continue
        sub = (lab[y0:y1 + 1, x0:x1 + 1] == l) & core[y0:y1 + 1, x0:x1 + 1]
        if sub.sum() * m_px * m_px < BELT_MIN * 0.5:
            continue
        # 1 m cells for the outline
        g = max(1, int(round(1.0 / m_px)))
        hh, ww = (sub.shape[0] + g - 1) // g, (sub.shape[1] + g - 1) // g
        sp = np.zeros((hh * g, ww * g), bool)
        sp[:sub.shape[0], :sub.shape[1]] = sub
        sc_ = sp.reshape(hh, g, ww, g).mean((1, 3)) >= 0.4
        lb2, n2 = label(sc_)
        hs = [trees[i][3] for i in peaks_in.get(l, [])]
        for l2 in range(1, n2 + 1):
            m2 = lb2 == l2
            if m2.sum() * (g * m_px) ** 2 < BELT_MIN * 0.5:
                continue
            ring = simplify(outline(m2), 0.6 / (g * m_px))
            if len(ring) < 3:
                continue
            P = np.c_[X0 + (x0 + ring[:, 0] * g) * DS, Y0 + (y0 + ring[:, 1] * g) * DS]
            belts.append((P, float(np.median(hs)) if hs else 2.5))
            in_belt.add(l)
    # single trees: every crown outside the belts; inside them only the tall ones (the trees of a row)
    lab_of = {i: l for l, ii in peaks_in.items() for i in ii}
    trees = [t for i, t in enumerate(trees) if lab_of.get(i) not in wood_shadow and
             ((lab_of.get(i) not in in_belt and t[2] >= TREE_MIN_CROWN) or
              (t[3] >= ROW_TREE_H and t[2] >= ROW_TREE_CROWN))]
    info = dict(az=math.degrees(az), conf=conf, ref=ref, n_trees=len(trees), n_belts=len(belts))
    if debug:
        _debug_png(debug, bx, by, img, X0, Y0, work & core, wood, Cn, trees, belts, info)
    return trees, belts, info


def _debug_png(d, bx, by, img, X0, Y0, work, wood, Cn, trees, belts, info):
    from PIL import Image, ImageDraw
    os.makedirs(d, exist_ok=True)
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    ov = np.asarray(im).copy()
    ov[~work] = (ov[~work] * 0.45).astype(np.uint8)
    ov[wood & work] = (ov[wood & work] * 0.6 + np.array([0, 0, 90])).astype(np.uint8)
    im = Image.fromarray(ov)
    dr = ImageDraw.Draw(im)
    for P, h in belts:
        q = [tuple(v) for v in ((P - [X0, Y0]) / DS)]
        dr.line(q + [q[0]], fill=(255, 230, 0), width=2)
    for t in trees:
        cx, cy = (t[0] - X0) / DS, (t[1] - Y0) / DS
        r = t[2] / 2.0 / (mpp(47.08) * DS)
        col = (255, 40, 40) if t[3] >= 5 else (255, 140, 255)
        dr.ellipse([cx - r, cy - r, cx + r, cy + r], outline=col, width=2)
        dr.point((cx, cy), fill=col)
    dr.text((10, 10), "az %.0f conf %.2f ref %.0f" % (info["az"], info["conf"], info["ref"]), fill=(255, 255, 255))
    im.save(os.path.join(d, "b_%d_%d.png" % (bx, by)))


# ----------------------------------------------------------------------------------------------- driver
def run(debug=None, near=None, only_blocks=None, log=print):
    lines = corridor_lines()
    log("aerial_trees: %d lines, %.1f km" % (len(lines), sum(_len_m(l) for _, l in lines) / 1000.0))
    A = aerial.Aerial(None, CACHE, log=log)
    tiles = needed_tiles(lines)
    if not near:
        prefetch(A, tiles, log=log)
    lines_px = []
    for _, l in lines:
        x, y = ll_to_px(l[:, 0], l[:, 1])
        lines_px.append(np.c_[x, y])
    urban = Urban(buildings_px())
    try:
        cop = Cop(lines, log=log)
    except Exception as e:  # noqa
        log("aerial_trees: no Copernicus tree cover (%s) - woods only from the photo" % e)
        cop = None
    blocks = sorted({(tx // BLOCK, ty // BLOCK) for tx, ty in tiles})
    if near:
        want = set()
        for lon, lat in near:
            x, y = ll_to_px(lon, lat)
            want.add((int(x // T) // BLOCK, int(y // T) // BLOCK))
        blocks = [b for b in blocks if b in want]
    if only_blocks:
        blocks = [b for b in blocks if b in only_blocks]
    log("aerial_trees: %d blocks" % len(blocks))
    trees, belts, bh, infos = [], [], [], {}
    t0 = time.time()
    for i, (bx, by) in enumerate(blocks):
        tr, be, info = detect_block(A, bx, by, lines_px, urban, cop=cop, debug=debug)
        trees += tr
        for P, h in be:
            belts.append(P)
            bh.append(h)
        if info:
            infos["%d_%d" % (bx, by)] = info
            if near:
                log("  block %d_%d: %s" % (bx, by, {k: (round(v, 2) if isinstance(v, float) else v) for k, v in info.items()}))
        if (i + 1) % 25 == 0:
            log("  block %d / %d: %d trees, %d belts (%.0f s)" % (i + 1, len(blocks), len(trees), len(belts),
                                                                time.time() - t0))
    return trees, belts, bh, infos


def to_json(trees, belts, bh, infos, path=OUT):
    tr = np.asarray(trees, float).reshape(-1, 4)
    lon, lat = px_to_ll(tr[:, 0], tr[:, 1])
    tcd = _tcd(lon, lat)
    out = {"trees": [[round(float(a), 7), round(float(b), 7), round(float(c), 1), round(float(d), 1)]
                     for a, b, c, d in zip(lon, lat, tr[:, 2], tr[:, 3])],
           "belts": [], "belt_h": [round(float(h), 1) for h in bh],
           "trees_tcd": [int(v) for v in tcd],
           "meta": dict(source="Bing aerial z19 (measured only), aerial_trees.py", band_m=BAND, sun_elev=SUN_ELEV,
                        dark_k=DARK_K, wood_r=WOOD_R, made=time.strftime("%Y-%m-%d %H:%M"),
                        blocks=infos)}
    for P in belts:
        a, b = px_to_ll(P[:, 0], P[:, 1])
        out["belts"].append([[round(float(x), 7), round(float(y), 7)] for x, y in zip(a, b)])
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    os.replace(tmp, path)
    return out


def _tcd(lon, lat):
    """Copernicus 10 m tree cover at the points (0-100; -1 where unknown)"""
    if len(lon) == 0:
        return np.zeros(0, int)
    try:
        from pyproj import Transformer
        import copernicus_trees as CT
        tr = Transformer.from_crs(4326, TC.CRS, always_xy=True)
        X, Y = tr.transform(lon, lat)
        X, Y = np.asarray(X), np.asarray(Y)
        cop = CT.fetch(X.min() - 50, Y.min() - 50, X.max() + 50, Y.max() + 50, log=lambda *a: None)
        t, _ = CT.sampler(cop)(X, Y)
        return np.asarray(t, int)
    except Exception as e:  # noqa
        print("aerial_trees: no Copernicus tree cover (%s)" % e)
        return np.full(len(lon), -1, int)


if __name__ == "__main__":
    args = sys.argv[1:]
    debug = None
    near = []
    if "--debug" in args:
        debug = args[args.index("--debug") + 1]
    i = 0
    while i < len(args):
        if args[i] == "--near":
            a, b = args[i + 1].split(",")
            near.append((float(a), float(b)))
            i += 1
        i += 1
    if "--prefetch" in args:
        L = corridor_lines()
        A = aerial.Aerial(None, CACHE)
        prefetch(A, needed_tiles(L))
        sys.exit(0)
    tr, be, bh, inf = run(debug=debug, near=near or None)
    if near:
        print("aerial_trees: %d trees, %d belts (test blocks, not written)" % (len(tr), len(be)))
    else:
        o = to_json(tr, be, bh, inf)
        print("aerial_trees: %d trees, %d belts -> %s" % (len(o["trees"]), len(o["belts"]), OUT))
