"""
ground_grade.py - shift the grass ground textures from lime-yellow to the deeper blue-green of Bakony verges
(compared with Street View / Mapillary photos of road 8301). Works from textures/_orig copies; safe to re-run.
"""
import os
import shutil
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(HERE, "textures")
ORIG = os.path.join(TEX, "_orig")
# file -> (rgb gain, share of green added to blue)
GRADE = {
    "grass_diff.png": ((0.84, 0.96, 1.10), 0.12),
    "terrain_meadow_diff.png": ((0.86, 0.97, 1.0), 0.38),
    "terrain_alfalfa_diff.png": ((0.90, 0.95, 1.04), 0.05),
    # leaf litter under the canopy is in shade most of the day (Street View km 3.3 / 8.1): darker, less orange
    "forest_diff.png": ((0.66, 0.68, 0.70), 0.0),
}

# village textures: Street View 2024 (Bakonykoppany, Bakonybel) shows dull brown-red and grey tile roofs and
# off-white / pale beige plaster, not the bright orange clay of the scans. file -> (saturation kept, brightness)
DESAT = {
    "det_roof_clay_diff.png": (0.55, 0.80),
    "det_roof_clay2_diff.png": (0.60, 0.82),
    "det_wall_yellow_diff.png": (0.60, 0.95),
    "det_wall_beige_diff.png": (0.75, 0.95),
}


def desat(fn, keep, gain):
    src, dst = os.path.join(ORIG, fn), os.path.join(TEX, fn)
    if not os.path.exists(dst):
        return
    if not os.path.exists(src):
        shutil.copy2(dst, src)
    a = np.asarray(Image.open(src).convert("RGB")).astype(np.float32)
    g = (a @ np.array([0.299, 0.587, 0.114], np.float32))[..., None]
    out = (g + (a - g) * keep) * gain
    Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).save(dst)
    print(fn, a.reshape(-1, 3).mean(0).round(0), "->", out.reshape(-1, 3).mean(0).round(0))


if __name__ == "__main__":
    # (the village textures are graded in detail_textures.SCANS - they are rebuilt from the scans on every build)
    os.makedirs(ORIG, exist_ok=True)
    for fn, (gain, blue) in GRADE.items():
        src, dst = os.path.join(ORIG, fn), os.path.join(TEX, fn)
        if not os.path.exists(dst):
            continue
        if not os.path.exists(src):
            shutil.copy2(dst, src)
        im = Image.open(src)
        a = np.asarray(im.convert("RGB")).astype(np.float32)
        out = a * np.array(gain, np.float32)
        out[..., 2] += blue * a[..., 1]
        Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).save(dst)
        print(fn, a.reshape(-1, 3).mean(0).round(0), "->", out.reshape(-1, 3).mean(0).round(0))
