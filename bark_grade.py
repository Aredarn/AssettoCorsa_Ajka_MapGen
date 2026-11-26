"""Darken the bark in the baked broadleaf sprites.

The Sapling bakes give the trunks/limbs a light grey (~130 sRGB) while the leaves sit at ~40-60. Assetto Corsa's
ksTree shader lifts both, so the bark clipped to white in game. This pulls low-saturation (bark) pixels down to a
mid-dark grey-brown. Works from a kept copy of the original bake (textures/sprites/_orig), so re-running is safe.

Run with any Python that has numpy + Pillow:  python bark_grade.py
"""
import os
import shutil
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SPR = os.path.join(HERE, "textures", "sprites")
ORIG = os.path.join(SPR, "_orig")

# sprite -> (target bark brightness in sRGB, warm tint)
GRADE = {
    "beech_a": (78.0, (1.00, 1.00, 0.97)),   # beech: smooth grey bark
    "beech_b": (78.0, (1.00, 1.00, 0.97)),
    "oak_a": (64.0, (1.05, 0.98, 0.90)),     # oak: darker, browner
}


def grade(key, target, tint):
    src = os.path.join(ORIG, key + ".png")
    dst = os.path.join(SPR, key + ".png")
    if not os.path.exists(src):
        os.makedirs(ORIG, exist_ok=True)
        shutil.copy2(dst, src)
    a = np.asarray(Image.open(src).convert("RGBA")).astype(np.float32)
    rgb, al = a[..., :3], a[..., 3]
    mx, mn = rgb.max(-1), rgb.min(-1)
    sat = (mx - mn) / np.maximum(mx, 1.0)
    green = rgb[..., 1] - np.maximum(rgb[..., 0], rgb[..., 2])
    # bark weight: grey and not green-dominant; fades out over a small range so leaf edges are not banded
    w = np.clip((0.24 - sat) / 0.12, 0, 1) * np.clip((14.0 - green) / 10.0, 0, 1) * (al > 0)
    lum = rgb.mean(-1)
    bark = (w > 0.5) & (al > 200) & (lum > 30)
    cur = float(np.percentile(lum[bark], 85)) if bark.any() else target     # the lit trunk, not the dark twigs
    f = min(1.0, target / max(cur, 1.0))
    scale = 1.0 - w * (1.0 - f)
    out = rgb * scale[..., None]
    out = out * (1.0 + w[..., None] * (np.array(tint, np.float32) - 1.0))
    a[..., :3] = np.clip(out, 0, 255)
    Image.fromarray(a.astype(np.uint8), "RGBA").save(dst)
    print("%-8s lit bark %.0f -> %.0f  (%.0f%% of visible pixels touched)" % (
        key, cur, cur * f, 100.0 * (w > 0.05).sum() / max(1, (al > 0).sum())))


if __name__ == "__main__":
    for k, (t, tint) in GRADE.items():
        grade(k, t, tint)
