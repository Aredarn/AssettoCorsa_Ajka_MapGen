"""
landuse_textures.py - ground textures for the real land use (landuse.py) and the crop cards seen from the road.

Ground (6 m x 6 m tiles, same UV scale as the grass):
  terrain_meadow     lush uncut meadow with scattered flowers          (sparse_grass scan)
  terrain_alfalfa    dense blue-green fodder crop                       (leafy_grass scan)
  terrain_wheat_u/v  ripe wheat seen from above, drill rows             (withered_grass scan)
  terrain_stubble_u/v harvested stubble with straw swaths, soil showing (withered_grass + farm_soil)
  terrain_maize_u/v  green maize rows over soil                          (farm_soil + leafy_grass)
  terrain_sunfl_u/v  sunflower rows, dark leaves with yellow heads       (farm_soil + leafy_grass)
  terrain_plowed_u/v ploughed furrows                                    (farm_soil)
  _u: rows run along the texture V axis (world north-south), _v: rows along U (east-west).

Crop cards (RGBA, alpha-tested, one row of plants seen from the side, 4 m wide):
  crop_maize, crop_sunfl, crop_wheat

Scans: Poly Haven, CC0. numpy + Pillow only.
"""
import os
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import photo_tex as PT
from road_textures import _fbm, _blur

TILE_M = PT.GROUND_TILE_M          # 6 m, same as the grass so the UVs match
PX = 1024                          # fields are seen from a distance; 170 px per metre is plenty
PX_MEADOW = 2048


def _base(aid, src_m, S, seed):
    """the anti-tiled 6 m tile of a scan: (diffuse, normal) float arrays"""
    reps = max(1, round(TILE_M / src_m))
    src_eff = TILE_M / reps
    cfg = [((0.0, 0.0), False, False), ((0.37, 0.61), True, False), ((0.71, 0.23), False, True)]
    diffs, nors = [], []
    for shift, fx, fy in cfg:
        diffs.append(PT._tile(aid, "Diffuse", S, S, TILE_M, TILE_M, src_eff, shift, fx, fy))
        n = PT._tile(aid, "nor_gl", S, S, TILE_M, TILE_M, src_eff, shift, fx, fy)
        nors.append(PT._fix_normal(n, fx, fy))
    rng = np.random.default_rng(seed)
    d = PT._blend_variants(diffs, rng, S, cfg)
    n = PT._renorm(PT._blend_variants(nors, np.random.default_rng(seed), S, cfg))
    return np.clip(d, 0, 1), n


def _grade(d, sat, gain, tint):
    g = d.mean(-1, keepdims=True)
    return np.clip((g + (d - g) * sat) * gain * np.array(tint, np.float32), 0, 1)


def _rows(S, spacing_m, rng, wobble=0.04):
    """periodic coordinate across rows in [0,1) for rows running along texture V (vertical in the image).
    spacing must divide the tile; a slow wobble keeps the rows from looking ruled."""
    n = int(round(TILE_M / spacing_m))
    x = (np.arange(S) + 0.5) / S
    yy = (np.arange(S) + 0.5) / S
    wob = wobble * np.sin(2 * math.pi * (yy[:, None] * 2 + rng.uniform())) / n
    return ((x[None, :] + wob) * n) % 1.0


def _height_normal(h, strength):
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5
    n = np.dstack([-gx * strength, gy * strength, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return n * 0.5 + 0.5


def _mix_normals(a, b):
    """detail-combine two tangent-space normal maps (0..1 encoded)"""
    va, vb = a * 2 - 1, b * 2 - 1
    v = np.dstack([va[..., 0] + vb[..., 0], va[..., 1] + vb[..., 1], va[..., 2] * vb[..., 2]])
    v /= np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-6)
    return v * 0.5 + 0.5


def _specks(S, rng, count, r_px, colours):
    """small flower dots: returns (S,S,3) colour and (S,S) coverage, periodic"""
    col = np.zeros((S, S, 3), np.float32)
    cov = np.zeros((S, S), np.float32)
    yy, xx = np.mgrid[-r_px - 1:r_px + 2, -r_px - 1:r_px + 2]
    disk = np.clip(r_px + 0.5 - np.hypot(xx, yy), 0, 1).astype(np.float32)
    k = disk.shape[0]
    for _ in range(count):
        cx, cy = rng.integers(0, S, 2)
        c = np.array(colours[rng.integers(len(colours))], np.float32) * rng.uniform(0.85, 1.1)
        ys = (np.arange(k) + cy - k // 2) % S
        xs = (np.arange(k) + cx - k // 2) % S
        sub = cov[np.ix_(ys, xs)]
        m = np.maximum(sub, disk)
        col[np.ix_(ys, xs)] = col[np.ix_(ys, xs)] * (1 - disk[..., None]) + c * disk[..., None]
        cov[np.ix_(ys, xs)] = m
    return col, cov


def _save(name, d, n, out_dir, orient=None):
    if orient == "v":                                  # rows along U instead of V
        d = np.transpose(d, (1, 0, 2))
        n = np.transpose(n, (1, 0, 2))[..., [1, 0, 2]]
    PT._save_rgb(os.path.join(out_dir, name + "_diff.png"), d)
    PT._save_rgb(os.path.join(out_dir, name + "_nrm.png"), n)


def _macro(S, rng, amp, scale=1.6):
    return (1 + amp * _fbm(S, S, rng, scale))[..., None]


# ------------------------------------------------------------------ ground
def make_ground(out_dir, seed=101):
    os.makedirs(out_dir, exist_ok=True)
    rng = np.random.default_rng(seed)
    S = PX

    # meadow: uncut, lush, a sprinkle of white / yellow / violet flowers
    Sm = PX_MEADOW
    d, n = _base("sparse_grass", 2.5, Sm, seed)
    d = _grade(d, 1.30, 1.30, (0.62, 1.00, 0.50))
    d = d * _macro(Sm, rng, 0.06)
    fc, fv = _specks(Sm, rng, 900, 3, [(0.95, 0.95, 0.90), (0.95, 0.85, 0.20), (0.62, 0.45, 0.80),
                                         (0.90, 0.92, 0.85)])
    d = d * (1 - fv[..., None]) + fc * fv[..., None]
    _save("terrain_meadow", d, n, out_dir)

    # alfalfa: dense, blue-green, few violet flowers
    d, n = _base("leafy_grass", 2.0, S, seed + 1)
    d = _grade(d, 0.85, 0.95, (0.48, 0.78, 0.50))
    d = d * _macro(S, rng, 0.08)
    fc, fv = _specks(S, rng, 260, 1, [(0.55, 0.42, 0.75)])
    d = d * (1 - fv[..., None]) + fc * fv[..., None]
    _save("terrain_alfalfa", d, n, out_dir)

    soil_d, soil_n = _base("farm_soil", 2.0, S, seed + 2)
    straw_d, straw_n = _base("withered_grass", 2.0, S, seed + 3)
    leaf_d, leaf_n = _base("leafy_grass", 2.0, S, seed + 4)

    for orient in ("u", "v"):
        r = np.random.default_rng(seed + (7 if orient == "u" else 8))
        # wheat: golden ears, faint drill rows (0.15 m), slight green tinge in patches
        rows = _rows(S, 0.15, r)
        d = _grade(straw_d, 1.05, 1.00, (1.0, 0.90, 0.62))
        shade = 1 - 0.10 * (np.cos(2 * math.pi * rows) * 0.5 + 0.5)
        tinge = np.clip(_fbm(S, S, r, 1.4) * 1.5, 0, 1)[..., None]
        d = d * shade[..., None] * _macro(S, r, 0.07)
        d = d * (1 - 0.18 * tinge) + np.array([0.48, 0.52, 0.22], np.float32) * 0.18 * tinge
        _save("terrain_wheat_" + orient, d, straw_n, out_dir, orient)

        # stubble: pale straw, soil between rows, darker straw swaths every 1.5 m
        rows = _rows(S, 0.15, r)
        swath = _rows(S, 1.5, r, wobble=0.02)
        gap = PT._smooth(np.abs(rows - 0.5), 0.30, 0.45)                 # 1 at the soil gap between rows
        st = _grade(straw_d, 0.75, 1.12, (1.02, 0.94, 0.74))
        sw = np.exp(-((swath - 0.5) / 0.12) ** 2)[..., None]
        st = st * (1 - 0.18 * sw) + np.array([0.62, 0.55, 0.38], np.float32) * 0.18 * sw
        so = _grade(soil_d, 0.8, 1.15, (1.0, 0.95, 0.88))
        m = (gap * 0.45)[..., None]
        d = (st * (1 - m) + so * m) * _macro(S, r, 0.06)
        _save("terrain_stubble_" + orient, d, PT._renorm(_mix_normals(straw_n, soil_n)), out_dir, orient)

        # maize: 0.75 m rows, broad green bands with ragged edges over the soil
        rows = _rows(S, 0.75, r)
        rag = _fbm(S, S, r, 0.35) * 0.10
        band = 1 - PT._smooth(np.abs(rows - 0.5) + rag, 0.26, 0.36)      # 1 on the plant row
        lf = _grade(leaf_d, 1.25, 0.82, (0.46, 0.82, 0.34))
        lf = lf * (0.85 + 0.3 * PT._smooth(_fbm(S, S, r, 0.25), -0.5, 0.5))[..., None]
        so = _grade(soil_d, 0.9, 0.95, (1.0, 0.95, 0.88))
        d = so * (1 - band[..., None]) + lf * band[..., None]
        h = band * 0.8
        n = _mix_normals(_height_normal(_blur(h, 2.0), 6.0), soil_n)
        _save("terrain_maize_" + orient, d, n, out_dir, orient)

        # sunflower: as maize but darker leaves and yellow heads along the rows
        lf2 = _grade(leaf_d, 1.1, 0.70, (0.42, 0.70, 0.30))
        d = so * (1 - band[..., None]) + lf2 * band[..., None]
        fc, fv = _specks(S, r, 700, 9, [(0.95, 0.75, 0.10), (0.92, 0.68, 0.08)])
        fv = fv * (band > 0.6)
        # dark seed disc in the middle of each head
        cc, cv = _specks(S, r, 0, 1, [(0, 0, 0)])
        d = d * (1 - fv[..., None]) + fc * fv[..., None]
        _save("terrain_sunfl_" + orient, d, n, out_dir, orient)

        # ploughed: 0.35 m furrows, ridges catch the light
        rows = _rows(S, 0.35, r, wobble=0.08)
        h = np.sin(2 * math.pi * rows) * 0.5 + 0.5 + 0.25 * _fbm(S, S, r, 0.3)
        so = _grade(soil_d, 0.9, 1.0, (1.0, 0.94, 0.86))
        d = so * (0.78 + 0.32 * h)[..., None] * _macro(S, r, 0.06)
        n = _mix_normals(_height_normal(h, 9.0), soil_n)
        _save("terrain_plowed_" + orient, d, n, out_dir, orient)
    print("[landuse] ground textures written", flush=True)


# ------------------------------------------------------------------ crop cards
CARD_W_M = 4.0


def _card(name, out_dir, h_m, draw_fn, seed, W=1024):
    """draw at 2x and downsample (anti-aliased alpha), rows of plants seen from the side"""
    H = int(round(W * h_m / CARD_W_M))
    SS = 2
    im = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    rng = np.random.default_rng(seed)
    ppm = W * SS / CARD_W_M                       # pixels per metre
    draw_fn(dr, rng, W * SS, H * SS, ppm)
    im = im.resize((W, H), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32)
    # darker towards the ground (self-shadowing inside the crop)
    yy = np.linspace(0, 1, H)[:, None]
    ao = 0.55 + 0.45 * np.clip(1 - yy, 0, 1) ** 0.6
    a[..., :3] *= ao[..., None]
    # bleed colour into transparent pixels so mips do not go black at the edges
    rgb = Image.fromarray(np.clip(a[..., :3], 0, 255).astype(np.uint8))
    blur = np.asarray(rgb.filter(ImageFilter.GaussianBlur(6))).astype(np.float32)
    w = np.asarray(Image.fromarray(a[..., 3].astype(np.uint8)).filter(ImageFilter.GaussianBlur(6))).astype(np.float32)
    fill = blur / np.maximum(w[..., None] / 255.0, 1e-3)
    al = a[..., 3:4] / 255.0
    a[..., :3] = a[..., :3] * (al > 0.02) + np.clip(fill, 0, 255) * (al <= 0.02)
    a[..., 3] = np.where(a[..., 3] > 110, 255, 0)            # clean alpha-test edge
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA").save(os.path.join(out_dir, name + ".png"))


def _leaf(dr, x0, y0, ang, length, width, col, droop):
    """a tapering ribbon leaf from (x0,y0) heading at ang (rad, 0 = right, y down), drooping"""
    pts_l, pts_r = [], []
    steps = 14
    for k in range(steps + 1):
        t = k / steps
        a = ang + droop * t * t
        x = x0 + math.cos(ang) * length * t + math.cos(a) * 0.0
        y = y0 - math.sin(ang) * length * t + droop * length * 0.6 * t * t
        w = width * math.sin(math.pi * min(1.0, t * 1.15)) * (1 - 0.7 * t) + 0.6
        nxl, nyl = -math.sin(ang), -math.cos(ang)
        pts_l.append((x + nxl * w / 2, y + nyl * w / 2))
        pts_r.append((x - nxl * w / 2, y - nyl * w / 2))
    dr.polygon(pts_l + pts_r[::-1], fill=col)


def _rgb(rng, base, var):
    c = np.clip(np.array(base) * (1 + rng.uniform(-var, var, 3) * np.array([1, 0.6, 1])), 0, 255)
    return tuple(int(v) for v in c) + (255,)


def _draw_maize(dr, rng, W, H, ppm):
    x = rng.uniform(0, 0.1) * ppm
    while x < W:
        h = rng.uniform(1.9, 2.4) * ppm
        top = H - h
        stalk = _rgb(rng, (118, 140, 62), 0.12)
        dr.line([(x, H), (x + rng.uniform(-4, 4), top)], fill=stalk, width=max(3, int(0.028 * ppm)))
        # tassel
        tx = x
        for k in range(6):
            a = math.radians(rng.uniform(-35, 35))
            L = rng.uniform(0.12, 0.25) * ppm
            dr.line([(tx, top), (tx + math.sin(a) * L, top - math.cos(a) * L * 0.9)],
                    fill=_rgb(rng, (190, 170, 105), 0.12), width=max(2, int(0.008 * ppm)))
        # leaves from the nodes
        for k in range(rng.integers(9, 13)):
            yy = H - rng.uniform(0.15, 0.92) * h
            side = 1 if k % 2 else -1
            ang = math.radians(rng.uniform(25, 60)) if side > 0 else math.radians(180 - rng.uniform(25, 60))
            _leaf(dr, x, yy, ang, rng.uniform(0.55, 0.95) * ppm, rng.uniform(0.06, 0.09) * ppm,
                  _rgb(rng, (70, 120, 42), 0.22), droop=rng.uniform(0.6, 1.4))
        # an ear or two
        for k in range(rng.integers(0, 2) + 1):
            ey = H - rng.uniform(0.45, 0.6) * h
            dr.ellipse([x + 2, ey - 0.12 * ppm, x + 0.06 * ppm, ey + 0.08 * ppm], fill=_rgb(rng, (150, 160, 90), 0.1))
        x += rng.uniform(0.17, 0.26) * ppm


def _draw_sunfl(dr, rng, W, H, ppm):
    x = rng.uniform(0, 0.1) * ppm
    while x < W:
        h = rng.uniform(1.45, 1.8) * ppm
        top = H - h
        lean = rng.uniform(-0.06, 0.06) * ppm
        dr.line([(x, H), (x + lean, top + 0.1 * ppm)], fill=_rgb(rng, (95, 125, 55), 0.1), width=max(3, int(0.03 * ppm)))
        for k in range(rng.integers(7, 10)):
            yy = H - rng.uniform(0.15, 0.85) * h
            side = 1 if k % 2 else -1
            ang = math.radians(rng.uniform(5, 35)) if side > 0 else math.radians(180 - rng.uniform(5, 35))
            _leaf(dr, x, yy, ang, rng.uniform(0.22, 0.32) * ppm, rng.uniform(0.15, 0.22) * ppm,
                  _rgb(rng, (58, 98, 38), 0.22), droop=rng.uniform(0.5, 1.0))
        # head (slightly turned: ellipse), petals then disc
        hx, hy = x + lean, top + 0.1 * ppm
        R = rng.uniform(0.11, 0.16) * ppm
        for k in range(18):
            a = 2 * math.pi * k / 18
            px, py = hx + math.cos(a) * R * 0.95, hy + math.sin(a) * R * 0.8
            pr = R * 0.32
            dr.ellipse([px - pr, py - pr * 0.8, px + pr, py + pr * 0.8], fill=_rgb(rng, (238, 186, 30), 0.08))
        dr.ellipse([hx - R * 0.6, hy - R * 0.5, hx + R * 0.6, hy + R * 0.5], fill=_rgb(rng, (70, 48, 22), 0.1))
        x += rng.uniform(0.22, 0.32) * ppm


def _draw_wheat(dr, rng, W, H, ppm):
    n = int(W / (0.005 * ppm))
    for k in range(n):
        x = rng.uniform(0, W)
        h = rng.uniform(0.66, 0.92) * ppm
        lean = rng.uniform(-0.07, 0.07) * ppm
        top = H - h
        col = _rgb(rng, (196, 170, 104), 0.14)
        dr.line([(x, H), (x + lean, top)], fill=col, width=max(2, int(0.005 * ppm)))
        el = rng.uniform(0.06, 0.09) * ppm
        ew = 0.014 * ppm
        dr.ellipse([x + lean - ew, top - el, x + lean + ew, top + 2], fill=_rgb(rng, (200, 168, 92), 0.12))
        if k % 3 == 0:                                   # a few leaves low down
            _leaf(dr, x, H - rng.uniform(0.1, 0.4) * ppm, math.radians(rng.choice([30, 150])),
                  rng.uniform(0.12, 0.2) * ppm, 0.012 * ppm, _rgb(rng, (170, 160, 95), 0.15), droop=0.8)


def make_cards(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    _card("crop_maize", out_dir, 2.5, _draw_maize, 11)
    _card("crop_sunfl", out_dir, 2.0, _draw_sunfl, 12)
    _card("crop_wheat", out_dir, 1.0, _draw_wheat, 13)
    print("[landuse] crop cards written", flush=True)


GROUND_KEYS = ["terrain_meadow", "terrain_alfalfa"] + ["terrain_%s_%s" % (k, o) for k in
                                                       ("wheat", "stubble", "maize", "sunfl", "plowed") for o in "uv"]
CARD_KEYS = {"maize": ("crop_maize", 2.5), "sunflower": ("crop_sunfl", 2.0), "wheat": ("crop_wheat", 1.0)}


def ensure(out_dir, regen=False):
    need = [os.path.join(out_dir, k + s) for k in GROUND_KEYS for s in ("_diff.png", "_nrm.png")]
    if regen or not all(os.path.exists(p) for p in need):
        make_ground(out_dir)
    if regen or not all(os.path.exists(os.path.join(out_dir, v[0] + ".png")) for v in CARD_KEYS.values()):
        make_cards(out_dir)


if __name__ == "__main__":
    import sys
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "textures")
    ensure(d, regen=True)
