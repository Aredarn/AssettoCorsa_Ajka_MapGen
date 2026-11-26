"""
sprite_grade.py - colour-grade the tree sprites to Assetto Corsa's ksTree range and cut shrub sprites from them.

Why: Kunos' own forest (ks_highlands) uses tree atlases with a median brightness of ~40 (sRGB) at ksAmbient
0.2-0.38 / ksDiffuse 0.18-0.22. Our bakes were 52-104 with lime-yellow leaves and light grey bark, and the
material was lit much harder, so in game the trees came out pale lime with white trunks. This
  * pulls the foliage of every sprite to a deep summer green at a median brightness of ~44,
  * darkens bark (grey, unsaturated pixels) to 38-50,
  * makes trunk-less shrub sprites (shrub_a/b/c) from the crowns of the broadleaf bakes: the dense
    hornbeam / hazel / young beech wall that lines the Bakony roads at every forest edge.

Always works from the untouched bakes in textures/sprites/_orig (copied there on the first run), so re-running
is safe. Updates textures/sprites/sprites.json for the shrubs.  Run:  python sprite_grade.py
"""
import os
import json
import shutil
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SPR = os.path.join(HERE, "textures", "sprites")
ORIG = os.path.join(SPR, "_orig")

# sprite -> (foliage median target, foliage tint (r, g, b), bark target, bark tint)
GRADE = {
    "beech_a": (46.0, (0.86, 1.00, 0.92), 38.0, (1.00, 1.00, 0.96)),
    "beech_b": (42.0, (0.86, 1.00, 0.92), 38.0, (1.00, 1.00, 0.96)),
    "oak_a":   (40.0, (0.90, 1.00, 0.88), 32.0, (1.05, 0.98, 0.90)),
    # Bakony species with ambientCG photo leaves / bark (render_bakony_trees.py)
    "bkbeech_a": (46.0, (0.84, 1.00, 0.86), 44.0, (1.00, 1.00, 0.98)),
    "bkbeech_b": (44.0, (0.84, 1.00, 0.86), 44.0, (1.00, 1.00, 0.98)),
    "bkhorn_a":  (44.0, (0.86, 1.00, 0.84), 42.0, (1.00, 1.00, 0.98)),
    "bkoak_a":   (40.0, (0.88, 1.00, 0.82), 34.0, (1.04, 0.98, 0.92)),
    # Poly Haven forest-floor plants (render_plant_sprites.py)
    "fern_a":  (52.0, (0.90, 1.00, 0.90), 40.0, (1.0, 1.0, 1.0)),
    "nettle_a": (46.0, (0.88, 1.00, 0.90), 40.0, (1.0, 1.0, 1.0)),
    "bush_a":  (44.0, (0.74, 1.00, 0.66), 34.0, (1.0, 1.0, 1.0)),
    "bush_b":  (44.0, (0.74, 1.00, 0.66), 34.0, (1.0, 1.0, 1.0)),
    "tallgrass_a": (62.0, (0.82, 1.00, 0.70), 50.0, (1.0, 1.0, 1.0)),
    "broad_a": (44.0, (0.84, 1.00, 0.95), 42.0, (1.03, 0.98, 0.92)),
    "fir_a":   (38.0, (0.80, 0.96, 1.00), 36.0, (1.05, 0.97, 0.90)),
    "fir_b":   (38.0, (0.80, 0.96, 1.00), 36.0, (1.05, 0.97, 0.90)),
    "fir_c":   (38.0, (0.80, 0.96, 1.00), 36.0, (1.05, 0.97, 0.90)),
}
# shrub -> (source sprite, foliage target): the crown of a bake, cut above the trunk
SHRUBS = {"shrub_a": ("beech_b", 40.0), "shrub_b": ("oak_a", 38.0), "shrub_c": ("beech_a", 44.0)}


def _orig(key):
    src = os.path.join(ORIG, key + ".png")
    if not os.path.exists(src):
        os.makedirs(ORIG, exist_ok=True)
        shutil.copy2(os.path.join(SPR, key + ".png"), src)
    return np.asarray(Image.open(src).convert("RGBA")).astype(np.float32)


def _grade(a, fol_target, fol_tint, bark_target, bark_tint):
    rgb, al = a[..., :3], a[..., 3]
    mx, mn = rgb.max(-1), rgb.min(-1)
    sat = (mx - mn) / np.maximum(mx, 1.0)
    green = rgb[..., 1] - np.maximum(rgb[..., 0], rgb[..., 2])
    wb = np.clip((0.24 - sat) / 0.12, 0, 1) * np.clip((14.0 - green) / 10.0, 0, 1)    # bark weight
    lum = rgb @ np.array([0.299, 0.587, 0.114], np.float32)
    vis = al > 128
    fol = vis & (wb < 0.5)
    bark = vis & (wb >= 0.5) & (lum > 25)
    # foliage: tint (less yellow), then one gain so the median lands on the target
    t = rgb * np.array(fol_tint, np.float32)
    tl = t @ np.array([0.299, 0.587, 0.114], np.float32)
    g_f = fol_target / max(float(np.median(tl[fol])), 1.0) if fol.any() else 1.0
    # bark: the lit trunk (85th percentile) to the target
    g_b = min(1.0, bark_target / max(float(np.percentile(lum[bark], 85)), 1.0)) if bark.any() else 1.0
    fo = t * g_f
    bo = rgb * g_b * np.array(bark_tint, np.float32)
    out = fo * (1 - wb[..., None]) + bo * wb[..., None]
    a = a.copy()
    a[..., :3] = np.clip(out, 0, 255)
    return a, g_f, g_b


def _views(key, meta):
    return meta[key]["views"]


def make_shrub(skey, src_key, target, meta):
    a = _orig(src_key)
    g, gf, gb = _grade(a, target, GRADE[src_key][1], GRADE[src_key][2], GRADE[src_key][3])
    H, W = g.shape[:2]
    nv = _views(src_key, meta)
    vw = W // nv
    al = g[..., 3] > 128
    # crown bottom: lowest row where the leaf mass is still at least 30 % of the widest row (in every view)
    cut = H
    top = H
    for k in range(nv):
        cnt = al[:, k * vw:(k + 1) * vw].sum(1)
        rows = np.nonzero(cnt > 0.30 * cnt.max())[0]
        cut = min(cut, int(rows.max()))
        top = min(top, int(np.nonzero(cnt > 0)[0].min()))
    cut = int(cut + 0.03 * H)                               # a little below: ragged leaf edge, no straight line
    crop = g[top:cut].copy()
    # thin the bottom 6 % with noise so the edge into the grass is ragged
    h = crop.shape[0]
    n6 = max(2, int(0.06 * h))
    rng = np.random.default_rng(3)
    fade = np.linspace(0, 1, n6)[:, None]
    drop = rng.random((n6, crop.shape[1])) < fade * 0.85
    crop[h - n6:][drop, 3] = 0
    Image.fromarray(crop.astype(np.uint8), "RGBA").save(os.path.join(SPR, skey + ".png"))
    m = dict(meta[src_key])
    m["height"] = meta[src_key]["height"] * h / H
    m["px_h"] = h
    m["zmin"] = -0.10 * m["height"]                         # sink the cut edge into the ground
    m["source"] = "crown of " + src_key
    meta[skey] = m
    print("%-8s from %-8s crown rows %d-%d of %d -> %.1f x %.1f m (gain %.2f)" % (
        skey, src_key, top, cut, H, m["width"], m["height"], gf))


FOREST_GROWN = {"beechf_a": ("beech_a", 0.55), "beechf_b": ("beech_b", 0.50), "oakf_a": ("oak_a", 0.55)}


def make_forest_grown(fkey, src_key, keep, meta, trunk_share=0.45):
    """forest-grown version of an open-grown bake (Street View: beech / hornbeam / oak along road 8301 have tall
    bare trunks and a crown only in the top half). Keeps the top `keep` share of the crown and puts a stretched
    copy of the bare lower trunk under it, so the trunk is `trunk_share` of the new height."""
    a = np.asarray(Image.open(os.path.join(SPR, src_key + ".png")).convert("RGBA"))   # already graded
    H, W = a.shape[:2]
    nv = meta[src_key]["views"]
    vw = W // nv
    al = a[..., 3] > 128
    # crown bottom (as in make_shrub) and top
    cut = H
    top = H
    for k in range(nv):
        cnt = al[:, k * vw:(k + 1) * vw].sum(1)
        rows = np.nonzero(cnt > 0.30 * cnt.max())[0]
        cut = min(cut, int(rows.max()))
        top = min(top, int(np.nonzero(cnt > 0)[0].min()))
    crown_end = top + int(keep * (cut - top))
    crown = a[top:crown_end]
    # trunk: the bare part under the crown, all views, stretched vertically
    trunk_src = a[cut + int(0.02 * H):H]
    if trunk_src.shape[0] < 8:
        trunk_src = a[int(0.9 * H):H]
    h_crown = crown.shape[0]
    h_trunk = int(h_crown * trunk_share / (1 - trunk_share))
    def bark_mask(img):
        rgb = img[..., :3].astype(np.float32)
        mx, mn = rgb.max(-1), rgb.min(-1)
        sat = (mx - mn) / np.maximum(mx, 1.0)
        green = rgb[..., 1] - np.maximum(rgb[..., 0], rgb[..., 2])
        return (sat < 0.30) & (green < 6)
    ts = trunk_src.copy()
    ts[~bark_mask(ts), 3] = 0                       # only bark: no hanging leaves stretched down the trunk
    trunk = np.asarray(Image.fromarray(ts, "RGBA").resize((W, h_trunk), Image.BICUBIC)).copy()
    trunk[..., 3] = np.where(trunk[..., 3] > 140, 255, 0)
    # ground contact: the lowest 18 % of the trunk darkens (moss, soil splash, no sky light) so it reads as
    # standing in the leaf litter instead of floating above it
    nb = max(2, int(0.18 * h_trunk))
    g = np.linspace(1.0, 0.45, nb)[:, None, None]
    trunk[-nb:, :, :3] = (trunk[-nb:, :, :3].astype(np.float32) * g).astype(np.uint8)
    # ragged crown bottom: per column the lowest 0-30 % of the crown is cleared (bark kept), smoothed noise
    crown = crown.copy()
    rng = np.random.default_rng(7)
    n = rng.random(W // 16 + 2)
    prof = np.interp(np.arange(W) / 16.0, np.arange(len(n)), n)
    prof = 0.6 * prof + 0.4 * rng.random(W)
    clear_from = (h_crown * (1.0 - 0.30 * prof)).astype(int)
    rows = np.arange(h_crown)[:, None]
    kill = (rows >= clear_from[None, :]) & ~bark_mask(crown)
    crown[kill, 3] = 0
    out = np.concatenate([crown, trunk], 0)
    # soften the seam: leaves hang a little over the top of the trunk
    Image.fromarray(out, "RGBA").save(os.path.join(SPR, fkey + ".png"))
    m = dict(meta[src_key])
    px_per_m = H / meta[src_key]["height"]
    # forest trees are taller and slimmer: keep pixel scale for the crown, trunk adds height
    m["height"] = out.shape[0] / px_per_m * 1.15
    m["px_h"] = out.shape[0]
    m["width"] = meta[src_key]["width"] * 0.85
    m["zmin"] = -0.05
    m["source"] = "forest-grown from " + src_key
    meta[fkey] = m
    print("%-9s from %-8s crown rows %d-%d + trunk %d px -> %.1f m tall, %.1f m wide" % (
        fkey, src_key, top, crown_end, h_trunk, m["height"], m["width"]))


def main():
    meta = json.load(open(os.path.join(SPR, "sprites.json")))
    for key, (ft, tint, bt, btint) in GRADE.items():
        if not os.path.exists(os.path.join(SPR, key + ".png")):
            continue
        a = _orig(key)
        g, gf, gb = _grade(a, ft, tint, bt, btint)
        Image.fromarray(g.astype(np.uint8), "RGBA").save(os.path.join(SPR, key + ".png"))
        print("%-8s foliage gain %.2f, bark gain %.2f" % (key, gf, gb))
    for skey, (src, t) in SHRUBS.items():
        if src in meta:
            make_shrub(skey, src, t, meta)
    # colour variety inside the forest: a lighter, yellower beech and a darker hornbeam (same bake, different grade)
    for vkey, src, ft, tint in (("bkbeech_a2", "bkbeech_a", 54.0, (0.96, 1.00, 0.78)),
                                ("bkhorn_a2", "bkhorn_a", 36.0, (0.80, 1.00, 0.90))):
        if src in meta and os.path.exists(os.path.join(ORIG, src + ".png")):
            g, gf, gb = _grade(_orig(src), ft, tint, GRADE[src][2], GRADE[src][3])
            Image.fromarray(g.astype(np.uint8), "RGBA").save(os.path.join(SPR, vkey + ".png"))
            meta[vkey] = dict(meta[src], source="colour variant of " + src)
            print("%-10s variant of %s" % (vkey, src))
    for fkey, (src, keep) in FOREST_GROWN.items():
        if src in meta:
            make_forest_grown(fkey, src, keep, meta)
    json.dump(meta, open(os.path.join(SPR, "sprites.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
