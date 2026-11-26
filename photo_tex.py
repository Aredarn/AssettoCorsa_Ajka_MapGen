"""
photo_tex.py - builds the road and ground textures from the Poly Haven (CC0) photo scans that
fetch_assets.py downloads. numpy + Pillow only.

Road   : photo asphalt tiled over 7 m x 12 m (anti-tiled), then wheel-path polish, dusty edges,
         sealed transverse cracks, hairline cracks, worn painted lines. Albedo + normal + roughness.
Ground : grass / forest floor / rock, each a 6 m x 6 m tile that is itself a blend of shifted and
         mirrored copies of the photo, so the repeat is hard to spot.
"""
import os
import math
import numpy as np
from PIL import Image, ImageFilter

from road_textures import _fbm, _blur

PH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "polyhaven")


# ------------------------------------------------------------------ helpers
def _load(aid, kind, res="2k"):
    p = os.path.join(PH, aid, "%s_%s_%s.png" % (aid, kind, res))
    im = Image.open(p)
    return im


def _to_arr(im, mode="RGB"):
    return np.asarray(im.convert(mode), dtype=np.float32) / 255.0


def _smooth(a, lo, hi):
    t = np.clip((a - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def _renorm(n):
    v = n * 2 - 1
    v /= np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-6)
    return v * 0.5 + 0.5


def _wrap_sample(src, x_src, y_src):
    """bilinear, periodic. src (h,w,c); x_src (W,), y_src (H,) in source pixel coordinates"""
    h, w = src.shape[:2]
    x0 = np.floor(x_src).astype(np.int64)
    y0 = np.floor(y_src).astype(np.int64)
    fx = (x_src - x0).astype(np.float32)[None, :, None]
    fy = (y_src - y0).astype(np.float32)[:, None, None]
    xa, xb = x0 % w, (x0 + 1) % w
    ya, yb = y0 % h, (y0 + 1) % h
    top = src[ya][:, xa] * (1 - fx) + src[ya][:, xb] * fx
    bot = src[yb][:, xa] * (1 - fx) + src[yb][:, xb] * fx
    return top * (1 - fy) + bot * fy


def _tile(aid, kind, out_w, out_h, span_w_m, span_h_m, src_m, shift=(0.0, 0.0), flip_x=False, flip_y=False,
          mode="RGB"):
    """tile a scan (real size src_m metres) over span_w_m x span_h_m metres rendered at out_w x out_h px"""
    im = _load(aid, kind)
    sw, sh = im.size
    # pre-filter the source down to the output density so we never alias
    kx = out_w / span_w_m * src_m / sw
    ky = out_h / span_h_m * src_m / sh
    rw, rh = max(8, int(round(sw * min(kx, 1.0)))), max(8, int(round(sh * min(ky, 1.0))))
    a = np.asarray(im.convert(mode).resize((rw, rh), Image.LANCZOS), dtype=np.float32) / 255.0
    if a.ndim == 2:
        a = a[..., None]
    xs = (np.arange(out_w) + 0.5) / out_w * span_w_m / src_m * rw
    ys = (np.arange(out_h) + 0.5) / out_h * span_h_m / src_m * rh
    if flip_x:
        xs = -xs
    if flip_y:
        ys = -ys
    xs = xs + shift[0] * rw
    ys = ys + shift[1] * rh
    return _wrap_sample(a, xs, ys)


def _blend_variants(variants, rng, scale_px, flips):
    """variance-preserving noise blend of 2-3 variants of the same photo (anti-tiling).
    variants: list of (H,W,3) float arrays; flips: list of (flip_x, flip_y) for each variant (for normals)."""
    H, W = variants[0].shape[:2]
    out = variants[0]
    mu = out.reshape(-1, out.shape[-1]).mean(0)
    for v in variants[1:]:
        m = _smooth(_fbm(H, W, rng, 1.3), -0.4, 0.4)[..., None].astype(np.float32)
        out = ((out * (1 - m) + v * m) - mu) / np.sqrt((1 - m) ** 2 + m ** 2) + mu
    return out


def _fix_normal(n, flip_x, flip_y):
    if flip_x:
        n = n.copy()
        n[..., 0] = 1 - n[..., 0]
    if flip_y:
        n = n.copy()
        n[..., 1] = 1 - n[..., 1]
    return n


def _save_rgb(path, a):
    Image.fromarray(np.clip(a * 255 + 0.5, 0, 255).astype(np.uint8)).save(path)


# ------------------------------------------------------------------ ground
GROUND = {
    #  key     asset              scan m, saturation, gain, rgb tint,            detail boost, macro variation
    "grass": ("leafy_grass", 2.0, 1.15, 0.92, (0.58, 0.76, 0.50), 1.3, 0.05),
    "forest": ("forest_leaves_02", 3.0, 0.78, 0.58, (0.88, 0.98, 0.82), 0.9, 0.06),
    "rock": ("quarry_wall", 2.0, 0.40, 1.60, (1.0, 0.98, 0.93), 2.2, 0.04),
}
GROUND_TILE_M = 6.0
GROUND_PX = 2048


def make_ground(out_dir, seed=31):
    os.makedirs(out_dir, exist_ok=True)
    S = GROUND_PX
    for key, (aid, src_m, sat, gain, tint, detail, macro_amp) in GROUND.items():
        rng = np.random.default_rng(seed + len(key))
        # tile m is an integer number of scan repeats -> the whole tile wraps cleanly
        reps = max(1, round(GROUND_TILE_M / src_m))
        src_eff = GROUND_TILE_M / reps
        cfg = [((0.0, 0.0), False, False), ((0.37, 0.61), True, False), ((0.71, 0.23), False, True)]
        diffs, nors = [], []
        for shift, fx, fy in cfg:
            diffs.append(_tile(aid, "Diffuse", S, S, GROUND_TILE_M, GROUND_TILE_M, src_eff, shift, fx, fy))
            n = _tile(aid, "nor_gl", S, S, GROUND_TILE_M, GROUND_TILE_M, src_eff, shift, fx, fy)
            nors.append(_fix_normal(n, fx, fy))
        diff = _blend_variants(diffs, np.random.default_rng(seed + 1 + len(key)), S, cfg)
        nor = _renorm(_blend_variants(nors, np.random.default_rng(seed + 1 + len(key)), S, cfg))
        # colour grade + gentle large-scale variation (also periodic)
        g = diff.mean(-1, keepdims=True)
        diff = g + (diff - g) * sat
        diff = diff * gain * np.array(tint, np.float32)
        lum0 = diff.mean(-1).astype(np.float32)
        diff = diff + (lum0 - _blur(np.clip(lum0, 0, 1), 6.0))[..., None] * detail      # crisper micro detail
        macro = _fbm(S, S, rng, 1.9)
        diff = diff * (1 + macro_amp * macro)[..., None]
        _save_rgb(os.path.join(out_dir, key + "_diff.png"), diff)
        _save_rgb(os.path.join(out_dir, key + "_nrm.png"), nor)
        print("[photo] ground %-6s from %-17s %d x %.0f m repeats" % (key, aid, reps, src_eff), flush=True)
    make_canopy(out_dir)


def make_canopy(out_dir, seed=77):
    """top-down look of a closed forest canopy, for forest ground far from the road where there are no
    individual trees: mottled dark greens in crown-sized clumps (6 m tile, periodic)"""
    S = 2048
    rng = np.random.default_rng(seed)
    crowns = _fbm(S, S, rng, 0.95)             # crown-sized clumps
    leaf = _fbm(S, S, rng, 0.45)               # leaf-scale grain
    big = _fbm(S, S, rng, 1.6)
    t = np.clip(0.5 + 0.22 * crowns + 0.10 * leaf + 0.08 * big, 0, 1)[..., None]
    dark = np.array([0.075, 0.140, 0.060], np.float32)
    mid = np.array([0.150, 0.250, 0.085], np.float32)
    light = np.array([0.250, 0.340, 0.120], np.float32)
    rgb = np.where(t < 0.5, dark + (mid - dark) * (t * 2), mid + (light - mid) * (t * 2 - 1))
    rgb = rgb * (1 + 0.18 * leaf)[..., None]
    h = (0.8 * crowns + 0.5 * leaf).astype(np.float32)
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5
    n = np.dstack([-gx * 1.2, -gy * 1.2, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    _save_rgb(os.path.join(out_dir, "canopy_diff.png"), rgb)
    _save_rgb(os.path.join(out_dir, "canopy_nrm.png"), n * 0.5 + 0.5)
    print("[photo] ground canopy (procedural)", flush=True)


# ------------------------------------------------------------------ road
ROAD_W, ROAD_H = 2048, 4096


def make_road(out_dir, road_width, tile_len, seed=7, markings=True, centre_line=True, name="road", worn=0.0,
              edge_lines=True):
    """name: output stem (road / road_edge / road_plain). markings: edge lines; centre_line: the 3 m / 9 m dashes.
    worn 0..1: more crack network and patching (old narrow county roads like 82113)"""
    os.makedirs(out_dir, exist_ok=True)
    W, H = ROAD_W, ROAD_H
    rng = np.random.default_rng(seed)
    aid, src_m = "asphalt_track", 2.0
    reps_y = round(tile_len / src_m)
    src_h = tile_len / reps_y

    # ---- base: photo asphalt, anti-tiled (tile_len is an integer number of scan repeats along v)
    cfg = [((0.0, 0.0), False, False), ((0.37, 0.0), True, False), ((0.71, 0.0), False, False)]
    # the scan is tiled with the same density in u and v; sample spans are in metres
    A = [_tile(aid, "Diffuse", W, H, road_width, tile_len, src_m if False else src_h, s, fx, fy)
         for s, fx, fy in cfg]
    N = [_fix_normal(_tile(aid, "nor_gl", W, H, road_width, tile_len, src_h, s, fx, fy), fx, fy) for s, fx, fy in cfg]
    R = [_tile(aid, "Rough", W, H, road_width, tile_len, src_h, s, fx, fy, mode="L") for s, fx, fy in cfg]
    alb = _blend_variants(A, rng, W, cfg)
    nor = _renorm(_blend_variants(N, np.random.default_rng(seed + 5), W, cfg))
    rough = _blend_variants(R, np.random.default_rng(seed + 6), W, cfg)[..., 0]
    rough = np.clip(rough, 0, 1)

    ux = ((np.arange(W) + 0.5) / W * road_width)[None, :]          # m across; 0 = right edge
    vy = ((np.arange(H) + 0.5) / H * tile_len)[:, None]            # m along
    px_u, px_v = road_width / W, tile_len / H

    big = _fbm(H, W, rng, 1.7).astype(np.float32)
    mid = _fbm(H, W, rng, 1.1).astype(np.float32)
    fine = _fbm(H, W, rng, 0.5).astype(np.float32)

    # ---- grade the scan to worn rural asphalt: the raw scan is almost black and brownish
    g = alb.mean(-1, keepdims=True)
    alb = g + (alb - g) * 0.40                                      # mostly neutral grey
    alb = alb * 2.15 * np.array([1.0, 1.0, 1.03], np.float32)       # mid-dark grey (sRGB ~ 70)
    lum0 = alb.mean(-1)
    alb = alb + (lum0 - _blur(lum0.astype(np.float32), 5.0))[..., None] * 1.7   # make the grain read

    # ---- large scale tone: lighter / darker patches, slight warm-cool drift
    alb = alb * (1 + 0.08 * big + 0.035 * mid)[..., None]
    alb = alb * (1 + 0.025 * _fbm(H, W, rng, 2.0))[..., None] * np.array([1.0, 1.0, 1.02], np.float32)

    # ---- wheel paths: polished, a touch darker, smoother
    lane = road_width / 4.0
    wp = np.zeros((1, W), np.float32)
    for c in (lane - 0.85, lane + 0.85, 3 * lane - 0.85, 3 * lane + 0.85):
        wp += np.exp(-0.5 * ((ux - c) / 0.32) ** 2)
    wp = np.clip(wp, 0, 1)
    wpv = wp * (0.75 + 0.25 * _smooth(mid, -1.0, 1.0))             # broken up along the road
    alb = alb * (1 - 0.18 * wpv)[..., None]
    rough = rough * (1 - 0.22 * wpv)

    # ---- dusty, crumbly edges
    d = np.minimum(ux, road_width - ux)
    dust = np.exp(-d / 0.24) * np.clip(0.55 + 0.30 * mid, 0.05, 1.0)
    grit = _smooth(fine + 0.5 * mid, 0.9, 2.2) * np.exp(-d / 0.55)
    dust_col = np.array([0.34, 0.31, 0.26], np.float32)
    alb = alb * (1 - 0.65 * dust)[..., None] + dust_col * (0.65 * dust)[..., None] * (0.8 + 0.4 * fine)[..., None]
    alb = alb + 0.10 * grit[..., None]
    rough = np.maximum(rough, 0.75 * dust + rough * (1 - dust))

    # ---- height field for extra normal detail (cracks, tar, paint)
    hgt = np.zeros((H, W), np.float32)

    # sealed transverse cracks (black tar lines, slightly raised, glossy), wavy, partial width
    tar = np.zeros((H, W), np.float32)
    smear = np.zeros((H, W), np.float32)
    for y0 in (2.4, 7.9):
        x_a, x_b = rng.uniform(0.0, 0.5), rng.uniform(road_width - 0.5, road_width)
        ph = rng.uniform(0, 6.28)
        wob = 0.018 * np.sin(ux * 3.0 + ph) + 0.008 * np.sin(ux * 13.0 + 2 * ph) + 0.12 * (ux / road_width - 0.5)
        t = np.exp(-0.5 * ((vy - y0 - wob) / 0.011) ** 2)
        halo = np.exp(-0.5 * ((vy - y0 - wob) / 0.045) ** 2)
        span = _smooth(ux, x_a, x_a + 0.35) * (1 - _smooth(ux, x_b - 0.35, x_b))
        tar = np.maximum(tar, (t * span).astype(np.float32))
        smear = np.maximum(smear, (halo * span).astype(np.float32))
    tar = tar * (0.85 + 0.15 * fine)
    alb = alb * (1 - 0.18 * smear)[..., None]                        # darker smeared sealant around the line
    alb = alb * (1 - 0.80 * tar)[..., None]
    rough = rough * (1 - tar) + 0.50 * tar
    hgt += 0.55 * tar

    # hairline crack network, only in some patches, thin and faint
    ridge = 1 - np.abs(_fbm(H, W, rng, 1.15))
    net = _smooth(ridge, 0.9935, 0.9990)
    patchy = _smooth(_fbm(H, W, rng, 1.8), 0.4, 1.4)
    net = _blur(net.astype(np.float32), 0.7) * (2.2 + 3.0 * worn) * np.clip(patchy + worn, 0, 1)
    net = np.clip(net, 0, 1)
    alb = alb * (1 - 0.35 * net)[..., None]
    hgt -= 0.8 * net

    # ---- painted markings
    paint = np.zeros((H, W), np.float32)
    if markings:
        def band(c, w):
            return np.clip((w / 2 - np.abs(ux - c)) / px_u + 0.5, 0, 1)
        edge = np.maximum(band(0.30, 0.12), band(road_width - 0.30, 0.12)) * (1.0 if edge_lines else 0.0)
        t = vy % tile_len
        dash = np.clip(t / px_v + 0.5, 0, 1) * np.clip((3.0 - t) / px_v + 0.5, 0, 1)     # 3 m paint, 9 m gap
        centre = band(road_width / 2, 0.12) * dash * (1.0 if centre_line else 0.0)
        cov = np.maximum(edge, centre)
        wear = _smooth(0.55 * _fbm(H, W, rng, 0.8) + 0.9 * fine + 0.25 * big, 0.2, 2.2)   # chipping
        tyre = 1 - 0.35 * wpv                                  # edge lines near the wheel paths scuff more
        paint = (cov * np.clip(1.0 - 0.55 * wear, 0.25, 1.0) * np.clip(tyre + 0.35, 0, 1)).astype(np.float32)
        lum = alb.mean(-1)
        pc = np.array([0.80, 0.80, 0.76], np.float32) * (0.82 + 0.5 * (lum[..., None] - lum.mean()))
        alb = alb * (1 - 0.90 * paint)[..., None] + pc * (0.90 * paint)[..., None]
        rough = rough * (1 - paint) + 0.78 * paint
        hgt += 0.25 * paint

    # ---- normal map = photo normal + extra detail from the height field
    gx = (np.roll(hgt, -1, axis=1) - np.roll(hgt, 1, axis=1)) * 0.5
    gy = (np.roll(hgt, -1, axis=0) - np.roll(hgt, 1, axis=0)) * 0.5
    v = nor * 2 - 1
    v[..., 0] *= (1 - 0.45 * wpv)          # polished wheel paths are smoother
    v[..., 1] *= (1 - 0.45 * wpv)
    v[..., 0] -= gx * 1.6
    v[..., 1] -= gy * 1.6
    v /= np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-6)
    nor = v * 0.5 + 0.5

    # array rows run along +v; images store the top row first, so flip for Blender / AC (v=0 at the bottom)
    if worn > 0:                                     # patched repairs: darker rectangles of newer asphalt
        for _ in range(int(6 * worn)):
            x0, y0 = rng.uniform(0, road_width * 0.6), rng.uniform(0, tile_len * 0.8)
            m = ((ux > x0) & (ux < x0 + rng.uniform(0.8, 2.2)) & (vy > y0) & (vy < y0 + rng.uniform(0.6, 2.5)))
            alb = alb * np.where(m[..., None], 0.78, 1.0)
    _save_rgb(os.path.join(out_dir, name + "_diff.png"), np.flipud(alb))
    _save_rgb(os.path.join(out_dir, name + "_nrm.png"), np.flipud(nor))
    _save_rgb(os.path.join(out_dir, name + "_rough.png"), np.flipud(np.repeat(rough[..., None], 3, axis=-1)))
    print("[photo] road texture %dx%d for %.1f x %.1f m" % (W, H, road_width, tile_len), flush=True)


def _blur_wrap(a, radius):
    """Gaussian blur that wraps round the edges (a periodic tile stays periodic)"""
    p = int(math.ceil(radius * 3)) + 2
    b = np.pad(a, p, mode="wrap")
    return _blur(b, radius)[p:-p, p:-p]


def make_street(out_dir, tile_m=8.0, seed=21, name="det_street"):
    """the open-world streets' asphalt (roadnet.py): the loop road's photo asphalt with the same grading, but square,
    periodic both ways and the same in every direction - no wheel paths, no dusty edges, no cracks across, no
    paint - so it can be mapped in world space over a whole network of streets, junctions and roundabouts without
    a seam where streets meet"""
    os.makedirs(out_dir, exist_ok=True)
    S = 2048
    rng = np.random.default_rng(seed)
    aid, src_m = "asphalt_track", 2.0
    reps = max(1, round(tile_m / src_m))
    src_eff = tile_m / reps
    cfg = [((0.0, 0.0), False, False), ((0.37, 0.61), True, False), ((0.71, 0.23), False, True)]
    A = [_tile(aid, "Diffuse", S, S, tile_m, tile_m, src_eff, s, fx, fy) for s, fx, fy in cfg]
    N = [_fix_normal(_tile(aid, "nor_gl", S, S, tile_m, tile_m, src_eff, s, fx, fy), fx, fy) for s, fx, fy in cfg]
    alb = _blend_variants(A, rng, S, cfg)
    nor = _renorm(_blend_variants(N, np.random.default_rng(seed + 5), S, cfg))
    big = _fbm(S, S, rng, 1.7).astype(np.float32)
    mid = _fbm(S, S, rng, 1.1).astype(np.float32)
    # the road's grading (make_road): neutral mid-dark grey, the grain made to read
    g = alb.mean(-1, keepdims=True)
    alb = g + (alb - g) * 0.40
    alb = alb * 2.15 * np.array([1.0, 1.0, 1.03], np.float32)
    lum0 = alb.mean(-1)
    alb = alb + (lum0 - _blur_wrap(lum0.astype(np.float32), 5.0))[..., None] * 1.7
    alb = alb * (1 + 0.04 * big + 0.03 * mid)[..., None]          # (faint: the 8 m tile repeats over whole car parks)
    alb = alb * (1 + 0.012 * _fbm(S, S, rng, 2.0))[..., None] * np.array([1.0, 1.0, 1.02], np.float32)
    # a touch of the road's average wheel-path polish, spread evenly (the tone matches the loop road beside it)
    alb = alb * 0.911
    # faint hairline crack network in some patches
    ridge = 1 - np.abs(_fbm(S, S, rng, 1.15))
    net = _smooth(ridge, 0.9935, 0.9990)
    patchy = _smooth(_fbm(S, S, rng, 1.8), 0.4, 1.4)
    net = np.clip(_blur_wrap(net.astype(np.float32), 0.7) * 2.2 * patchy, 0, 1)
    alb = alb * (1 - 0.35 * net)[..., None]
    hgt = -0.8 * net
    gx = (np.roll(hgt, -1, axis=1) - np.roll(hgt, 1, axis=1)) * 0.5
    gy = (np.roll(hgt, -1, axis=0) - np.roll(hgt, 1, axis=0)) * 0.5
    v = nor * 2 - 1
    v[..., 0] -= gx * 1.6
    v[..., 1] -= gy * 1.6
    v /= np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-6)
    _save_rgb(os.path.join(out_dir, name + "_diff.png"), np.flipud(alb))
    _save_rgb(os.path.join(out_dir, name + "_nrm.png"), np.flipud(v * 0.5 + 0.5))
    print("[photo] street asphalt %dx%d for %.1f x %.1f m (periodic)" % (S, S, tile_m, tile_m), flush=True)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    tdir = os.path.join(here, "textures")
    import sys
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    if what in ("road", "all"):
        make_road(tdir, 7.0, 12.0)
    if what in ("ground", "all"):
        make_ground(tdir)
