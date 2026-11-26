"""
regrade_sprites.py - re-assembles the tree sprite atlases from the raw renders in
textures/sprites/_tmp and applies a colour grade, without re-rendering anything.

    python regrade_sprites.py            (plain Python with numpy + Pillow)

The raw renders are lit with a bright sun, which washes the leaves out; the grade deepens the greens
so the trees sit in a forest rather than glow.
"""
import os
import json
import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "textures", "sprites")
TMP = os.path.join(OUT, "_tmp")
VIEWS = (0, 60, 120)

# key: (hue shift in 1/255 of the colour wheel, saturation x, value x)
GRADES = {
    "fir_a": (3, 1.00, 0.84),
    "fir_b": (3, 1.00, 0.84),
    "fir_c": (3, 1.00, 0.84),
    "broad_a": (15, 1.12, 0.70),
}


def grade(rgba, hs, sat, val, trunk_fix=False):
    a = rgba[..., 3]
    hsv = np.asarray(Image.fromarray(rgba[..., :3]).convert("HSV"), dtype=np.float32)
    if trunk_fix:
        # the scanned trunk is almost white: pale, unsaturated, bright pixels become grey-brown bark
        m = ((hsv[..., 1] < 80) & (hsv[..., 2] > 120)).astype(np.float32)
        m = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)),
                       dtype=np.float32) / 255.0
        hsv[..., 0] = hsv[..., 0] * (1 - m) + 2 * m
        hsv[..., 1] = hsv[..., 1] * (1 - m) + 62 * m
        hsv[..., 2] = hsv[..., 2] * (1 - m * 0.62)
    hsv[..., 0] = (hsv[..., 0] + hs) % 256
    hsv[..., 1] = np.clip(hsv[..., 1] * sat, 0, 255)
    hsv[..., 2] = np.clip(hsv[..., 2] * val, 0, 255)
    rgb = np.asarray(Image.fromarray(hsv.astype(np.uint8), "HSV").convert("RGB"))
    return np.dstack([rgb, a])


def dilate_rgb(rgba, passes=4):
    """spread opaque colours into transparent texels so mip-mapping never shows dark halos"""
    a = rgba[..., 3:4].astype(np.float32) / 255.0
    rgb = rgba[..., :3].astype(np.float32)
    cov = (a > 0.02).astype(np.float32)
    cur, curc = rgb * cov, cov
    for _ in range(passes):
        im = Image.fromarray(np.clip(cur, 0, 255).astype(np.uint8))
        imc = Image.fromarray((curc[..., 0] * 255).astype(np.uint8))
        b = np.asarray(im.filter(ImageFilter.GaussianBlur(3)), dtype=np.float32)
        bc = np.asarray(imc.filter(ImageFilter.GaussianBlur(3)), dtype=np.float32)[..., None] / 255.0
        fill = b / np.maximum(bc, 1e-3)
        newcov = (bc > 0.01).astype(np.float32)
        cur = np.where(curc > 0, cur, fill * newcov)
        curc = np.maximum(curc, newcov)
    out = np.where(cov > 0, rgb, cur)
    return np.clip(np.concatenate([out, rgba[..., 3:4].astype(np.float32)], axis=-1), 0, 255).astype(np.uint8)


if __name__ == "__main__":
    meta = json.load(open(os.path.join(OUT, "sprites.json")))
    for key in meta:
        files = [os.path.join(TMP, "%s_%d.png" % (key, v)) for v in VIEWS]
        if not all(os.path.exists(f) for f in files):
            print("skip", key, "(no raw renders)")
            continue
        hs, sat, val = GRADES.get(key, (0, 1, 1))
        tiles = []
        for f in files:
            im = np.asarray(Image.open(f).convert("RGBA"))
            tiles.append(dilate_rgb(grade(im, hs, sat, val, trunk_fix=key.startswith("broad"))))
        Image.fromarray(np.concatenate(tiles, axis=1)).save(os.path.join(OUT, key + ".png"))
        print("regraded", key)
