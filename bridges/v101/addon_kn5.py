"""addon_kn5.py <merged dir> <kn5> [<kn5> ...]: put add-on sceneries (horizon_scenery.kn5, seamfill_scenery.kn5) into a
merged build and list them in every models_*.ini (before the layout's own kn5).

Never writes through a file: the kn5 is copied as a new file, each ini is removed and written anew (the merged dirs'
files are hard links; v100's are the game's own). Refuses out_merged/ajka_bakony_v100 (installed in the game)."""
import os
import re
import shutil
import sys

d, kns = sys.argv[1], sys.argv[2:]
if os.path.basename(os.path.normpath(d)) == "ajka_bakony_v100":
    sys.exit("refused: ajka_bakony_v100 is linked into the game folder")
names = []
for k in kns:
    n = os.path.basename(k)
    dst = os.path.join(d, n)
    if os.path.exists(dst):
        os.remove(dst)
    shutil.copyfile(k, dst)
    names.append(n)
n_ini = 0
for f in sorted(os.listdir(d)):
    if not (f.startswith("models_") and f.endswith(".ini")):
        continue
    p = os.path.join(d, f)
    txt = open(p, encoding="utf-8").read()
    files = re.findall(r"^FILE=(.+?)\s*$", txt, re.M)
    files = [x for x in files if x not in names]
    lay = [x for x in files if x.startswith("layout_")]
    ent = [x for x in files if not x.startswith("layout_")] + names + lay
    out = "".join("[MODEL_%d]\nFILE=%s\nPOSITION=0,0,0\nROTATION=0,0,0\n\n" % (i, x) for i, x in enumerate(ent))
    os.remove(p)
    with open(p, "w", encoding="utf-8", newline="") as fh:
        fh.write(out.rstrip("\n") + "\n")
    n_ini += 1
print("added %s to %d models_*.ini in %s" % (", ".join(names), n_ini, d))
