"""
papa_prep.py - the closed driving route and the OpenStreetMap area of the "papa" region (Devecser - 8402 - Noszlop -
Papa - 83 - Farkasgyepu - Varoslod, and road 8 back to Devecser through Ajka's own terrain, which the footprint clip
drops again). Writes only into cache_papa/. Does not need the region's trackcfg entry: the cache folder is set here.
Run:  5.3/python/bin/python.exe -X utf8 papa_prep.py
Routing: OSRM demo server on OpenStreetMap data; map data (c) OpenStreetMap contributors, ODbL.
"""
import json, os, sys, urllib.request
os.environ["TRACK"] = "ajka_ext"                 # any existing entry: only its constants are read
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import trackcfg as TC
CACHE = os.path.join(HERE, "cache_papa")
TC.CACHE = CACHE
import osm_api
osm_api.CACHE = CACHE

WP = [("Devecser", 47.1046, 17.4370), ("Noszlop", 47.1811, 17.4583), ("Pápa", 47.3302, 17.4673),
      ("Farkasgyepű", 47.2040, 17.6300), ("Városlőd", 47.1481, 17.6537), ("Devecser", 47.1046, 17.4370)]


def route():
    fp = os.path.join(CACHE, "route.json")
    if not os.path.exists(fp):
        c = ";".join("%f,%f" % (lo, la) for _, la, lo in WP)
        u = "https://router.project-osrm.org/route/v1/driving/%s?overview=full&geometries=geojson&steps=true&continue_straight=true" % c
        d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "track-builder/1.0"}), timeout=90))
        r = d["routes"][0]
        json.dump(r, open(os.path.join(CACHE, "osrm_full.json"), "w"))
        json.dump(r["geometry"]["coordinates"], open(fp, "w"))
        json.dump([dict(name=n, lat=la, lon=lo, display=n) for n, la, lo in WP[:-1]],
                  open(os.path.join(CACHE, "waypoints.json"), "w", encoding="utf-8"), ensure_ascii=False)
        for i, l in enumerate(r["legs"]):
            refs = []
            for s in l["steps"]:
                k = (s.get("ref") or "-") + " " + (s.get("name") or "")
                if not refs or refs[-1][0] != k:
                    refs.append([k, 0.0])
                refs[-1][1] += s["distance"] / 1000
            print("leg %s -> %s %.1f km:" % (WP[i][0], WP[i + 1][0], l["distance"] / 1000),
                  "; ".join("%s %.1f" % tuple(q) for q in refs))
        print("route %.1f km, %d points" % (r["distance"] / 1000, len(r["geometry"]["coordinates"])))
    return json.load(open(fp))


if __name__ == "__main__":
    R = route()
    if "--osm" in sys.argv:
        A = osm_api.area(R)
        print("osm_area: %d elements" % len(A["elements"]))
        print("OSM DONE")


# --- corridor (open_areas / country_corridors / wood_corridors): the new stretch of the route + the villages whole ---
NEW_KM = (1.5, 50.8)          # route km: leaves Ajka's terrain at 1.86, reaches ajka_ext's at ~50.1 (83 north of Farkasgyepu)
CIRCLES = [(17.4571, 47.1700, 450.0), (17.4583, 47.1795, 850.0), (17.4862, 47.2095, 800.0), (17.4655, 47.2480, 650.0),
           (17.4855, 47.2655, 750.0), (17.5200, 47.2825, 800.0), (17.5975, 47.2265, 700.0)]
# Papa: only the inner town is open whole; beyond it the route's own streets (the rest of the town stays simpler)
PAPA = (17.4672, 47.3290, 700.0)
DRIVE = ("trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street", "primary_link",
         "secondary_link", "tertiary_link")


def corridor():
    import numpy as np
    from pyproj import Transformer
    t = Transformer.from_crs(4326, 32633, always_xy=True)
    R = np.array(json.load(open(os.path.join(CACHE, "route.json"))))
    P = np.c_[t.transform(R[:, 0], R[:, 1])]
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    q = np.arange(NEW_KM[0] * 1000, NEW_KM[1] * 1000, 5.0)
    Q = np.c_[np.interp(q, s, P[:, 0]), np.interp(q, s, P[:, 1])]
    A = json.load(open(os.path.join(CACHE, "osm_area.json"), encoding="utf-8"))
    lines, ids, hit = [], [], np.zeros(len(Q), bool)
    for e in A["elements"]:
        T = e.get("tags") or {}
        g = [p for p in (e.get("geometry") or []) if p]
        if e["type"] != "way" or T.get("highway") not in DRIVE or len(g) < 2:
            continue
        W = np.c_[t.transform([p["lon"] for p in g], [p["lat"] for p in g])]
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(W, axis=0).T))]
        u = np.linspace(0, L[-1], max(2, int(L[-1] // 10) + 1))
        U = np.c_[np.interp(u, L, W[:, 0]), np.interp(u, L, W[:, 1])]
        if U[:, 0].min() > Q[:, 0].max() + 50 or U[:, 0].max() < Q[:, 0].min() - 50:
            continue
        D = np.hypot(U[:, None, 0] - Q[None, :, 0], U[:, None, 1] - Q[None, :, 1])
        if (D.min(1) < 6.0).mean() > 0.8:
            lines.append([[p["lon"], p["lat"]] for p in g])
            ids.append(e["id"])
            hit |= D.min(0) < 8.0
    gap = q[~hit]
    print("corridor: %d OSM ways, route covered %.1f %%" % (len(lines), 100 * hit.mean()),
          "gaps at km", sorted(set(np.round(gap / 1000, 1)))[:20])
    json.dump(dict(name="Devecser - Noszlop - Papa - Farkasgyepu (8402, 83)", width_m=70.0, lines=lines, ids=ids,
                   circles=[list(c) for c in CIRCLES + [PAPA]],
                   note="Circles: Nagybogdany, Noszlop, Bakonypoloske, Kup, Papakovacsi, Tapolcafo, Bakonyjako, inner "
                        "Papa. OSM API 2026-12-15, (c) OpenStreetMap contributors, ODbL."),
              open(os.path.join(CACHE, "papa_corridor.json"), "w", encoding="utf-8"))


if __name__ == "__main__" and "--corridor" in sys.argv:
    corridor()
