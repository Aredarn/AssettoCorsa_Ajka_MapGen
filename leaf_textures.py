"""
leaf_textures.py - painted single-leaf textures (RGBA) for the Sapling-generated broadleaf trees.

One leaf per card, base at the bottom (v = 0), tip at the top. The card's width:length ratio is the
leaf's, so the texture is non-square: beech 0.55, oak 0.62.
    textures/leaf_beech.png   smooth ovate leaf, parallel lateral veins, a pointed tip
    textures/leaf_oak.png     lobed leaf with rounded lobes and a short stalk
"""
import os
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
SS = 4                      # supersampling for clean edges


def _outline(fn, n=60, h=1.0):
    """leaf outline points (x in -0.5..0.5, y in 0..1) from a half-width function w(t)"""
    ts = np.linspace(0, 1, n)
    right = [(0.5 + fn(t), 1 - t) for t in ts]
    left = [(0.5 - fn(t), 1 - t) for t in ts[::-1]]
    return right + left


def _paint(w, h, outline, base, lateral, name, veins=7, vein_angle=52, serrate=0.0, stalk=0.06, seed=3):
    rng = np.random.default_rng(seed)
    W, H = w * SS, h * SS
    img = Image.new("RGBA", (W, H), (base[0], base[1], base[2], 0))
    d = ImageDraw.Draw(img)
    pts = [(x * W, y * H) for x, y in outline]
    d.polygon(pts, fill=base + (255,))
    # shading: darker toward the edge, lighter toward the middle, a bit lighter at the tip
    yy, xx = np.mgrid[0:H, 0:W]
    cx = (xx / W - 0.5) * 2
    shade = 1.0 - 0.22 * np.abs(cx) ** 1.5 + 0.08 * (1 - yy / H)
    arr = np.asarray(img, dtype=np.float32)
    arr[..., :3] *= shade[..., None]
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(img)
    # midrib and lateral veins (lighter)
    rib = tuple(int(c) for c in lateral) + (255,)
    mid_x = W / 2
    top, bot = H * (stalk + 0.02), H * (1 - 0.04)
    d.line((mid_x, H * (1 - stalk * 0.2), mid_x, top), fill=rib, width=max(2, int(1.2 * SS)))
    for i in range(veins):
        f = (i + 1) / (veins + 1)
        y0 = bot - (bot - top) * (f * 0.92)
        ln = (W * 0.43) * (1 - f) ** 0.55 * 0.95
        a = math.radians(vein_angle)
        for s in (-1, 1):
            d.line((mid_x, y0, mid_x + s * ln * math.sin(a) * 1.2, y0 - ln * math.cos(a) * 0.55),
                   fill=tuple(int(c * 0.93) for c in lateral) + (255,), width=max(1, int(0.8 * SS)))
    img = img.filter(ImageFilter.GaussianBlur(0.6 * SS / 2))
    a = np.asarray(img, dtype=np.float32)
    a[..., :3] *= (1 + 0.05 * rng.standard_normal((H, W, 1)))           # tiny mottling
    img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA").resize((w, h), Image.LANCZOS)
    # bleed colour into transparent texels so mip-maps never show a dark fringe
    arr = np.asarray(img).copy()
    col = np.array(base, np.float32)
    mask = arr[..., 3] < 8
    arr[mask, :3] = col
    out = os.path.join(HERE, "textures", name)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    Image.fromarray(arr, "RGBA").save(out)
    return out


def make_beech(w=176, h=320):
    def half(t):
        # ovate, widest at ~40 % of the length, acuminate tip, rounded base
        body = math.sin(math.pi * min(1.0, t ** 0.78)) ** 0.9
        tip = 1.0 if t < 0.82 else max(0.0, 1 - ((t - 0.82) / 0.18) ** 0.75)
        stalk = 0.0 if t < 0.0 else 1.0
        wave = 1 + 0.035 * math.sin(t * 40)                                # slightly wavy margin
        return 0.5 * 0.98 * body * tip * stalk * wave
    return _paint(w, h, _outline(half, 80), (62, 104, 34), (150, 176, 88), "leaf_beech.png", veins=8, vein_angle=48)


def make_oak(w=200, h=320):
    def half(t):
        # obovate base shape with 4-5 rounded lobes on each side
        body = math.sin(math.pi * min(1.0, t ** 0.7)) ** 0.8
        lobes = 0.72 + 0.28 * abs(math.sin(t * math.pi * 5.0 + 0.6))
        base = min(1.0, t / 0.12)
        return 0.5 * 0.97 * body * lobes * base
    return _paint(w, h, _outline(half, 140), (52, 96, 30), (140, 168, 80), "leaf_oak.png", veins=6, vein_angle=58)


if __name__ == "__main__":
    print(make_beech())
    print(make_oak())
    from PIL import Image as I
    a = I.open(os.path.join(HERE, "textures", "leaf_beech.png"))
    b = I.open(os.path.join(HERE, "textures", "leaf_oak.png"))
    sheet = I.new("RGB", (a.width + b.width + 30, 340), (140, 175, 215))
    sheet.paste(a, (10, 10), a)
    sheet.paste(b, (a.width + 20, 10), b)
    sheet.save(os.path.join(HERE, "textures", "_leaf_prev.png"))


def make_cluster(src_name, out_name, n_leaves=9, seed=5, size=(288, 320), leaf_frac=0.38):
    """a twig carrying a handful of leaves, for use as one leaf card (the generator scatters thousands of cards)"""
    rng = np.random.default_rng(seed)
    leaf = Image.open(os.path.join(HERE, "textures", src_name)).convert("RGBA")
    W, H = size
    img = Image.new("RGBA", (W * 2, H * 2), (60, 100, 36, 0))
    d = ImageDraw.Draw(img)
    cx, base_y = W, int(H * 2 * 0.97)
    top_y = int(H * 2 * 0.07)
    d.line((cx, base_y, cx, top_y + 20), fill=(86, 66, 46, 255), width=6)        # twig
    leaves = []
    for i in range(n_leaves):
        f = (i + 0.5) / n_leaves
        y = base_y - (base_y - top_y) * (0.15 + 0.80 * f)
        side = -1 if i % 2 == 0 else 1
        ang = side * rng.uniform(32, 66)
        sc = leaf_frac * (1.0 - 0.28 * f) * rng.uniform(0.85, 1.12)
        leaves.append((f, y, ang, sc))
    leaves.append((1.0, top_y + 18, rng.uniform(-8, 8), leaf_frac * 0.72))     # terminal leaf
    for f, y, ang, sc in sorted(leaves, key=lambda t: t[1], reverse=True):       # low leaves behind
        lh = int(H * 2 * sc)
        lw = int(lh * leaf.width / leaf.height)
        l = leaf.resize((lw, lh), Image.LANCZOS)
        arr = np.asarray(l, dtype=np.float32)
        arr[..., :3] *= rng.uniform(0.82, 1.12)
        l = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
        r = l.rotate(-ang, resample=Image.BICUBIC, expand=True)                 # leaf grows along +up; rotate about its base
        # base of the leaf (bottom centre) sits on the twig: place so that rotated base lands at (cx, y)
        bx, by = lw / 2, lh
        th = math.radians(-ang)
        # rotated position of the base relative to the unrotated image centre
        ox, oy = bx - lw / 2, by - lh / 2
        rx = ox * math.cos(th) + oy * math.sin(th)
        ry = -ox * math.sin(th) + oy * math.cos(th)
        px = int(cx - (r.width / 2 + rx))
        py = int(y - (r.height / 2 + ry))
        img.alpha_composite(r, (px, py)) if (0 <= px and 0 <= py and px + r.width <= img.width and py + r.height <= img.height) \
            else img.paste(r, (px, py), r)
    img = img.resize((W, H), Image.LANCZOS)
    arr = np.asarray(img).copy()
    arr[arr[..., 3] < 8, :3] = (60, 100, 36)
    out = os.path.join(HERE, "textures", out_name)
    Image.fromarray(arr, "RGBA").save(out)
    return out


def make_clusters():
    make_beech()
    make_oak()
    a = make_cluster("leaf_beech.png", "cluster_beech.png", n_leaves=9, seed=5)
    b = make_cluster("leaf_oak.png", "cluster_oak.png", n_leaves=8, seed=9, leaf_frac=0.36)
    return a, b
