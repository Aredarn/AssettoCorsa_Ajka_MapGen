"""
terrain_textures.py - procedural, tileable ground textures (numpy + Pillow only).

  grass_diff/nrm.png   meadow: layered blades, dry and lush patches, bare soil, a few flowers
  forest_diff/nrm.png  forest floor: leaf litter, pine needles, twigs, moss, dark gaps
  rock_diff/nrm.png    limestone: strata, cracks, lichen, rust and weathering streaks

Every tile wraps in both directions. The albedo is 2048 px, the normal map 1024 px.
Normal maps use the OpenGL convention (+Y up); flip green for DirectX.
"""
import os
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from road_textures import _fbm, _blur

S = 2048


def _oriented(rng, angle, along, across, size=S):
    """periodic streak noise: features `along` px long and `across` px wide, running at `angle`"""
    f = np.fft.rfft2(rng.standard_normal((size, size)))
    fy = np.fft.fftfreq(size)[:, None]
    fx = np.fft.rfftfreq(size)[None, :]
    c, s = math.cos(angle), math.sin(angle)
    fa = fx * c + fy * s
    fp = -fx * s + fy * c
    sa = 1.0 / (2 * math.pi * along)
    sp = 1.0 / (2 * math.pi * across)
    f *= np.exp(-0.5 * ((fa / sa) ** 2 + (fp / sp) ** 2))
    f[0, 0] = 0
    out = np.fft.irfft2(f, s=(size, size))
    return out / (out.std() + 1e-9)


def _smooth01(a, lo, hi):
    t = np.clip((a - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def _lerp(a, b, t):
    return a + (b - a) * t[..., None]


def _wrap_draw(fn, x, y, margin):
    """call fn(dx, dy) for every wrap-around copy needed so a shape near an edge tiles"""
    for dx in (-S, 0, S):
        for dy in (-S, 0, S):
            if -margin <= x + dx <= S + margin and -margin <= y + dy <= S + margin:
                fn(dx, dy)


def _normal(h, strength):
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5
    n = np.dstack([-gx * strength, -gy * strength, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return ((n * 0.5 + 0.5) * 255).astype(np.uint8)


def _save(out_dir, name, rgb, height, strength):
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).save(os.path.join(out_dir, name + "_diff.png"))
    n = Image.fromarray(_normal(height, strength)).resize((1024, 1024), Image.LANCZOS)
    n.save(os.path.join(out_dir, name + "_nrm.png"))


# --------------------------------------------------------------------------- grass
def make_grass(out_dir, seed):
    rng = np.random.default_rng(seed)
    big = _fbm(S, S, rng, 1.7)
    mid = _fbm(S, S, rng, 1.1)
    grain = _fbm(S, S, rng, 0.35)

    # blades: five streak layers at different angles, each visible in smooth random patches
    blade = np.zeros((S, S))
    wsum = np.zeros((S, S))
    for k in range(5):
        ang = k * math.pi / 5 + rng.uniform(-0.2, 0.2)
        wgt = _smooth01(_fbm(S, S, rng, 2.2), -0.6, 0.9) + 0.15
        blade += wgt * _oriented(rng, ang, along=10, across=1.1)
        wsum += wgt ** 2
    blade /= np.sqrt(wsum)

    dark = np.array([40.0, 60.0, 27.0])
    lush = np.array([74.0, 104.0, 38.0])
    dry = np.array([142.0, 134.0, 68.0])
    q = np.clip(0.48 + 0.20 * big + 0.10 * mid, 0, 1)
    lo = _lerp(dark, lush, np.clip(q * 2, 0, 1))
    hi = _lerp(lush, dry, np.clip(q * 2 - 1, 0, 1))
    rgb = np.where((q < 0.5)[..., None], lo, hi)

    lum = 1.0 + 0.20 * blade + 0.07 * grain
    lum *= 1.0 - 0.30 * np.clip(-blade - 0.4, 0, 1)             # dark gaps between blades
    rgb = rgb * lum[..., None]

    soil = _smooth01(big + 0.4 * mid, 1.9, 2.6)                    # bare patches
    rgb = _lerp(rgb, np.array([112.0, 92.0, 64.0]) * (1 + 0.1 * grain)[..., None], soil * 0.7)

    img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    cols = [(236, 232, 214), (232, 206, 70), (150, 110, 170), (240, 240, 240)]
    for _ in range(140):                                             # clover / small flowers
        x, y = rng.uniform(0, S), rng.uniform(0, S)
        r = rng.uniform(1.5, 3.2)
        col = cols[int(rng.integers(0, len(cols)))]
        _wrap_draw(lambda dx, dy: d.ellipse((x + dx - r, y + dy - r, x + dx + r, y + dy + r), fill=col),
                   x, y, 6)
    rgb = np.asarray(img.filter(ImageFilter.GaussianBlur(0.5)), dtype=np.float32)

    h = 0.55 * blade + 0.25 * grain + 0.15 * mid
    _save(out_dir, "grass", rgb, h, 0.9)


# --------------------------------------------------------------------------- forest floor
def make_forest(out_dir, seed):
    rng = np.random.default_rng(seed + 1)
    big = _fbm(S, S, rng, 1.6)
    mid = _fbm(S, S, rng, 1.0)
    grain = _fbm(S, S, rng, 0.4)

    base = np.array([58.0, 44.0, 31.0])
    rgb0 = base[None, None, :] * (1 + 0.14 * big + 0.08 * mid)[..., None]
    img = Image.fromarray(np.clip(rgb0, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    hmap = Image.new("L", (S, S), 90)
    hd = ImageDraw.Draw(hmap)

    pal = [(112, 78, 38), (140, 96, 44), (96, 64, 32), (78, 56, 30), (150, 118, 60), (88, 70, 38),
           (122, 86, 40), (70, 52, 30)]
    for _ in range(3800):                                            # leaf litter
        x, y = rng.uniform(0, S), rng.uniform(0, S)
        L, Wd = rng.uniform(16, 44), rng.uniform(7, 18)
        a = rng.uniform(0, math.pi)
        c, s = math.cos(a), math.sin(a)
        pts = []
        for t in np.linspace(0, 2 * math.pi, 14, endpoint=False):
            px_, py_ = math.cos(t) * L / 2, math.sin(t) * Wd / 2 * (1 - 0.35 * math.cos(t))
            pts.append((px_ * c - py_ * s, px_ * s + py_ * c))
        col = pal[int(rng.integers(0, len(pal)))]
        j = int(rng.integers(-14, 14))
        col = tuple(int(np.clip(v + j, 0, 255)) for v in col)
        z = int(rng.integers(100, 255))
        _wrap_draw(lambda dx, dy: (d.polygon([(x + dx + p[0], y + dy + p[1]) for p in pts], fill=col),
                                   hd.polygon([(x + dx + p[0], y + dy + p[1]) for p in pts], fill=z)),
                   x, y, 40)
    for _ in range(90):                                              # twigs
        x, y = rng.uniform(0, S), rng.uniform(0, S)
        L = rng.uniform(40, 170)
        a = rng.uniform(0, math.pi)
        e = (x + math.cos(a) * L, y + math.sin(a) * L)
        col = (50, 38, 28) if rng.random() < 0.6 else (88, 70, 50)
        wdt = int(rng.integers(1, 4))
        _wrap_draw(lambda dx, dy: (d.line((x + dx, y + dy, e[0] + dx, e[1] + dy), fill=col, width=wdt),
                                   hd.line((x + dx, y + dy, e[0] + dx, e[1] + dy), fill=200, width=wdt)),
                   x, y, 180)
    rgb = np.asarray(img.filter(ImageFilter.GaussianBlur(0.7)), dtype=np.float32)
    hh = np.asarray(hmap.filter(ImageFilter.GaussianBlur(1.2)), dtype=np.float32) / 255.0

    # pine needles: light tan streaks over everything
    needles = np.zeros((S, S))
    for k in range(4):
        needles += _oriented(rng, rng.uniform(0, math.pi), along=12, across=0.9) * \
            _smooth01(_fbm(S, S, rng, 2.0), -0.4, 1.0)
    rgb = rgb + 9.0 * needles[..., None] * np.array([1.0, 0.85, 0.6])[None, None, :]

    # moss patches
    moss = _smooth01(_fbm(S, S, rng, 1.5) + 0.3 * mid, 1.0, 1.9)
    moss_col = np.array([58.0, 86.0, 38.0])[None, None, :] * (1 + 0.15 * grain)[..., None]
    rgb = _lerp(rgb, moss_col, moss * 0.6)

    # shadowed gaps and overall luminance variation
    rgb = rgb * (1 - 0.35 * np.clip(0.5 - hh, 0, 0.5))[..., None] * (1 + 0.05 * grain)[..., None]

    h = 2.0 * hh + 0.4 * needles + 0.25 * grain
    _save(out_dir, "forest", rgb, h * 3.0, 0.9)


# --------------------------------------------------------------------------- rock
def _blocks(rng, n, flat, warp):
    """periodic, warped Voronoi: returns F1, F2-F1 (px) and the id of the nearest seed"""
    x = np.arange(S, dtype=np.float32)[None, :]
    y = np.arange(S, dtype=np.float32)[:, None]
    wx = (x + warp * _fbm(S, S, rng, 1.4).astype(np.float32)) % S
    wy = (y + warp * _fbm(S, S, rng, 1.4).astype(np.float32)) % S
    sx = rng.uniform(0, S, n)
    sy = rng.uniform(0, S, n)
    f1 = np.full((S, S), 1e9, np.float32)
    f2 = np.full((S, S), 1e9, np.float32)
    ident = np.zeros((S, S), np.int32)
    for i in range(n):
        dx = np.abs(wx - sx[i])
        dx = np.minimum(dx, S - dx)
        dy = np.abs(wy - sy[i])
        dy = np.minimum(dy, S - dy) * flat          # flat > 1 makes wide, thin slabs
        d = np.sqrt(dx * dx + dy * dy)
        closer = d < f1
        f2 = np.where(closer, f1, np.minimum(f2, d))
        ident = np.where(closer, i, ident)
        f1 = np.where(closer, d, f1)
    return f1, f2 - f1, ident


def make_rock(out_dir, seed):
    """bedded limestone: flat irregular blocks separated by dark joints"""
    rng = np.random.default_rng(seed + 2)
    big = _fbm(S, S, rng, 1.5)
    mid = _fbm(S, S, rng, 1.0)
    grain = _fbm(S, S, rng, 0.35)

    f1, gap, ident = _blocks(rng, 70, 1.9, 60.0)
    f1b, gapb, identb = _blocks(rng, 260, 1.5, 25.0)              # finer fracturing
    joint = np.clip(1 - gap / 14.0, 0, 1) ** 1.4
    joint = np.maximum(joint, 0.55 * np.clip(1 - gapb / 8.0, 0, 1) ** 1.6)
    joint = _blur(joint.astype(np.float32), 0.9)
    edge_ao = np.clip(1 - gap / 70.0, 0, 1)                      # rounded blocks: darker near joints

    tone = rng.uniform(0.84, 1.10, 70)[ident]                    # every block its own shade
    tint = rng.uniform(-1, 1, 70)[ident]

    base = np.array([150.0, 144.0, 131.0])
    warm = np.array([172.0, 150.0, 122.0])
    rgb = _lerp(base[None, None, :] * np.ones((S, S, 1)), warm[None, None, :] * np.ones((S, S, 1)),
                np.clip(0.5 + 0.5 * tint, 0, 1) * 0.55)
    lum = tone * (1.0 + 0.08 * mid + 0.06 * big + 0.07 * grain) * (1 - 0.22 * edge_ao)
    rgb = rgb * lum[..., None]

    streak = _smooth01(_oriented(rng, math.pi / 2 + 0.05, along=140, across=6), 0.9, 2.6)
    rgb = rgb * (1 - 0.14 * streak)[..., None]                    # faint run-off stains
    rust = _smooth01(big + 0.5 * mid, 0.9, 2.0)
    rgb = _lerp(rgb, rgb * np.array([1.12, 0.96, 0.80]), rust * 0.35)
    lichen = _smooth01(_fbm(S, S, rng, 1.2) + 0.3 * grain, 1.0, 1.9)
    rgb = _lerp(rgb, np.array([112.0, 122.0, 88.0]) * lum[..., None], lichen * 0.40)
    rgb = rgb * (1 - 0.72 * joint)[..., None]                     # dark joints

    blockh = rng.uniform(-1.5, 1.5, 70)[ident]
    h = blockh + 0.05 * np.minimum(gap, 40.0) + 0.9 * grain + 0.5 * mid - 7.0 * joint
    _save(out_dir, "rock", rgb, h, 1.3)


def make_terrain_textures(out_dir, seed=11):
    os.makedirs(out_dir, exist_ok=True)
    make_grass(out_dir, seed)
    make_forest(out_dir, seed)
    make_rock(out_dir, seed)
    return {k: (os.path.join(out_dir, k + "_diff.png"), os.path.join(out_dir, k + "_nrm.png"))
            for k in ("grass", "forest", "rock")}


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    print(make_terrain_textures(os.path.join(here, "textures")))
