"""
autumn.py - a touch of early autumn in the woods: variants of the broadleaf sprites whose crowns turn yellow, orange
and brown in patches (beech: copper and gold, hornbeam: yellow, oak: rusty brown). <key>_aut.png next to the sprite,
same size and views; sprites.json gets the entries. Made from our own sprites; nothing downloaded.
"""
import json
import os

import numpy as np

TONES = {"bkbeech_a": ((205, 150, 55), (180, 95, 35)), "bkbeech_b": ((205, 150, 55), (170, 90, 40)),
         "bkbeech_a2": ((210, 165, 60), (175, 100, 40)), "bkhorn_a": ((215, 190, 70), (190, 150, 55)),
         "bkhorn_a2": ((215, 190, 70), (190, 150, 55)), "bkoak_a": ((165, 110, 50), (135, 85, 45)),
         "beechf_a": ((205, 150, 55), (180, 95, 35))}


def make(sprite_dir, log=print):
    from PIL import Image
    p = os.path.join(sprite_dir, "sprites.json")
    meta = json.load(open(p))
    n = 0
    for k, (c1, c2) in TONES.items():
        src = os.path.join(sprite_dir, k + ".png")
        dst = os.path.join(sprite_dir, k + "_aut.png")
        if k not in meta or not os.path.exists(src):
            continue
        if not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(src):
            im = np.asarray(Image.open(src).convert("RGBA")).astype(np.float32)
            rgb, a = im[..., :3], im[..., 3:]
            H, W = rgb.shape[:2]
            rng = np.random.default_rng(abs(hash(k)) % 2 ** 32)
            # patchy turning: a smooth field over the crown (some branches still green)
            g = rng.random((H // 64 + 2, W // 64 + 2))
            f = np.asarray(Image.fromarray((g * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32) / 255.0
            f = np.clip((f - 0.25) / 0.5, 0, 1)[..., None]
            lum = rgb.mean(-1, keepdims=True)
            green = np.clip((rgb[..., 1:2] - np.maximum(rgb[..., :1], rgb[..., 2:3])) / 25.0, 0, 1)   # leaves, not bark
            t2 = np.clip((f - 0.55) / 0.45, 0, 1)
            col = (np.array(c1, np.float32) * (1 - t2) + np.array(c2, np.float32) * t2) * (lum / 95.0)
            m = green * (0.35 + 0.6 * f)
            out = rgb * (1 - m) + col * m
            Image.fromarray(np.clip(np.concatenate([out, a], -1), 0, 255).astype(np.uint8)).save(dst)
            n += 1
        meta[k + "_aut"] = dict(meta[k])
    json.dump(meta, open(p, "w"), indent=1)
    log("autumn: %d crown variants made (%d in all)" % (n, sum(1 for k in TONES if k + "_aut" in meta)))
