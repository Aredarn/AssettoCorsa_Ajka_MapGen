"""
landuse_build.py - turns the real land use (landuse.py, OpenStreetMap) into track content. numpy only.

  prepare()          class / field rasters in local metres, crop + row direction per field
  boundary_points()  extra terrain points along the land-use borders so material edges follow them
  classify()         terrain material index per triangle
  crop_cards()       the first rows of maize / sunflower / wheat seen from the road (alpha cards)
  vegetation()       orchards, scrub, hedges, tree rows, mapped single trees, field-edge bushes and
                     solitary meadow trees -> extra trees (x, y, scale, sprite key)
"""
import math
import numpy as np

import landuse as LU

# terrain material slots after the four existing ones (0 grass, 1 forest floor, 2 rock, 3 canopy)
MATS = ["terrain_meadow", "terrain_alfalfa",
        "terrain_wheat_u", "terrain_wheat_v", "terrain_stubble_u", "terrain_stubble_v",
        "terrain_maize_u", "terrain_maize_v", "terrain_sunfl_u", "terrain_sunfl_v",
        "terrain_plowed_u", "terrain_plowed_v"]
BASE = 4
IDX = {m: BASE + i for i, m in enumerate(MATS)}
CROP_MAT = {"wheat": "terrain_wheat", "stubble": "terrain_stubble", "maize": "terrain_maize",
            "sunflower": "terrain_sunfl", "plowed": "terrain_plowed"}

# crops with standing plants tall enough to be modelled next to the road: card texture, height (m)
CARDS = {"maize": ("crop_maize", 2.5), "sunflower": ("crop_sunfl", 2.0), "wheat": ("crop_wheat", 1.0)}


def prepare(data, to_m, ox, oy, x0, y0, x1, y1, res=4.0):
    polys = LU.polygons(data)
    cls, fid, fields = LU.rasterize(polys, to_m, ox, oy, x0, y0, x1, y1, res)
    # row direction per field: along the long axis of its outline (rows usually follow the long side)
    by_id = {p["id"]: p for p in polys}
    for f in fields:
        p = by_id[f["id"]]
        ring = max((g for r, g in p["rings"] if r == "outer"), key=len)
        X, Y = to_m.transform(ring[:, 0], ring[:, 1])
        P = np.c_[np.asarray(X), np.asarray(Y)]
        P = P - P.mean(0)
        w, v = np.linalg.eigh(P.T @ P)
        ax = v[:, np.argmax(w)]
        # 'u' textures have rows running north-south (along V), 'v' rows east-west
        f["orient"] = "u" if abs(ax[1]) >= abs(ax[0]) else "v"
        f["mat"] = IDX["%s_%s" % (CROP_MAT[f["crop"]], f["orient"])] if f["crop"] in CROP_MAT else IDX["terrain_alfalfa"]
    try:
        fid, fields = _photo_crops(cls, fid, fields, to_m, ox, oy, x0, y0, res)
    except Exception as e:  # noqa
        print("[track] land use: crops from the aerial photo skipped:", e)
    # OSM leaf_type of the woods: 0 untagged, 1 broadleaved, 2 needleleaved, 3 mixed
    from PIL import Image, ImageDraw
    leaf = Image.new("L", (cls.shape[1], cls.shape[0]), 0)
    dl = ImageDraw.Draw(leaf)
    code = {"broadleaved": 1, "needleleaved": 2, "mixed": 3}
    for p in polys:
        lt = code.get(p["tags"].get("leaf_type"))
        if p["cls"] != LU.FOREST or not lt:
            continue
        for r, g in p["rings"]:
            X, Y = to_m.transform(g[:, 0], g[:, 1])
            pts = list(zip(((np.asarray(X) - ox - x0) / res).tolist(), ((np.asarray(Y) - oy - y0) / res).tolist()))
            if len(pts) >= 3:
                dl.polygon(pts, fill=lt if r == "outer" else 0)
    return dict(cls=cls, fid=fid, fields=fields, x0=x0, y0=y0, res=res, polys=polys, leaf=np.asarray(leaf).copy())


def _photo_crops(cls, fid, fields, to_m, ox, oy, x0, y0, res, step=2, win=5):
    """what grows on each field as the aerial photo shows it (the driver, v80: "the landscapes must match 1:1";
    the crop was a random pick per OSM field, and one OSM field often holds several parcels). The photo's colour on
    an 8 m grid (low-zoom Bing tiles - only the colour is measured), smoothed by a majority over 40 m, splits every
    field into its green / ripe / stubble / ploughed parcels."""
    import os
    import aerial as AE
    import trackcfg as TC_
    from pyproj import Transformer
    H, W = fid.shape
    sub = fid[::step, ::step]
    iy, ix = np.nonzero(sub >= 0)
    if not len(iy):
        return fid, fields
    to_ll = Transformer.from_crs(__import__("trackcfg").CRS, 4326, always_xy=True)
    xs = x0 + (ix * step + step / 2.0) * res + ox
    ys = y0 + (iy * step + step / 2.0) * res + oy
    lo, la = to_ll.transform(xs, ys)
    rgb = AE.low_sample(TC_.CACHE, np.asarray(lo), np.asarray(la))
    r, g, b = rgb[:, 0], rgb[:, 1], rgb[:, 2]
    exg, lum = 2 * g - r - b, (r + g + b) / 3
    # 0 green (meadow-like crop), 1 dark green (maize), 2 ripening / mixed (wheat), 3 stubble, 4 ploughed
    c = np.full(len(r), 2, np.int64)
    c[exg >= 30] = 0
    c[(exg >= 30) & (lum < 55)] = 1
    low = exg < 15
    c[low & (lum >= 100)] = 3
    c[low & (lum < 100) & (r - g > -5)] = 4
    c[~np.isfinite(lum)] = 2
    K = 5
    grid = np.full(sub.shape, -1, np.int64)
    grid[iy, ix] = c
    # majority over a win x win window (counts per class by summed-area tables)
    best, bestn = np.full(sub.shape, -1, np.int64), np.full(sub.shape, -1.0)
    h = win // 2
    for k in range(K):
        a = (grid == k).astype(np.float32)
        S = np.pad(a, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
        yy, xx = np.arange(a.shape[0]), np.arange(a.shape[1])
        y0_, y1_ = np.clip(yy - h, 0, a.shape[0]), np.clip(yy + h + 1, 0, a.shape[0])
        x0_, x1_ = np.clip(xx - h, 0, a.shape[1]), np.clip(xx + h + 1, 0, a.shape[1])
        cnt = S[y1_][:, x1_] - S[y0_][:, x1_] - S[y1_][:, x0_] + S[y0_][:, x0_]
        better = cnt > bestn
        best[better], bestn[better] = k, cnt[better]
    best[grid < 0] = -1
    full = np.repeat(np.repeat(best, step, 0), step, 1)[:H, :W]
    crop_of = {0: "alfalfa", 1: "maize", 2: "wheat", 3: "stubble", 4: "plowed"}
    new_fields, remap = [], {}
    fid_new = np.full_like(fid, -1)
    m = fid >= 0
    pair = fid[m] * K + np.where(full[m] >= 0, full[m], 2)
    uniq, inv = np.unique(pair, return_inverse=True)
    for j, pk in enumerate(uniq):
        f0 = fields[int(pk // K)]
        crop = crop_of[int(pk % K)]
        nf = dict(f0, crop=crop)
        nf["mat"] = IDX["%s_%s" % (CROP_MAT[crop], nf["orient"])] if crop in CROP_MAT else IDX["terrain_alfalfa"]
        new_fields.append(nf)
    fid_new[m] = inv
    from collections import Counter
    cc = Counter(crop_of[int(k % K)] for k in uniq)
    print("[track] land use: %d OSM fields -> %d parcels from the aerial photo's colours (%s)" % (
        len(fields), len(new_fields), ", ".join("%s %d" % kv for kv in cc.most_common())))
    return fid_new, new_fields


def conifer_share(lu, px, py):
    """probability that a forest tree here is a conifer, from the OSM leaf_type (Bakony woods are mostly beech,
    hornbeam and oak; untagged woods get only the odd spruce / pine)"""
    leaf = lu["leaf"]
    ix = np.clip(((np.asarray(px) - lu["x0"]) / lu["res"]).astype(np.int64), 0, leaf.shape[1] - 1)
    iy = np.clip(((np.asarray(py) - lu["y0"]) / lu["res"]).astype(np.int64), 0, leaf.shape[0] - 1)
    return np.array([0.03, 0.01, 0.85, 0.40])[leaf[iy, ix]]


def sample(lu, px, py):
    cls, fid, res = lu["cls"], lu["fid"], lu["res"]
    ix = np.clip(((np.asarray(px) - lu["x0"]) / res).astype(np.int64), 0, cls.shape[1] - 1)
    iy = np.clip(((np.asarray(py) - lu["y0"]) / res).astype(np.int64), 0, cls.shape[0] - 1)
    return cls[iy, ix], fid[iy, ix]


def sample_raster(lu, grid, px, py):
    ix = np.clip(((np.asarray(px) - lu["x0"]) / lu["res"]).astype(np.int64), 0, grid.shape[1] - 1)
    iy = np.clip(((np.asarray(py) - lu["y0"]) / lu["res"]).astype(np.int64), 0, grid.shape[0] - 1)
    return grid[iy, ix]


def cover_trees(lu, near_dist, hw, bld_mask=None, max_dist=380.0, cell=7.0, seed=17):
    """trees outside the mapped woods where the Copernicus 10 m tree cover says there are trees: tree groups in
    meadows, tree rows along fields and streams, village garden and street trees. bld_mask (same grid as the
    land use, True = building or 2 m around it) keeps them off houses. Returns [(x, y, scale, key)]"""
    if "tcd" not in lu:
        return []
    rng = np.random.default_rng(seed)
    cls, res = lu["cls"], lu["res"]
    s = max(1, int(round(cell / res)))
    sub_t = lu["tcd"][::s, ::s].astype(np.float32)
    sub_c = cls[::s, ::s]
    ok = (sub_t >= 30) & ~np.isin(sub_c, [LU.FOREST, LU.FIELD, LU.BARE, LU.WET])
    # village gardens: fruit / walnut / ornamental trees even where the 10 m cover map misses them (Zirc, villages)
    garden = (sub_c == LU.VILLAGE) & (rng.random(sub_t.shape) < 0.16)
    ok_garden = garden & ~ok
    if bld_mask is not None:
        ok &= ~bld_mask[::s, ::s]
    ok &= rng.random(sub_t.shape) < (sub_t / 100.0) * 0.75
    ok |= ok_garden & (~bld_mask[::s, ::s] if bld_mask is not None else True)
    iy, ix = np.nonzero(ok)
    px = lu["x0"] + (ix * s + 0.5) * res + rng.uniform(-cell / 2, cell / 2, len(ix))
    py = lu["y0"] + (iy * s + 0.5) * res + rng.uniform(-cell / 2, cell / 2, len(iy))
    d = near_dist(np.c_[px, py])
    keep = (d > hw + 7.0) & (d < max_dist)
    out = []
    for x_, y_, c_ in zip(px[keep], py[keep], sub_c[iy[keep], ix[keep]]):
        if c_ == LU.VILLAGE and rng.random() < 0.35:
            out.append((x_, y_, rng.uniform(0.95, 1.2), "broad_a"))      # fruit tree in a garden
        else:
            out.append((x_, y_, rng.uniform(0.42, 0.75), None))          # walnut / oak / ash / lime
    return out


def boundary_points(lu, spacing=6.0):
    """pixel centres on a border between two classes or two fields, thinned to ~one per spacing"""
    c = lu["cls"].astype(np.int64) * 100000 + (lu["fid"] + 1)
    edge = np.zeros(c.shape, bool)
    edge[:, 1:] |= c[:, 1:] != c[:, :-1]
    edge[1:, :] |= c[1:, :] != c[:-1, :]
    iy, ix = np.nonzero(edge)
    px = lu["x0"] + (ix + 0.5) * lu["res"]
    py = lu["y0"] + (iy + 0.5) * lu["res"]
    key = np.floor(np.c_[px, py] / spacing).astype(np.int64)
    _, ui = np.unique(key, axis=0, return_index=True)
    return np.c_[px[ui], py[ui]]


def classify(lu, cen, cdk, hw, verge):
    """terrain material index per triangle centre (forest / rock / canopy are decided by the caller)"""
    c, f = sample(lu, cen[:, 0], cen[:, 1])
    out = np.full(len(cen), IDX["terrain_meadow"], np.int64)          # unmapped, meadow, scrub, orchard, wet
    out[c == LU.VILLAGE] = 0                                         # lawns and gardens: mown grass
    fm = np.array([fl["mat"] for fl in lu["fields"]] + [IDX["terrain_meadow"]], np.int64)
    isf = (c == LU.FIELD) & (f >= 0)
    out[isf] = fm[f[isf]]
    out[c == LU.BARE] = 2
    out[cdk < hw + verge] = 0                                        # the mown roadside verge
    return out, c == LU.FOREST


def crop_cards(lu, x, y, nx, ny, tx, ty, hw, step, kd_find, ground, verge, max_dist=45.0, every_m=2.0,
               layers=(0.25, 0.95, 1.75, 2.7), clear=()):
    """vertical alpha cards for the front rows of tall crops facing the road.
    Returns {card_key: (V, F, UV)}"""
    N = len(x)
    stride = max(1, int(round(every_m / step)))
    idx = np.arange(0, N, stride)
    crop_of_fid = np.array([fl["crop"] for fl in lu["fields"]] + ["none"])
    out = {}
    for side in (1.0, -1.0):
        # first crop cell outwards from the verge, per road sample
        hits = []
        for i in idx:
            found = None
            if any(math.hypot(x[i] - c_[0], y[i] - c_[1]) < c_[2] for c_ in clear):   # v101: a bridge's grass banks
                hits.append(None)
                continue
            for d in np.arange(hw + verge, hw + max_dist, 1.0):
                px, py = x[i] + side * nx[i] * d, y[i] + side * ny[i] * d
                c, f = sample(lu, px, py)
                c, f = int(c), int(f)
                if c == LU.FIELD and f >= 0:
                    if crop_of_fid[f] in CARDS:
                        _, _, dd = kd_find((px, py, 0.0))
                        if dd > d - 1.5:                  # this side of the road, not another road arm
                            found = (d, f)
                    break
                if c in (LU.FOREST, LU.VILLAGE, LU.BARE):
                    break
            hits.append(found)
        # join consecutive hits on the same field into card strips
        for k in range(len(idx) - 1):
            a, b = hits[k], hits[k + 1]
            if a is None or b is None or a[1] != b[1] or abs(a[0] - b[0]) > 3.0:
                continue
            crop = crop_of_fid[a[1]]
            key, h = CARDS[crop]
            ia, ib = idx[k], idx[k + 1]
            buf = out.setdefault(key, [[], [], [], 0])
            for li, off in enumerate(layers):
                if crop == "wheat" and li > 1:
                    continue                                   # low crop: two rows are enough
                da, db = a[0] + off, b[0] + off
                pa = (x[ia] + side * nx[ia] * da, y[ia] + side * ny[ia] * da)
                pb = (x[ib] + side * nx[ib] * db, y[ib] + side * ny[ib] * db)
                za, zb = ground(*pa) - 0.12, ground(*pb) - 0.12
                hh = h * (1.0 if li == 0 else 1.0 + 0.04 * li)
                L = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
                u0 = ((ia * step) % 40.0 + 0.37 * li) / 4.0     # continuous along the road, shifted per layer
                u1 = u0 + L / 4.0
                V = [(pa[0], pa[1], za), (pb[0], pb[1], zb), (pb[0], pb[1], zb + hh), (pa[0], pa[1], za + hh)]
                o = buf[3]
                buf[0] += V
                buf[1] += [(o, o + 1, o + 2), (o, o + 2, o + 3), (o, o + 2, o + 1), (o, o + 3, o + 2)]
                buf[2] += [(u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0)]
                buf[3] += 4
    return {k: (np.array(v[0], float), np.array(v[1], np.int64), np.array(v[2], float)) for k, v in out.items()}


def vegetation(lu, data, to_m, ox, oy, near_dist, hw, max_dist=500.0, seed=5, cap=45000, shrub_h=None, invent=True):
    """extra trees and bushes on open land. near_dist(px,py) -> distance to the road centre line (vector).
    Returns list of (x, y, scale, sprite_key or None)."""
    rng = np.random.default_rng(seed)
    cls, res = lu["cls"], lu["res"]
    H, W = cls.shape
    pts, kinds = [], []

    def grid_cells(mask, cell, jitter, kind):
        iy, ix = np.nonzero(mask[::max(1, int(cell / res)), ::max(1, int(cell / res))])
        s = max(1, int(cell / res))
        px = lu["x0"] + (ix * s + 0.5) * res + rng.uniform(-jitter, jitter, len(ix))
        py = lu["y0"] + (iy * s + 0.5) * res + rng.uniform(-jitter, jitter, len(iy))
        pts.append(np.c_[px, py])
        kinds.extend([kind] * len(px))

    # orchards: trees in a 6 m grid
    grid_cells(cls == LU.ORCHARD, 6.0, 0.6, "orchard")
    # scrub: dense bushes, ~1 per 40 m2, with gaps
    m = (cls == LU.SCRUB) & (rng.random(cls.shape) < 0.42)
    grid_cells(m, res, res * 0.5, "bush")
    # meadows and unmapped open land: a solitary tree every few hectares, a few bushes
    open_ = (cls == LU.MEADOW) | (cls == LU.UNMAPPED)
    if invent:                      # without real tree-cover data: scatter a few (with it: cover_trees() places them)
        grid_cells(open_ & (rng.random(cls.shape) < 0.0035), res, res * 0.5, "solitary")
        grid_cells(open_ & (rng.random(cls.shape) < 0.010), res, res * 0.5, "bush")
    # field and meadow borders: hedgerow bushes and the odd tree (not inside villages or forest)
    bp = boundary_points(lu, spacing=7.0)
    c_b, _ = sample(lu, bp[:, 0], bp[:, 1])
    okb = np.isin(c_b, [LU.FIELD, LU.MEADOW, LU.UNMAPPED, LU.SCRUB])
    bp = bp[okb]
    r = rng.random(len(bp))
    if not invent:
        r = r + 0.15                # fewer invented hedgerow bushes: the real ones come from the tree cover map
    pts.append(bp[r < 0.22]); kinds += ["bush"] * int((r < 0.22).sum())
    pts.append(bp[(r >= 0.22) & (r < 0.27)]); kinds += ["solitary"] * int(((r >= 0.22) & (r < 0.27)).sum())
    # mapped hedges, tree rows and single trees
    L, T = LU.lines(data)
    for kind, ll in L:
        X, Y = to_m.transform(ll[:, 0], ll[:, 1])
        P = np.c_[np.asarray(X) - ox, np.asarray(Y) - oy]
        seg = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        sp = 2.6 if kind == "hedge" else 8.5
        t = np.arange(rng.uniform(0, sp), seg[-1], sp)
        q = np.c_[np.interp(t, seg, P[:, 0]), np.interp(t, seg, P[:, 1])] + rng.normal(0, 0.4, (len(t), 2))
        pts.append(q)
        kinds += ["bush" if kind == "hedge" else "row"] * len(q)
    if len(T):
        X, Y = to_m.transform(T[:, 0], T[:, 1])
        pts.append(np.c_[np.asarray(X) - ox, np.asarray(Y) - oy])
        kinds += ["single"] * len(T)
    if not pts:
        return []
    P = np.vstack(pts)
    kinds = np.array(kinds)
    d = near_dist(P)
    keep = (d > hw + 9.0) & (d < max_dist)
    # bushes and orchards only matter up close; solitary / row trees are seen from further away
    keep &= ~np.isin(kinds, ["bush", "orchard"]) | (d < 320.0)
    P, kinds, d = P[keep], kinds[keep], d[keep]
    if len(P) > cap:                                    # thin the far ones first
        order = np.argsort(d)[:cap]
        P, kinds = P[order], kinds[order]
    out = []
    for (px, py), k in zip(P, kinds):
        if k == "orchard":
            out.append((px, py, rng.uniform(0.95, 1.2), "broad_a"))           # 4.6 m fruit tree
        elif k == "bush":
            if shrub_h:                                                      # trunk-less shrub, 2.2 - 4 m
                out.append(_shrub(rng, px, py, rng.uniform(1.4, 3.2), shrub_h, MANTLE_KEYS))
            else:
                out.append((px, py, rng.uniform(0.50, 0.80), "broad_a"))      # 2.3 - 3.7 m bush
        elif k == "row":
            out.append((px, py, rng.uniform(0.40, 0.62), None))               # 10 - 15 m roadside / field trees
        else:                                                                # solitary or mapped single tree
            out.append((px, py, rng.uniform(0.45, 0.75), None))
    return out


SHRUB_KEYS = ("shrub_a", "shrub_b", "shrub_c")                 # cut from the broadleaf tree crowns (sprite_grade.py)
MANTLE_KEYS = ("bush_a", "bush_a", "shrub_a", "shrub_c")   # shrub_03 (bush_b) is too sparse to read       # forest edge: Poly Haven shrub clumps + crown shrubs
FLOOR_KEYS = ("fern_a", "nettle_a", "tallgrass_a")             # forest floor / verge fringe (render_plant_sprites.py)
ALL_KEYS = SHRUB_KEYS + ("bush_a", "bush_b") + FLOOR_KEYS


def _shrub(rng, px, py, h, shrub_h, keys=SHRUB_KEYS):
    keys = [k for k in keys if k in shrub_h] or [k for k in SHRUB_KEYS if k in shrub_h]
    k = keys[int(rng.integers(len(keys)))]
    return (px, py, h / shrub_h[k], k)


def forest_edge(lu, x, y, nx, ny, tx, ty, hw, near_dist, step, shrub_h, setback=4.0, max_dist=120.0,
                understory_m=35.0, far_edges_m=260.0, seed=11):
    """the shrub layer of the Bakony forests, as seen from road 8301 (Street View / Mapillary):
      * mantle: scattered hazel / hornbeam / bramble clumps at the forest edge facing the road, 1-4 m, with
        gaps (Street View 2024: trunks stay visible; the earlier solid 3-8 m wall looked fake)
      * understory: low ferns / brambles / seedlings 0.6-1.6 m under the trees near the road
      * other forest edges (towards fields and meadows) further out: one shrub row
    shrub_h: sprite key -> sprite height in m. Returns [(x, y, scale, key)]."""
    rng = np.random.default_rng(seed)
    out = []
    N = len(x)
    idx = np.arange(0, N, max(1, int(round(2.4 / step))))
    cls = lu["cls"]
    for side in (1.0, -1.0):
        first = np.full(len(idx), np.nan)
        for d in np.arange(hw + setback, hw + max_dist, 1.5):
            todo = np.isnan(first)
            if not todo.any():
                break
            px = x[idx] + side * nx[idx] * d
            py = y[idx] + side * ny[idx] * d
            c, _ = sample(lu, px, py)
            first[todo & (c == LU.FOREST)] = d
        ok = ~np.isnan(first)
        ii, dd = idx[ok], first[ok]
        # fringe where the mown verge meets the wood: nettles and long grass, every ~2.4 m with gaps
        m = rng.random(len(ii)) < 0.65
        i_, d_ = ii[m], dd[m] - rng.uniform(0.2, 1.2, m.sum())
        a_ = rng.uniform(-1.1, 1.1, m.sum())
        px = x[i_] + side * nx[i_] * d_ + tx[i_] * a_
        py = y[i_] + side * ny[i_] * d_ + ty[i_] * a_
        for p_x, p_y in zip(px, py):
            out.append(_shrub(rng, p_x, p_y, rng.uniform(0.6, 1.25), shrub_h, ("nettle_a", "tallgrass_a")))
        for off, prob, h0, h1 in ((0.9, 0.45, 1.0, 2.8), (3.0, 0.2, 2.0, 4.0)):
            m = rng.random(len(ii)) < prob
            i_, d_ = ii[m], dd[m] + off + rng.uniform(-0.6, 0.6, m.sum())
            a_ = rng.uniform(-1.1, 1.1, m.sum())
            px = x[i_] + side * nx[i_] * d_ + tx[i_] * a_
            py = y[i_] + side * ny[i_] * d_ + ty[i_] * a_
            dn = near_dist(np.c_[px, py])
            keep = dn > d_ - 1.0                                   # not across another arm of the road
            for p_x, p_y in zip(px[keep], py[keep]):
                out.append(_shrub(rng, p_x, p_y, rng.uniform(h0, h1), shrub_h, MANTLE_KEYS))
    n_mantle = len(out)
    # understory: jittered 7 m grid inside the forest near the road
    res = lu["res"]
    s = max(1, int(round(6.0 / res)))
    iy, ix = np.nonzero(cls[::s, ::s] == LU.FOREST)
    px = lu["x0"] + (ix * s + 0.5) * res + rng.uniform(-3.0, 3.0, len(ix))
    py = lu["y0"] + (iy * s + 0.5) * res + rng.uniform(-3.0, 3.0, len(iy))
    dn = near_dist(np.c_[px, py])
    keep = (dn > hw + 6.0) & (dn < hw + understory_m) & (rng.random(len(px)) < 0.7)
    for p_x, p_y in zip(px[keep], py[keep]):
        if rng.random() < 0.8:                                              # ferns and nettles
            out.append(_shrub(rng, p_x, p_y, rng.uniform(0.45, 1.1), shrub_h, ("fern_a", "fern_a", "nettle_a")))
        else:                                                               # young beech / hornbeam
            out.append(_shrub(rng, p_x, p_y, rng.uniform(1.2, 2.6), shrub_h, MANTLE_KEYS))
    n_under = len(out) - n_mantle
    # forest edges towards open land, further from the road
    f = cls == LU.FOREST
    edge = np.zeros(f.shape, bool)
    edge[:, 1:] |= f[:, 1:] != f[:, :-1]
    edge[1:, :] |= f[1:, :] != f[:-1, :]
    edge &= f
    iy, ix = np.nonzero(edge)
    px = lu["x0"] + (ix + 0.5) * res
    py = lu["y0"] + (iy + 0.5) * res
    key = np.floor(np.c_[px, py] / 3.5).astype(np.int64)
    _, ui = np.unique(key, axis=0, return_index=True)
    px, py = px[ui] + rng.uniform(-1, 1, len(ui)), py[ui] + rng.uniform(-1, 1, len(ui))
    dn = near_dist(np.c_[px, py])
    keep = (dn > hw + max_dist * 0.5) & (dn < far_edges_m) & (rng.random(len(px)) < 0.4)
    for p_x, p_y in zip(px[keep], py[keep]):
        out.append(_shrub(rng, p_x, p_y, rng.uniform(3.5, 7.0), shrub_h))
    n_far = len(out) - n_mantle - n_under
    return out, dict(mantle=n_mantle, understory=n_under, far_edges=n_far)


def stats(lu, cen, cdk, radius):
    c, _ = sample(lu, cen[:, 0], cen[:, 1])
    m = cdk < radius
    return {LU.NAMES[k]: round(100.0 * float(np.mean(c[m] == k)), 1) for k in range(len(LU.NAMES))}


def roadside_hedges(specs, x, y, nx, ny, tx, ty, s_arc, hwv, ok_mask, shrub_h, d0, seed=11):
    """the scrub hedge that lines lowland country roads beyond the ditch (blackthorn, dog rose, elder, with young
    trees growing through it). Satellite tree-cover maps do not see these 3-8 m wide strips, so where they stand
    comes from a Street View survey of the road (trackcfg "hedges": (km from, km to, 'L' | 'R' | 'B', density)).
    ok_mask (N, 2) bool, column 0 = right side, 1 = left: False at side-road mouths, bridges, bus stops, villages.
    Returns extra-tree tuples (x, y, scale, sprite key or None)."""
    rng = np.random.default_rng(seed)
    N = len(x)
    out = []
    for km0, km1, side, dens in specs:
        s0, s1 = km0 * 1000.0, min(km1 * 1000.0, float(s_arc[-1]))
        for sd in ((1.0, -1.0) if side == "B" else ((1.0,) if side == "L" else (-1.0,))):
            col = 1 if sd > 0 else 0
            ph1, ph2 = rng.uniform(0, 6.28, 2)
            pos = s0 + rng.uniform(0, 2.0)
            while pos < s1:
                i = min(int(np.searchsorted(s_arc, pos)), N - 1)
                pos += rng.uniform(0.9, 1.9)
                if ok_mask is not None and not ok_mask[i, col]:
                    continue
                if dens < 0.98 and (math.sin(pos / 23.0 + ph1) + math.sin(pos / 61.0 + ph2)) / 2 > 2 * dens - 1:
                    continue                                       # patchy side: clumps with gaps
                r = rng.random()
                al = rng.uniform(-0.8, 0.8)
                if r < 0.62:                                       # the front of the hedge: dense shrubs
                    off = hwv[i] + d0 + abs(rng.normal(0, 1.1))
                    h = rng.uniform(1.8, 3.6)
                elif r < 0.86:                                     # taller scrub behind
                    off = hwv[i] + d0 + rng.uniform(1.5, 5.0)
                    h = rng.uniform(3.0, 5.2)
                else:                                              # a young tree in the hedge, 6-11 m
                    off = hwv[i] + d0 + rng.uniform(1.5, 6.0)
                    out.append((x[i] + sd * nx[i] * off + tx[i] * al, y[i] + sd * ny[i] * off + ty[i] * al,
                                rng.uniform(0.24, 0.44), None))
                    continue
                out.append(_shrub(rng, x[i] + sd * nx[i] * off + tx[i] * al, y[i] + sd * ny[i] * off + ty[i] * al,
                                  h, shrub_h, MANTLE_KEYS))
    return out


def street_mantle(lu, ways, edge_dist, shrub_h, step=2.2, max_dist=35.0, seed=23):
    """the forest edge along the open world's country roads (the driver, v80, Mapillary: where a wood meets the
    road it is a dense green wall from the ground up - hazel, hornbeam, bramble - not bare trunks over brown floor).
    For every country road (w["rural"]) both sides: the first cell of the tree cover (>= 35 %) within max_dist m;
    tall grass and nettles in front of it, then two rows of 1.5-5 m shrubs. -> [(x, y, scale, key)]"""
    rng = np.random.default_rng(seed)
    out = []
    tcd = lu.get("tcd")
    if tcd is None:
        return out
    for w in ways:
        if not w.get("rural") or len(w["P"]) < 3:
            continue
        P = np.asarray(w["P"], float)
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        s = np.arange(1.0, L[-1], step)
        C = np.c_[np.interp(s, L, P[:, 0]), np.interp(s, L, P[:, 1])]
        T = np.gradient(C, axis=0)
        T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
        N = np.c_[-T[:, 1], T[:, 0]]
        half = w["w"] / 2
        for side in (1.0, -1.0):
            first = np.full(len(C), np.nan)
            for d in np.arange(half + 1.5, half + max_dist, 1.5):
                todo = np.isnan(first)
                if not todo.any():
                    break
                Q = C + N * side * d
                first[todo & (sample_raster(lu, tcd, Q[:, 0], Q[:, 1]) >= 35)] = d
            ok = np.nonzero(~np.isnan(first))[0]
            for k in ok:
                d0 = max(first[k] - 1.0, half + 1.6)
                for off, prob, h0, h1, keys in ((-0.6, 0.55, 0.6, 1.3, ("nettle_a", "tallgrass_a")),
                                                (0.6, 0.8, 1.5, 3.2, MANTLE_KEYS),
                                                (2.4, 0.65, 2.5, 5.0, MANTLE_KEYS)):
                    if rng.random() > prob:
                        continue
                    q = C[k] + N[k] * side * (d0 + off + rng.uniform(-0.5, 0.5)) + T[k] * rng.uniform(-1.1, 1.1)
                    if edge_dist(float(q[0]), float(q[1])) < 1.2:
                        continue
                    out.append(_shrub(rng, q[0], q[1], rng.uniform(h0, h1), shrub_h, keys))
    return out
