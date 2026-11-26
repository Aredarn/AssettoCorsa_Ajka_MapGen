"""
road_textures.py - procedural, tileable road textures (numpy + Pillow only).

One tile covers the full road width (u) and TILE_LEN metres of road (v).
  road_diff.png : albedo   (asphalt grain, wheel-path wear, dusty edges, cracks, patches,
                            white edge lines + dashed centre line with paint wear)
  road_nrm.png  : normal map, OpenGL convention (+Y up). Flip the green channel for DirectX.
The tile wraps in v (along the road), so repeating it never shows a seam.
"""
import os
import numpy as np
from PIL import Image, ImageFilter

TILE_W = 1024       # px across the road
TILE_H = 2048       # px along the road


def _fbm(H, W, rng, a):
    """periodic noise with amplitude spectrum ~ 1/f^a, unit std"""
    f = np.fft.rfft2(rng.standard_normal((H, W)))
    fy = np.fft.fftfreq(H)[:, None]
    fx = np.fft.rfftfreq(W)[None, :]
    r = np.sqrt(fx ** 2 + fy ** 2)
    r[0, 0] = 1.0
    f *= r ** (-a)
    f[0, 0] = 0
    out = np.fft.irfft2(f, s=(H, W))
    return out / (out.std() + 1e-9)


def _blur(a, radius):
    im = Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(radius)), dtype=np.float32) / 255.0


def make_road_textures(out_dir, road_width, tile_len, seed=7, markings=True):
    os.makedirs(out_dir, exist_ok=True)
    H, W = TILE_H, TILE_W
    rng = np.random.default_rng(seed)
    ux = ((np.arange(W) + 0.5) / W * road_width)[None, :]       # m across, 0 = right edge
    vy = ((np.arange(H) + 0.5) / H * tile_len)[:, None]         # m along (row index == v)
    px_u = road_width / W
    px_v = tile_len / H

    big = _fbm(H, W, rng, 1.6)
    mid = _fbm(H, W, rng, 1.0)
    fine = _fbm(H, W, rng, 0.45)
    white = rng.standard_normal((H, W)).astype(np.float32)
    grain = 0.6 * fine + 0.4 * white

    # wheel paths: polished, slightly darker, finer grain
    lane = road_width / 4.0
    wp = np.zeros((1, W), np.float32)
    for c in (lane - 0.85, lane + 0.85, 3 * lane - 0.85, 3 * lane + 0.85):
        wp += np.exp(-0.5 * ((ux - c) / 0.30) ** 2)
    wp = np.clip(wp, 0, 1)

    # cracks: long, nearly straight longitudinal cracks + a few short transverse ones
    crack = np.zeros((H, W), np.float32)
    for k in range(9):
        longi = k < 5
        x = rng.uniform(0.5, W - 0.5)
        y = rng.uniform(0, H)
        ang0 = np.pi / 2 if longi else 0.0
        ang = ang0 + rng.normal(0, 0.06 if longi else 0.35)
        for _ in range(int(rng.integers(500, 1500)) if longi else int(rng.integers(120, 360))):
            ang += rng.normal(0, 0.022) - 0.01 * (ang - ang0)
            x += np.cos(ang)
            y += np.sin(ang)
            if 0 <= x < W:
                crack[int(y) % H, int(x)] = 1.0
    crack = np.clip(_blur(crack, 0.8) * 3.2, 0, 1) * 0.7

    # soft repair / oil-stain blobs (irregular, low contrast)
    patch = _blur(np.clip((big - 1.7) * 1.5, 0, 1).astype(np.float32), 5.0)
    patch = np.clip(patch * 3.0, 0, 1)

    # ---------------- albedo
    lum = 1.0 + 0.07 * big + 0.045 * mid
    lum = lum * (1.0 - 0.17 * wp) * (1.0 - 0.09 * patch)
    amp = 0.085 * (1.0 - 0.45 * wp) * (1.0 - 0.3 * patch)
    lum = lum + amp * grain
    agg = rng.random((H, W))
    lum = lum + 0.30 * (agg > 0.987) - 0.20 * (agg < 0.012)       # bright / dark aggregate
    lum = lum * (1.0 - 0.60 * crack)
    base = np.array([72.0, 71.0, 69.0])
    rgb = base[None, None, :] * lum[..., None]

    # dusty, lighter edges
    d = np.minimum(ux, road_width - ux)
    dust = np.exp(-d / 0.20) * np.clip(0.55 + 0.25 * mid, 0.1, 1.0)
    dust_col = np.array([126.0, 117.0, 102.0])
    rgb = rgb * (1 - 0.65 * dust[..., None]) + dust_col[None, None, :] * 0.65 * dust[..., None]

    # road markings
    paint = np.zeros((H, W), np.float32)
    if markings:
        def band(c, w):
            return np.clip((w / 2 - np.abs(ux - c)) / px_u + 0.5, 0, 1)
        edge = np.maximum(band(0.28, 0.12), band(road_width - 0.28, 0.12))
        t = vy % tile_len
        dash = np.clip(t / px_v + 0.5, 0, 1) * np.clip((3.0 - t) / px_v + 0.5, 0, 1)   # 3 m dash / 9 m gap
        centre = band(road_width / 2, 0.12) * dash
        cov = np.maximum(edge, centre)
        chip = 0.5 * _fbm(H, W, rng, 0.8) + 0.8 * white
        paint = cov * np.clip(0.86 + 0.30 * chip, 0.30, 1.0)
        paint_col = np.array([226.0, 226.0, 218.0])[None, None, :] * (0.92 + 0.05 * mid[..., None])
        rgb = rgb * (1 - 0.92 * paint[..., None]) + paint_col * 0.92 * paint[..., None]

    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).save(os.path.join(out_dir, "road_diff.png"))

    # ---------------- normal map
    h = (0.55 * fine + 0.45 * white) * (1.0 - 0.45 * wp)
    h = _blur(np.clip(h * 0.18 + 0.5, 0, 1), 0.7) * 6.0 + 0.9 * (agg > 0.987) - 3.0 * crack - 0.2 * paint
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5
    strength = 1.1
    n = np.dstack([-gx * strength, -gy * strength, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    # rows of the array run along +v, images are stored top row first, so flip for Blender/AC
    nrm = ((n * 0.5 + 0.5) * 255).astype(np.uint8)
    Image.fromarray(np.flipud(nrm)).save(os.path.join(out_dir, "road_nrm.png"))
    # albedo must be flipped the same way (row 0 == v 0 == image bottom)
    d_img = Image.open(os.path.join(out_dir, "road_diff.png"))
    d_img.transpose(Image.FLIP_TOP_BOTTOM).save(os.path.join(out_dir, "road_diff.png"))
    return os.path.join(out_dir, "road_diff.png"), os.path.join(out_dir, "road_nrm.png")


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    print(make_road_textures(os.path.join(here, "textures"), 7.0, 12.0))
