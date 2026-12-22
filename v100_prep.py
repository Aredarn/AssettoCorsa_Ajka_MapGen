"""v100_prep.py <region> [--osm] [--corridor] - closed route, OSM area and corridor of a v100 region ("links", later "veszprem").
Writes only into cache_<region>/. The stretches already built (ground masks of the four v99 regions) are not downloaded or opened again.
Routing: OSRM demo server; map data (c) OpenStreetMap contributors, ODbL."""
import json, os, sys, urllib.request
import numpy as np
NAME = sys.argv[1]; H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, H + "/vendor")
os.environ["TRACK"] = "ajka_ext"; import trackcfg as TC
CACHE = os.path.join(H, "cache_" + NAME); TC.CACHE = CACHE; os.makedirs(CACHE, exist_ok=True)
import osm_api; osm_api.CACHE = CACHE
from pyproj import Transformer
TR = Transformer.from_crs(4326, 32633, always_xy=True)
REG = dict(
  # additions to ajka_ext and bakony2: no loop, only roads (their caches get the data by v100_union.py)
  south=dict(wp=[], title="Pula - Vigantpetend - Nagyvazsony (77, 7311), Szentgal - road 8 (73304)", circles=[(17.6269, 46.9644, 600.)],
    spurs=[("77 Pula-Vigántpetend", (46.9970, 17.6460), (46.9645, 17.6275)), ("7311 Vigántpetend-Nagyvázsony", (46.9645, 17.6275), (46.9820, 17.6930)), ("73304", (47.1150, 17.7330), (47.1430, 17.7050))]),
  bak=dict(wp=[], title="Penzesgyor - Harskut (83134)", circles=[], spurs=[("83134", (47.2300, 17.7900), (47.1830, 17.8020))]),
  veszprem=dict(title="Marko - Veszprem - Zirc (82), Veszprem - Nagyvazsony (77)",
    wp=[("Márkó", 47.1230, 17.8160), ("Veszprém", 47.0933, 17.9080), ("Zirc", 47.2626, 17.8730), ("Pénzesgyőr", 47.2320, 17.7900),
        ("Hárskút", 47.1800, 17.8080), ("Márkó", 47.1230, 17.8160)],
    spurs=[("77", (47.0933, 17.9080), (46.9870, 17.7000))],
    circles=[(17.9055, 47.0935, 800.), (17.8960, 47.0975, 330.), (17.8718, 47.0549, 800.), (17.7874, 47.0083, 800.), (17.9490, 47.1444, 900.), (17.9164, 47.2078, 600.)],
    # v101 (the driver: "Veszprém körgyűrű hiányzik"): the ring road whole, straight from the OSM ways (road 8 Nyugati / Déli / Keleti
    # útgyűrű, 830 Északi / Észak-keleti útgyűrű, Házgyári út), not routed
    osm_names=("útgyűrű", "Házgyári út")),
  links=dict(
    # (name, lat, lon); the built roads between them (8402, 83, 8) fall on the old regions' ground and are dropped by the build
    wp=[("Ajka", 47.1330, 17.5470), ("Noszlop", 47.1811, 17.4583), ("Pápakovácsi", 47.2555607, 17.489304), ("Ganna", 47.2386078, 17.5337247), ("Pápa", 47.3247471, 17.4871097),
        ("Csót", 47.3600, 17.6080), ("Béb", 47.3440, 17.6030), ("Ugod", 47.3199687, 17.6001298), ("Nagytevel", 47.2961139, 17.5664373), ("Adásztevel", 47.3022994, 17.5424024), ("Pápa 8303", 47.3189995, 17.4912832),
        ("Farkasgyepű", 47.2040, 17.6300), ("Városlőd", 47.1481, 17.6537), ("Ajka", 47.1330, 17.5470)],
    # roads outside the loop: dead ends and links, (lat, lon) from - to
    spurs=[("Döbrönte", (47.2386078, 17.5337247), (47.2290, 17.5480)), ("Németbánya", (47.2262, 17.5970), (47.2170, 17.6400)), ("Magyarpolány", (47.1450, 17.5460), (47.1690, 17.5450))],
    # villages opened whole: (lon, lat, radius)
    circles=[(17.5264, 47.2325, 600.), (17.5478, 47.2279, 450.), (17.5401, 47.3041, 750.), (17.5655, 47.2964, 750.), (17.5899, 47.3031, 750.), (17.6014, 47.3192, 900.), (17.6466, 47.2147, 500.), (17.5501, 47.1685, 900.)],
    title="Ajka - Noszlop, Papa - Beb - Csot, Ugod, Ganna"))[NAME]
DRIVE = tuple(a + b for a in ("trunk", "primary", "secondary", "tertiary") for b in ("", "_link")) + ("unclassified", "residential", "living_street")


def osrm(P):
    u = "https://router.project-osrm.org/route/v1/driving/%s?overview=full&geometries=geojson&steps=true&continue_straight=false" % ";".join("%f,%f" % (lo, la) for la, lo in P)
    return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "track-builder/1.0"}), timeout=90))


def dens(ll, st=10.):
    R = np.array(ll, float)[:, :2]; P = np.c_[TR.transform(R[:, 0], R[:, 1])]; s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    q = np.arange(0, s[-1], st); return q, np.c_[np.interp(q, s, P[:, 0]), np.interp(q, s, P[:, 1])], np.c_[np.interp(q, s, R[:, 0]), np.interp(q, s, R[:, 1])]


def built(P):
    """on the ground of a v99 region?"""
    o = np.zeros(len(P), bool)
    for f in ("cache_ajka/terrain_footprint.npz", "cache_shared/ground_ajka_ext.npz", "cache_shared/ground_bakony2.npz", "cache_shared/ground_papa.npz"):
        z = np.load(os.path.join(H, f)); c = float(z["cell"]); j = np.floor((P[:, 0] - 689700 - z["x0"]) / c).astype(int); i = np.floor((P[:, 1] - 5220500 - z["y0"]) / c).astype(int); m = z["mask"]
        k = (i >= 0) & (j >= 0) & (i < m.shape[0]) & (j < m.shape[1]); o[k] |= m[i[k], j[k]]
    return o


def runs(b):
    e = np.flatnonzero(np.diff(np.r_[0, b.astype(int), 0])); return list(zip(e[::2], e[1::2]))


fp = os.path.join(CACHE, "route.json")
if not os.path.exists(fp):
    d = osrm([(a, b) for _, a, b in REG["wp"]]) if REG["wp"] else dict(waypoints=[], routes=[dict(legs=[], geometry=dict(coordinates=[]))]); r = d["routes"][0]; json.dump(r, open(CACHE + "/osrm_full.json", "w"))
    print("snap m", [(n, round(w["distance"])) for (n, _, _), w in zip(REG["wp"], d["waypoints"])])
    for a, b, l in zip(REG["wp"], REG["wp"][1:], r["legs"]):
        q = {}
        for s in l["steps"]: k = s.get("ref") or s.get("name") or "-"; q[k] = q.get(k, 0) + s["distance"] / 1000
        print("%s - %s %.1f km" % (a[0], b[0], l["distance"] / 1000), {k: round(v, 1) for k, v in q.items() if v > .2})
    sp = {n: osrm([a, b])["routes"][0]["geometry"]["coordinates"] for n, a, b in REG["spurs"]}
    json.dump(sp, open(CACHE + "/spurs.json", "w")); json.dump([dict(name=n, lat=a, lon=b, display=n) for n, a, b in REG["wp"][:-1]], open(CACHE + "/waypoints.json", "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(r["geometry"]["coordinates"], open(fp, "w"))
ROUTE = json.load(open(fp)); SP = json.load(open(CACHE + "/spurs.json"))
NL = []
if ROUTE:
    q, P, LL = dens(ROUTE); new = ~built(P)
    print("route %.1f km, new ground %.1f km:" % (q[-1] / 1000, new.sum() / 100), [(round(q[a] / 1000, 2), round(q[b - 1] / 1000, 2)) for a, b in runs(new)])
    NL = [LL[new]]
for n, g in SP.items():
    a, b, c = dens(g); k = ~built(b); print("spur %s %.1f km, new %.1f km" % (n, a[-1] / 1000, k.sum() / 100)); NL.append(c[k])
if REG.get("osm_names") and os.path.exists(CACHE + "/osm_area.json"):
    nl0, km_ = len(NL), 0.0
    for e in json.load(open(CACHE + "/osm_area.json", encoding="utf-8"))["elements"]:
        T = e.get("tags") or {}; g = [p for p in (e.get("geometry") or []) if p]
        if e["type"] == "way" and T.get("highway") in DRIVE and len(g) >= 2 and any(s in T.get("name", "") for s in REG["osm_names"]):
            a, b, c = dens([(p["lon"], p["lat"]) for p in g], 5.); k = ~built(b)
            if k.sum() >= 2: NL.append(c[k]); km_ += k.sum() * 5. / 1000
    print("osm_names %s: %d ways, new %.1f km" % (REG["osm_names"], len(NL) - nl0, km_))
if "--osm" in sys.argv:
    A = osm_api.area(np.vstack(NL).tolist()); print("osm_area: %d elements, bbox %s" % (len(A["elements"]), A["bbox"])); print("OSM DONE")
if "--corridor" in sys.argv:
    A = json.load(open(CACHE + "/osm_area.json", encoding="utf-8")); L = np.vstack(NL); Q = np.c_[TR.transform(L[:, 0], L[:, 1])]; lines, ids, hit = [], [], np.zeros(len(Q), bool)
    for e in A["elements"]:
        T = e.get("tags") or {}; g = [p for p in (e.get("geometry") or []) if p]
        if e["type"] != "way" or T.get("highway") not in DRIVE or len(g) < 2: continue
        U = dens([(p["lon"], p["lat"]) for p in g])[1]; D = np.hypot(U[:, None, 0] - Q[None, :, 0], U[:, None, 1] - Q[None, :, 1])
        if (D.min(1) < 8).mean() > .5 or (D.min(1) < 6).sum() > 12: lines.append([[p["lon"], p["lat"]] for p in g]); ids.append(e["id"]); hit |= D.min(0) < 9
    print("corridor: %d ways, covered %.1f %%" % (len(lines), 100 * hit.mean()), "not covered near (lon, lat):", np.round(L[~hit][::30], 4).tolist()[:12])
    json.dump(dict(name=REG["title"], width_m=70.0, lines=lines, ids=ids, circles=[list(c) for c in REG["circles"]], note="OSM API 2026-12-16, (c) OpenStreetMap contributors, ODbL."), open(CACHE + "/%s_corridor.json" % NAME, "w", encoding="utf-8"))
