"""cycbr.py: read only. Per region: road bridges that are NOT decks today but cross a cycle path (the v101 rule would make them decks)"""
import json, sys, os
import numpy as np
sys.path[:0] = ['.']
import bridges_auto as BA, streets as ST
for r in ("ajka", "ajka_ext", "bakony", "bakony2", "papa", "veszprem"):
    f = "cache_%s/osm_area.json" % r
    if not os.path.exists(f):
        continue
    E = json.load(open(f, encoding="utf-8"))["elements"]
    have = BA.specs(E, log=lambda *a: None)
    cyc = []
    for e in E:
        t = e.get("tags", {})
        if e.get("type") == "way" and (t.get("highway") == "cycleway" or (t.get("highway") == "path" and t.get("bicycle") == "designated")) \
                and t.get("tunnel") in (None, "no") and t.get("bridge") in (None, "no"):
            g = [p for p in e.get("geometry") or [] if p]
            if len(g) >= 2:
                cyc.append((e["id"], np.array([(p["lon"] * 75600.0, p["lat"] * 111200.0) for p in g])))
    new = []
    for e in E:
        t = e.get("tags", {})
        hw = t.get("highway")
        if e.get("type") != "way" or e["id"] in have or t.get("bridge") in (None, "no") or hw not in ST.CLASS or hw in ("service", "pedestrian"):
            continue
        g = [p for p in e.get("geometry") or [] if p]
        if len(g) < 2:
            continue
        P = np.array([(p["lon"] * 75600.0, p["lat"] * 111200.0) for p in g])
        L = BA._arc(P)[-1]
        if L < 8:
            continue
        for cid, Q in cyc:
            if BA._segx(P, Q):
                new.append((e["id"], hw, t.get("ref", ""), t.get("name", ""), round(L), cid))
                break
    print(r, "decks now", len(have), "| would be new (over a cycle path):", len(new))
    for n in new:
        print("   ", n)
