"""
shoulder.py - the pale limestone gravel shoulder along road 8301 (Street View 2024 / Mapillary 2018-2020 photos:
a ~1 m strip of cream crushed limestone right outside the white edge line, grass creeping in from the outer edge).

  make_textures(tex_dir)  shoulder_diff.png / shoulder_nrm.png  (1.0 m across x 4.0 m along, procedural)
  ribbon(...)             the strip geometry on both sides of the road, draped on the terrain
numpy + Pillow only.
"""
import os
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

TILE_ALONG = 4.0       # m of road per texture repeat


def make_textures(tex_dir, regen=False):
    dp, np_ = os.path.join(tex_dir, "shoulder_diff.png"), os.path.join(tex_dir, "shoulder_nrm.png")
    if os.path.exists(dp) and os.path.exists(np_) and not regen:
        return dp, np_
    W, H = 512, 2048                       # ~2 mm per pixel
    rng = np.random.default_rng(8)
    base = Image.new("RGB", (W, H), (118, 110, 94))        # dusty fines between the stones
    hgt = Image.new("L", (W, H), 40)
    d, dh = ImageDraw.Draw(base), ImageDraw.Draw(hgt)
    u = np.arange(W) / W                                    # 0 = asphalt side, 1 = grass side
    for layer, (n, r0, r1) in enumerate(((26000, 2.0, 4.5), (9000, 3.5, 8.0), (1800, 6.0, 11.0))):
        xs = rng.uniform(0, W, n)
        ys = rng.uniform(0, H, n)
        for x_, y_ in zip(xs, ys):
            rx, ry = rng.uniform(r0, r1), rng.uniform(r0, r1) * rng.uniform(0.6, 1.0)
            t = rng.normal(0, 1)
            c = np.array([178, 168, 147]) + t * np.array([20, 20, 19]) + rng.normal(0, 1.5, 3)
            if rng.random() < 0.07:
                c = c * 0.72                                # the odd darker stone
            c = tuple(int(v) for v in np.clip(c, 60, 245))
            d.ellipse((x_ - rx, y_ - ry, x_ + rx, y_ + ry), fill=c)
            dh.ellipse((x_ - rx, y_ - ry, x_ + rx, y_ + ry), fill=int(110 + 60 * layer + rng.uniform(0, 40)))
    a = np.asarray(base.filter(ImageFilter.GaussianBlur(0.6))).astype(np.float32)
    h = np.asarray(hgt.filter(ImageFilter.GaussianBlur(1.2))).astype(np.float32) / 255.0
    # cavity darkening between the stones
    a *= (0.72 + 0.28 * h)[..., None]
    # tyre-dust / asphalt fines near the road edge, grass creeping in from the outer edge
    ny_ = np.arange(H)
    wob = (0.62 + 0.10 * np.sin(ny_ / H * 2 * math.pi * 3 + 1.0) + 0.05 * np.sin(ny_ / H * 2 * math.pi * 7))[:, None]
    noise = np.asarray(Image.fromarray((rng.random((H // 8, W // 8)) * 255).astype(np.uint8))
                       .resize((W, H), Image.BICUBIC)).astype(np.float32) / 255.0
    grass = np.clip((u[None, :] - wob) / 0.14 + (noise - 0.5) * 1.6, 0, 1)
    tufts = rng.random((H, W)) < 0.010 * np.clip((u[None, :] - 0.25) / 0.75, 0, 1)
    tuft_img = Image.fromarray((tufts * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3.0))
    tq = np.asarray(tuft_img).astype(np.float32)
    grass = np.maximum(grass, np.clip(tq / max(tq.max(), 1.0) * 2.2, 0, 1) * 0.85)
    g_col = np.stack([58 + 30 * noise, 82 + 34 * noise, 40 + 14 * noise], -1)
    a = a * (1 - grass[..., None]) + g_col * grass[..., None]
    dirt = np.clip(1.0 - u[None, :] / 0.12, 0, 1)[..., None] * 0.25
    a = a * (1 - dirt) + np.array([70, 68, 64], np.float32) * dirt
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(dp)
    # normal map from the stone heights (OpenGL convention, like the other Blender-side maps)
    hh = h * (1 - grass) * 3.0
    gx = np.roll(hh, -1, 1) - np.roll(hh, 1, 1)
    gy = np.roll(hh, -1, 0) - np.roll(hh, 1, 0)
    n = np.dstack([-gx, gy, np.ones_like(hh)])
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    Image.fromarray(((n * 0.5 + 0.5) * 255).astype(np.uint8)).save(np_)
    return dp, np_


def ribbon(x, y, nx, ny, s_arc, hw, z_road, ground, near_dist, width=1.05, skip_xy=None, skip_r=9.0, seed=4,
           inner_on_road=True, side_mask=None, wobble=True, lift=0.025):
    """quads from the road edge (hw) to hw + width on both sides, 3 vertices across, draped on the terrain
    (2.5 cm above it, so it never z-fights). Samples within skip_r of skip_xy (side-road mouths) are left out,
    and so are samples where the strip would lie on another arm of the road.
    Returns V (n,3), F (m,3) triangles, UV (n,2), sample index per vertex (for chunking)."""
    N = len(x)
    rng = np.random.default_rng(seed)
    offs_base = np.array([0.0, 0.5, 1.0])
    # outer edge wanders by +-12 cm so it is not ruler-straight
    wob = 1.0 + 0.11 * np.sin(s_arc / 23.0 + 0.7) * np.sin(s_arc / 7.1) + rng.normal(0, 0.02, N)
    if not wobble:
        wob = np.ones(N)
    skip = np.zeros(N, bool)
    if skip_xy is not None and len(skip_xy):
        from mathutils import kdtree
        kd = kdtree.KDTree(len(skip_xy))
        for k, (a_, b_) in enumerate(skip_xy):
            kd.insert((float(a_), float(b_), 0.0), k)
        kd.balance()
        skip = np.array([kd.find((float(x[i]), float(y[i]), 0.0))[2] < skip_r + float(np.max(hw)) for i in range(N)])
    if np.ndim(hw):                                       # per-sample half width (roads of different widths)
        hw = np.asarray(hw, float).reshape(-1, 1)
    Vs, Fs, Us, Is = [], [], [], []
    base = 0
    for si_, side in enumerate((1.0, -1.0)):
        off = hw + width * offs_base[None, :] * np.c_[np.ones(N), np.ones(N), wob]     # (N,3)
        px = x[:, None] + side * nx[:, None] * off
        py = y[:, None] + side * ny[:, None] * off
        dn = near_dist(np.c_[px[:, 2], py[:, 2]])
        bad = skip | (dn < off[:, 2] - 0.25)
        if side_mask is not None:
            bad = bad | ~side_mask[:, si_]
        pz = np.empty_like(px)
        pz[:, 0] = z_road + 0.012
        for j in ((1, 2) if inner_on_road else (0, 1, 2)):
            pz[:, j] = [ground(a_, b_) + lift for a_, b_ in zip(px[:, j], py[:, j])]
        pz[:, 1] = np.maximum(pz[:, 1], np.minimum(pz[:, 0], pz[:, 2]))   # no dip below a straight line
        V = np.stack([px, py, pz], -1).reshape(-1, 3)
        U = np.empty((N, 3, 2))
        U[..., 0] = offs_base[None, :] * np.c_[np.ones(N), np.ones(N), wob]
        U[..., 1] = (s_arc / TILE_ALONG)[:, None]
        U = U.reshape(-1, 2)
        F = []
        for i in range(N - 1):
            if bad[i] or bad[i + 1]:
                continue
            for j in range(2):
                a, b, c, d = i * 3 + j, (i + 1) * 3 + j, (i + 1) * 3 + j + 1, i * 3 + j + 1
                F.append((a, b, c))
                F.append((a, c, d))
        F = np.array(F, np.int64).reshape(-1, 3)
        # normals up
        P = V[F]
        cz = (P[:, 1, 0] - P[:, 0, 0]) * (P[:, 2, 1] - P[:, 0, 1]) - (P[:, 2, 0] - P[:, 0, 0]) * (P[:, 1, 1] - P[:, 0, 1])
        F[cz < 0] = F[cz < 0][:, [0, 2, 1]]
        Vs.append(V)
        Fs.append(F + base)
        Us.append(U)
        Is.append(np.repeat(np.arange(N), 3))
        base += len(V)
    return np.vstack(Vs), np.vstack(Fs), np.vstack(Us), np.concatenate(Is)
