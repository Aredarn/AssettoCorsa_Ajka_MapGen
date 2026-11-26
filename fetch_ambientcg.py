"""
fetch_ambientcg.py - downloads the ambientCG (CC0, public domain) leaf atlases and bark materials used to bake the
Bakony tree species (render_bakony_trees.py):
  LeafSet022 beech-like oval leaves, LeafSet014 hornbeam-like ribbed / serrated, LeafSet016 oak, LeafSet024 hazel / lime
  Bark005 smooth (beech), Bark002 smooth-fluted grey (hornbeam), Bark001 deeply furrowed (sessile / Turkey oak)
2K PNG zips, extracted to assets/ambientcg/<id>/.   python fetch_ambientcg.py
"""
import os
import io
import json
import zipfile
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "assets", "ambientcg")
UA = {"User-Agent": "bakony-ac-track-script/1.0"}
ASSETS = ["LeafSet022", "LeafSet014", "LeafSet016", "LeafSet024", "Bark005", "Bark002", "Bark001"]
WANT = "2K-PNG"


def main():
    for aid in ASSETS:
        dst = os.path.join(OUT, aid)
        if os.path.isdir(dst) and os.listdir(dst):
            print("have", aid)
            continue
        d = json.loads(urllib.request.urlopen(urllib.request.Request(
            "https://ambientcg.com/api/v2/full_json?id=%s&include=downloadData" % aid, headers=UA), timeout=60).read())
        a = d["foundAssets"][0]
        dl = None
        for fold in a["downloadFolders"].values():
            for cat in fold["downloadFiletypeCategories"].values():
                for f in cat["downloads"]:
                    if f.get("attribute") == WANT:
                        dl = f
        if dl is None:
            print("no %s download for %s" % (WANT, aid))
            continue
        print("get", aid, "%.1f MB" % (dl.get("size", 0) / 1e6))
        data = urllib.request.urlopen(urllib.request.Request(dl["downloadLink"], headers=UA), timeout=300).read()
        os.makedirs(dst, exist_ok=True)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for n in z.namelist():
                base = os.path.basename(n)
                if base and base.lower().endswith((".png", ".jpg", ".txt")) and ".." not in n:
                    open(os.path.join(dst, base), "wb").write(z.read(n))
        print("  ->", sorted(os.listdir(dst)))


if __name__ == "__main__":
    main()
