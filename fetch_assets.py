"""
fetch_assets.py - downloads the Poly Haven (CC0) assets used for the realistic look.

  textures: asphalt_track, leafy_grass, forest_leaves_02, quarry_wall      (2K: diffuse, GL normal, roughness)
  models  : fir_tree_01 (conifers), tree_small_02 (broadleaf)              (1K .blend + its textures)
  plants  : fern_02, nettle_plant, shrub_04, shrub_03, grass_medium_02     (2K .blend + its textures)

All Poly Haven assets are CC0 (public domain). Files land in bakony_ac/assets/polyhaven/<id>/.
Existing files with a matching MD5 are skipped, so it is safe to re-run.

    python fetch_assets.py            (any Python 3 with no extra packages)
"""
import os
import sys
import json
import hashlib
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "assets", "polyhaven")
UA = {"User-Agent": "bakony-ac-track-script/1.0"}

TEXTURES = ["asphalt_track", "leafy_grass", "forest_leaves_02", "quarry_wall",
            # village and roadside detail (houses, roofs, fences, poles, guardrails)
            "white_rough_plaster", "beige_wall_001", "yellow_plaster",
            "clay_roof_tiles_02", "clay_roof_tiles_03", "grey_roof_tiles", "corrugated_iron",
            "brown_planks_03", "concrete_wall_008", "metal_plate",
            # real land use: fields (plowed / soil between crop rows), stubble and dry meadow, pasture
            "farm_furrows", "farm_soil", "withered_grass", "sparse_grass"]
TEX_RES = "2k"
MODELS = ["fir_tree_01", "tree_small_02"]
MODEL_RES = "1k"
# forest floor / forest edge plants seen along road 8301 (Street View 2024): ferns, nettles, young shrubs, grass
PLANTS = ["fern_02", "nettle_plant", "shrub_04", "shrub_03", "grass_medium_02"]
PLANT_RES = "2k"


def get_json(url):
    return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read())


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(url, dest, want_md5=None, size=0):
    if os.path.exists(dest) and (not want_md5 or md5(dest) == want_md5):
        print("  have   %s" % os.path.relpath(dest, OUT))
        return
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    print("  get    %s  (%.1f MB)" % (os.path.relpath(dest, OUT), size / 1e6))
    req = urllib.request.Request(url, headers=UA)
    tmp = dest + ".part"
    with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            f.write(b)
    if want_md5 and md5(tmp) != want_md5:
        os.remove(tmp)
        raise RuntimeError("checksum mismatch for " + dest)
    os.replace(tmp, dest)


def pick(entry):
    """entry = {'jpg': {...}, 'png': {...}, ...} -> prefer png for normals, jpg otherwise"""
    for fmt in ("png", "jpg", "exr"):
        if fmt in entry:
            return fmt, entry[fmt]
    raise KeyError(list(entry))


def get_texture(aid):
    print("texture", aid)
    f = get_json("https://api.polyhaven.com/files/" + aid)
    for key in ("Diffuse", "nor_gl", "Rough"):
        if key not in f:
            print("  (no %s map)" % key)
            continue
        fmt, e = pick(f[key][TEX_RES])
        fetch(e["url"], os.path.join(OUT, aid, "%s_%s_%s.%s" % (aid, key, TEX_RES, fmt)), e.get("md5"), e.get("size", 0))


def get_model(aid, res=MODEL_RES):
    print("model", aid)
    f = get_json("https://api.polyhaven.com/files/" + aid)
    b = f["blend"][res]["blend"]
    base = os.path.join(OUT, aid)
    fetch(b["url"], os.path.join(base, os.path.basename(b["url"])), b.get("md5"), b.get("size", 0))
    for rel, e in b.get("include", {}).items():
        fetch(e["url"], os.path.join(base, rel), e.get("md5"), e.get("size", 0))


if __name__ == "__main__":
    for t in TEXTURES:
        get_texture(t)
    for m in MODELS:
        get_model(m)
    for m in PLANTS:
        get_model(m, PLANT_RES)
    print("done")
