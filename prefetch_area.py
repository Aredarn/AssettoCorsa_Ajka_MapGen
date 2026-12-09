"""prefetch_area.py - downloads the OSM area of a map (osm_api, no Overpass) before the build and the measuring
scripts need it: the route corridor, then every open area (village circles, corridor lines) as a box.
Run:  TRACK=bakony2 <blender python> prefetch_area.py"""
import os, json, math
import numpy as np
import trackcfg as TC
import osm_api

ll = np.array(json.load(open(os.path.join(TC.CACHE, "route.json"))))[:, :2]
osm_api.area(ll)
for fn in TC.T.get("open_areas") or ():
    d = json.load(open(os.path.join(TC.CACHE, fn), encoding="utf-8"))
    boxes = []
    for lo, la, r in d.get("circles") or ():
        r += 300.0
        dl, dn = r / (111320.0 * math.cos(math.radians(la))), r / 111320.0
        boxes.append((lo - dl, la - dn, lo + dl, la + dn))
    for line in d.get("lines") or ():
        L = np.asarray(line, float); m = 600.0 / 111320.0
        boxes.append((L[:, 0].min() - m * 1.5, L[:, 1].min() - m, L[:, 0].max() + m * 1.5, L[:, 1].max() + m))
    for b in boxes:
        osm_api.extend(b)
    print("open area %s: %d boxes" % (fn, len(boxes)))
print("PREFETCH DONE")
