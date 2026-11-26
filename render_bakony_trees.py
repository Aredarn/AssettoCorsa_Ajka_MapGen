"""
render_bakony_trees.py - the Bakony forest species as billboard sprites, with real photographed leaves and bark.

Run:  blender.exe -b --factory-startup --python bakony_ac/render_bakony_trees.py [-- --only=bkbeech_a]

  * Shapes: Sapling Tree Gen (vendor/), forest-grown forms (long clean trunk, crown in the upper part), sized to the
    stands along road 8301 / 82 / 832 (Street View 2024): beech 26-28 m, hornbeam 17-19 m, sessile oak 23-25 m.
  * Leaves: ambientCG CC0 photo atlases (fetch_ambientcg.py) - LeafSet022 (beech-like oval), LeafSet014 (hornbeam:
    ribbed, serrated), LeafSet016 (oak). Single leaves are cut out of the atlas and arranged into twig clusters,
    one cluster per leaf card.
  * Bark: ambientCG CC0 scans - Bark005 (smooth grey, beech), Bark002 (grey, hornbeam), Bark001 (furrowed, oak),
    box-projected onto the Sapling trunk and branches.
  * Output like the other sprites: textures/sprites/<key>.png (3 views) + sprites.json; graded by sprite_grade.py.
"""
import os
import sys
import math
import json

import numpy as np
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import render_broadleaf_sprites as RB      # noqa: E402  (Sapling driver, materials, bake)
import render_tree_sprites as RS           # noqa: E402

ACG = os.path.join(HERE, "assets", "ambientcg")
TEX = os.path.join(HERE, "textures")

# key, sapling preset, overrides, target height, leaf set, leaf-card length (m), bark scan, bark tint
SPECIES = [
    ("bkbeech_a", "small_maple", {"seed": 21, "baseSize": 0.50, "baseSplits": 0, "attractUp": (0.0, 0.25, 0.0, 0.0), "leaves": 80},
     27.0, "LeafSet022", 0.58, "Bark005", (0.62, 0.64, 0.66)),
    ("bkbeech_b", "black_oak", {"seed": 8, "baseSize": 0.46, "baseSplits": 0, "leaves": 70},
     26.0, "LeafSet022", 0.58, "Bark005", (0.60, 0.62, 0.64)),
    ("bkhorn_a", "small_maple", {"seed": 33, "baseSize": 0.36, "baseSplits": 1, "leaves": 80},
     18.0, "LeafSet014", 0.50, "Bark002", (0.70, 0.70, 0.70)),
    ("bkoak_a", "cambridge_oak", {"seed": 14, "baseSize": 0.42, "leaves": 60},
     24.0, "LeafSet016", 0.58, "Bark001", (0.85, 0.80, 0.74)),
]


def cut_leaves(set_id):
    """single leaves (RGBA) cut out of an ambientCG leaf atlas laid out as a grid"""
    from PIL import Image
    d = os.path.join(ACG, set_id)
    col = np.asarray(Image.open(os.path.join(d, "%s_2K-PNG_Color.png" % set_id)).convert("RGB"))
    op = np.asarray(Image.open(os.path.join(d, "%s_2K-PNG_Opacity.png" % set_id)).convert("L"))
    m = op > 64

    def spans(v, gap=6):
        idx = np.nonzero(v)[0]
        if not len(idx):
            return []
        out, a = [], idx[0]
        for p, q in zip(idx[:-1], idx[1:]):
            if q - p > gap:
                out.append((a, p))
                a = q
        out.append((a, idx[-1]))
        return [s for s in out if s[1] - s[0] > 40]
    leaves = []
    for c0, c1 in spans(m.any(0)):
        sub = m[:, c0:c1 + 1]
        for r0, r1 in spans(sub.any(1)):
            rgba = np.dstack([col[r0:r1 + 1, c0:c1 + 1], op[r0:r1 + 1, c0:c1 + 1]])
            leaves.append(Image.fromarray(rgba.astype(np.uint8), "RGBA"))
    return leaves


def make_cluster(leaves, out_name, n_leaves=10, seed=5, size=(288, 320), leaf_frac=0.36):
    """a twig with a handful of real leaves (random picks from the atlas), one leaf card of the tree"""
    from PIL import Image, ImageDraw
    rng = np.random.default_rng(seed)
    W, H = size
    img = Image.new("RGBA", (W * 2, H * 2), (60, 100, 36, 0))
    d = ImageDraw.Draw(img)
    cx, base_y, top_y = W, int(H * 2 * 0.97), int(H * 2 * 0.07)
    d.line((cx, base_y, cx, top_y + 20), fill=(70, 60, 48, 255), width=5)
    spec = []
    for i in range(n_leaves):
        f = (i + 0.5) / n_leaves
        y = base_y - (base_y - top_y) * (0.12 + 0.82 * f)
        side = -1 if i % 2 == 0 else 1
        spec.append((y, side * rng.uniform(35, 70), leaf_frac * (1.0 - 0.25 * f) * rng.uniform(0.85, 1.12)))
    spec.append((top_y + 18, rng.uniform(-8, 8), leaf_frac * 0.75))
    for y, ang, sc in sorted(spec, key=lambda t: t[0], reverse=True):
        leaf = leaves[int(rng.integers(len(leaves)))]
        lh = int(H * 2 * sc)
        lw = max(4, int(lh * leaf.width / leaf.height))
        l = leaf.resize((lw, lh), Image.LANCZOS)
        a = np.asarray(l, dtype=np.float32).copy()
        a[..., :3] *= rng.uniform(0.80, 1.10)
        l = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")
        r = l.rotate(-ang, resample=Image.BICUBIC, expand=True)
        th = math.radians(-ang)
        ox, oy = 0.0, lh / 2
        rx = ox * math.cos(th) + oy * math.sin(th)
        ry = -ox * math.sin(th) + oy * math.cos(th)
        px, py = int(cx - (r.width / 2 + rx)), int(y - (r.height / 2 + ry))
        img.paste(r, (px, py), r)
    img = img.resize((W, H), Image.LANCZOS)
    arr = np.asarray(img).copy()
    arr[arr[..., 3] < 8, :3] = (60, 100, 36)
    Image.fromarray(arr, "RGBA").save(os.path.join(TEX, out_name))
    return out_name


def bark_material(scan, tint):
    """replace the flat bark colour with the photo scan, box-projected in object space (~0.8 m per repeat)"""
    m = bpy.data.materials.get("bark_sprite")
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.25, 1.25, 0.6)          # bark structure runs along the trunk
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = bpy.data.images.load(os.path.join(ACG, scan, "%s_2K-PNG_Color.png" % scan), check_existing=True)
    tx.projection = "BOX"
    tx.projection_blend = 0.3
    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    mul.inputs[7].default_value = (*tint, 1.0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], tx.inputs["Vector"])
    nt.links.new(tx.outputs["Color"], mul.inputs[6])
    nt.links.new(mul.outputs[2], b.inputs["Base Color"])


if __name__ == "__main__":
    os.makedirs(RS.TMP, exist_ok=True)
    RB.SAP.register()
    only = [a.split("=")[1].split(",") for a in sys.argv if a.startswith("--only=")]
    mp_ = os.path.join(RS.OUT, "sprites.json")
    meta = json.load(open(mp_)) if os.path.exists(mp_) else {}
    for key, preset, over, th, leafset, ll, bark, tint in SPECIES:
        if only and key not in only[0]:
            continue
        cl = make_cluster(cut_leaves(leafset), "cluster_%s.png" % key, seed=hash(key) & 0xFF)
        orig_mm = RB.make_materials

        def mm(leaf_png, bark_col, _scan=bark, _tint=tint):
            orig_mm(leaf_png, bark_col)
            bark_material(_scan, _tint)
        RB.make_materials = mm
        RB.clear_all()
        RB.bake(key, preset, over, th, cl, ll, (0.5, 0.5, 0.5), meta, False)
        RB.make_materials = orig_mm
        meta[key]["source"] = "sapling:%s + ambientCG %s / %s" % (preset, leafset, bark)
        json.dump(meta, open(mp_, "w"), indent=1)
    print("[bakony] done", flush=True)
