p='bridges/v102/addpatch_lm.py'; s=open(p,encoding='utf-8',newline='').read()
def r(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a); s=s.replace(a,b)
r("def _meshes(path):\n","""# papa as the one being mended (v103): the patches rimpatch gave it all round Veszprem are ground, but no border of papa's: '<papa>#rim' in the list of the
# others stands for them. RIM = the kn5 as papa's build left it (its mesh names are papa's own)
import os
RIM = os.environ.get('RIM'); OWN = {q[0] for q in _km(RIM)} if RIM else None


def _meshes(path):
    if OWN and path.endswith('#rim'):
        if path not in _seen:
            _seen.add(path); return iter(())
        return (q for q in _km(path[:-4]) if q[0] not in OWN)
    if OWN and path == MINE:
        return (q if q[0] in OWN else (q[0], 'rim_patch_elsewhere', q[2], q[3]) for q in _km(path))
""")
open(p,'w',encoding='utf-8',newline='').write(s)
p='bridges/v103/papafix.sh'; s=open(p,encoding='utf-8',newline='').read()
r("$W/bakony_region_scenery.kn5 < /dev/null","$W/bakony_region_scenery.kn5 $W/papa_region_scenery.kn5#rim < /dev/null"); r("$P bridges/v101/guarded.py","RIM=out_papa/ac_track/papa_region_scenery.kn5 $P bridges/v101/guarded.py")
open(p,'w',encoding='utf-8',newline='').write(s)
