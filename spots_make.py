"""spots_make.py - writes cache_shared/spots.json: the v100 special starts, each on a road or car park that exists (OpenStreetMap, ODbL).
Run again only when a place is added. kind: climb / drag (path from start to finish along the mapped roads), lot (a car park's outline)."""
import glob, heapq, json
import numpy as np
from pyproj import Transformer
# from, to: scene metres near the road. The path begins 130 m before the start gate (the grid stands there).
CLIMBS = [("20_hegyi_urkut", "Hegyi futam: Ajka - Úrkút (7308)", (5026, -503), (8091, -377)),
          ("21_hegyi_kabhegy", "Hegyi futam: Úrkút - Kab-hegy", (11110, -2864), (11809, -6535)),
          ("22_hegyi_harskut", "Hegyi futam: Pénzesgyőr - Hárskút (83134)", (26072, 11572), (24516, 9833)),
          ("23_hegyi_csesznek", "Hegyi futam: Csesznek (82)", (27114, 29490), (28102, 25639)),
          ("24_hegyi_farkasgyepu", "Hegyi futam: Bakonyjákó - Farkasgyepű (83)", (6697, 13569), (8874, 11405))]
DRAG = [("30_gyorsulas_ajka", "Gyorsulás 402 m: 8-as út, Ajka - Tósokberend", 323309133)]      # the widest flat straight of the map (8.8 m, level within 0.3 m); the industrial road 155338935 is 5.8 m wide: too narrow for two
LOTS = [("31_drift_papa", "Drift: Pápa, nagy parkoló", 29488908, True), ("40_talalkozo_ajka", "Találkozó: Ajka, nagy parkoló", 155360380, False),
        ("41_talalkozo_papa", "Találkozó: Pápa, Várkert parkoló", 112396521, False), ("42_talalkozo_veszprem", "Találkozó: Veszprém, áruházi parkoló", 152825111, False)]
T = Transformer.from_crs(4326, 32633, always_xy=True)
W, xy, G = {}, {}, {}
for f in glob.glob("cache_*/osm_area.json") + glob.glob("cache_*/town_osm.json"):
    for e in json.load(open(f, encoding="utf-8"))["elements"]:
        if e["type"] == "way" and e.get("tags") and e.get("geometry") and all(e["geometry"]):
            W[e["id"]] = e
def loc(e):
    x, y = T.transform([p["lon"] for p in e["geometry"]], [p["lat"] for p in e["geometry"]])
    return np.c_[x, y] - [689700, 5220500]
for i, e in W.items():
    if e["tags"].get("highway") not in ("primary", "secondary", "tertiary", "unclassified", "track", "service", "residential"):
        continue
    P = loc(e); K = [(round(p["lon"], 7), round(p["lat"], 7)) for p in e["geometry"]]
    c = {"track": 1.5, "service": 2.0, "residential": 1.5}.get(e["tags"]["highway"], 1.0)
    for k, p in zip(K, P): xy[k] = p
    for a, b, d in zip(K, K[1:], np.hypot(*np.diff(P, axis=0).T)):
        G.setdefault(a, {})[b] = d * c; G.setdefault(b, {})[a] = d * c
KS = list(G); XY = np.array([xy[k] for k in KS])
def path(a, b):
    s, t = [KS[int(np.argmin(np.hypot(*(XY - q).T)))] for q in (a, b)]
    D, par, q = {s: 0}, {}, [(0, s)]
    while q:
        d, k = heapq.heappop(q)
        if k == t: break
        if d > D[k]: continue
        for n, l in G[k].items():
            if d + l < D.get(n, 9e9): D[n] = d + l; par[n] = k; heapq.heappush(q, (d + l, n))
    p = [t]
    while p[-1] != s: p.append(par[p[-1]])
    return np.array([xy[k] for k in p[::-1]])
def cut(P, a, n=1200.0):                                     # n metres of a way from the point nearest to a, towards the longer side
    i = int(np.argmin(np.hypot(*(P - a).T))); Q = P[i:] if len(P) - i > i else P[i::-1]
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(Q, axis=0).T))]; s = np.arange(0, min(n, L[-1]), 20.0)
    return np.c_[np.interp(s, L, Q[:, 0]), np.interp(s, L, Q[:, 1])]
out = []
for slug, nm, a, b in CLIMBS:
    out.append(dict(slug=slug, name=nm, kind="climb", P=path(a, b).round(2).tolist()))
for slug, nm, w in DRAG:
    out.append(dict(slug=slug, name=nm, kind="drag", P=cut(loc(W[w]), (-397, 1796)).round(2).tolist()))
for slug, nm, w, clear in LOTS:
    out.append(dict(slug=slug, name=nm, kind="lot", way=w, clear=clear, P=loc(W[w]).round(2).tolist()))
json.dump(out, open("cache_shared/spots.json", "w", encoding="utf-8"), ensure_ascii=False)
for o in out: print(o["slug"], len(o["P"]), "%.0f m" % np.hypot(*np.diff(np.array(o["P"]), axis=0).T).sum())
