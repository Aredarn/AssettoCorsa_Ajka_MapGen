"""
render_v100_trees.py - better bakes of four broadleaf sprites (v99: leaves hanging in strings, bare stubs, an oak like a candle).
All grow from the one Sapling preset that looked right (small_maple: twigs spread, horizontal leaves), each with its own crown.
    blender.exe -b --factory-startup --python bakony_ac/render_v100_trees.py [-- --quick] [--only=bkhorn_a]
--quick: one small view into textures/sprites/_tmp. Full: the same files as before (kept in _v99), then sprite_grade.py.
"""
import json
import os
import shutil
import sys

H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, H)
import render_bakony_trees as BT  # noqa: E402

RB, RS = BT.RB, BT.RS
UP = (0.0, 0.25, 0.0, 0.0)
# key, overrides, height, leaf set, card length, bark, tint
NEW = [
    ("bkbeech_b", {"seed": 5, "baseSize": 0.42, "baseSplits": 0, "attractUp": UP, "leaves": 80, "length": (1.0, 0.27, 0.45, 0.45),
                   "curveV": (25.0, 50.0, 45.0, 0.0)}, 25.0, "LeafSet022", 0.58, "Bark005", (0.60, 0.62, 0.64)),
    ("bkhorn_a", {"segSplits": (0.0, 0.5, 0.8, 0.0), "shape": "4", "seed": 33, "baseSize": 0.26, "baseSplits": 0, "attractUp": (0.0, 0.15, 0.0, 0.0), "leaves": 80,
                  "length": (1.0, 0.26, 0.45, 0.45), "curveV": (30.0, 55.0, 45.0, 0.0)}, 17.0, "LeafSet014", 0.46, "Bark002", (0.70, 0.70, 0.70)),
    ("bkoak_a", {"segSplits": (0.0, 0.5, 0.8, 0.0), "shape": "4", "seed": 17, "baseSize": 0.36, "baseSplits": 0, "attractUp": UP, "leaves": 80, "length": (1.0, 0.28, 0.50, 0.45),
                 "curveV": (60.0, 120.0, 80.0, 0.0), "ratio": 0.026}, 23.0, "LeafSet016", 0.56, "Bark001", (0.85, 0.80, 0.74)),
    ("oak_a", {"seed": 8, "baseSize": 0.20, "baseSplits": 2, "attractUp": (0.0, 0.1, 0.0, 0.0), "leaves": 80, "shape": "1",
               "length": (1.0, 0.39, 0.50, 0.45), "curveV": (60.0, 130.0, 90.0, 0.0), "ratio": 0.032}, 19.0, "LeafSet016", 0.54, "Bark001",
     (0.80, 0.75, 0.70)),
]

if __name__ == "__main__":
    os.makedirs(RS.TMP, exist_ok=True)
    RB.SAP.register()
    only = [a.split("=")[1].split(",") for a in sys.argv if a.startswith("--only=")]
    quick = "--quick" in sys.argv
    mp = os.path.join(RS.OUT, "sprites.json")
    meta = json.load(open(mp))
    base = RB.make_materials
    for k, (key, over, th, leafset, ll, bark, tint) in enumerate(NEW):
        if only and key not in only[0]:
            continue
        cl = BT.make_cluster(BT.cut_leaves(leafset), "cluster_v100_%s.png" % key, seed=40 + k)

        def mm(leaf_png, bark_col, _b=bark, _t=tint):
            base(leaf_png, bark_col)
            BT.bark_material(_b, _t)
        RB.make_materials = mm
        RB.clear_all()
        if not quick:
            old = os.path.join(RS.OUT, "_v99")
            os.makedirs(old, exist_ok=True)
            for s in ("", "_aut"):
                f = os.path.join(RS.OUT, key + s + ".png")
                if os.path.exists(f) and not os.path.exists(os.path.join(old, key + s + ".png")):
                    shutil.copy2(f, old)
            o = os.path.join(RS.OUT, "_orig", key + ".png")          # (sprite_grade starts from _orig: the new bake has to go there)
            if os.path.exists(o):
                if not os.path.exists(os.path.join(old, key + "_orig.png")):
                    shutil.copy2(o, os.path.join(old, key + "_orig.png"))
                os.remove(o)
        RB.bake(key, "small_maple", over, th, cl, ll, (0.5, 0.5, 0.5), meta, quick)
        if not quick:
            meta[key]["source"] = "sapling:small_maple v100 + ambientCG %s / %s" % (leafset, bark)
            json.dump(meta, open(mp, "w"), indent=1)
    print("[v100 trees] done", flush=True)
