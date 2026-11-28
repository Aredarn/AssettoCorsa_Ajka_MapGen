"""Brown trunks in the baked tree sprites (the driver, v79: "the trunks are not brown").

The bark pixels (grey, not green-dominant, opaque) of every broadleaf sprite are recoloured to a warm grey-brown:
the lit trunk at ~TARGET sRGB, the shading kept. Works from textures/sprites/_pre_brown (the first run keeps a copy
there), so re-running is safe. python trunk_brown.py"""
import os
import shutil
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SPR = os.path.join(HERE, "textures", "sprites")
ORIG = os.path.join(SPR, "_pre_brown")             # the sprites as they were before this pass (v78)
TARGET = 84.0
TINT = np.array([1.22, 0.97, 0.74], np.float32)          # warm brown (beech is greyer: a little less)
KEYS = [k[:-4] for k in os.listdir(SPR) if k.endswith(".png") and not k.startswith(("fir", "fern", "nettle", "tallgrass",
                                                                                     "bush", "shrub"))]


def brown(key):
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
    w = np.clip((0.30 - sat) / 0.12, 0, 1) * np.clip((10.0 - green) / 8.0, 0, 1) * (al > 0)
    lum = rgb.mean(-1)
    bark = (w > 0.5) & (al > 200)
    if not bark.any():
        print("%-14s no bark found" % key)
        return
    cur = float(np.percentile(lum[bark], 85))
    f = TARGET / max(cur, 1.0)
    tint = TINT if not key.startswith(("beech", "bkbeech")) else 1.0 + (TINT - 1.0) * 0.6
    new = np.clip(lum[..., None] * f, 0, 200) * tint[None, None, :]
    a[..., :3] = rgb * (1 - w[..., None]) + new * w[..., None]
    a[..., :3] = np.clip(a[..., :3], 0, 255)
    Image.fromarray(a.astype(np.uint8), "RGBA").save(dst)
    print("%-14s lit bark %.0f -> %.0f brown  (%.1f%% of visible pixels)" % (key, cur, TARGET,
                                                                           100.0 * (w > 0.05).sum() / max(1, (al > 0).sum())))


if __name__ == "__main__":
    for k in sorted(KEYS):
        brown(k)
