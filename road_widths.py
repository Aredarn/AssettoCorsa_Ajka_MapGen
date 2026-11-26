"""carriageway widths measured on aerial photos (aerial.py): every street way of the open-world area and the loop
road, profiles across the road every ~12 m, the asphalt band grown out from the centre until the colour changes
(kerb, pavement, grass); medians per ~80 m piece and per way. -> cache_ajka/road_widths.json
    {"ways": {way_id: {"w": median m, "n": profiles, "pieces": [[s0, s1, w], ...]}}}
usage (Blender's python): python road_widths.py [way ids ...]   (no ids: all)"""
import json, math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import aerial

CLASSES = ("motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street",
           "primary_link", "secondary_link", "tertiary_link")
STEP = 12.0          # m between profiles
HALF = 11.0          # m each side
DU = 0.2             # m across
TOL = 26.0           # RGB distance from the road colour
GAP = 0.8            # m of other colour (markings, a manhole, a crack) bridged
SEARCH = 5.0         # m either side of the mapped line to find the asphalt


def profile_width(A, img, px, p, t):
    n = np.array([-t[1], t[0]])
    u = np.arange(-HALF, HALF + 1e-6, DU)
    cols = []
    for dv in (-1.2, 0.0, 1.2):                          # three parallel profiles, median colour (cars, markings)
        q = p + t * dv
        cols.append(A.sample(img, px, q[0] + n[0] * u, q[1] + n[1] * u))
    C = np.nanmedian(np.stack(cols), axis=0)
    if np.isnan(C).any():
        return None
    sat = C.max(1) - C.min(1)
    val = C.mean(1)
    # the asphalt nearest the mapped centre line (OSM and the photo differ by up to ~4 m): a 1 m window of grey
    i0, rc = None, None
    for o in sorted(np.arange(-SEARCH, SEARCH + 1e-6, DU), key=abs):
        m = np.abs(u - o) < 0.5
        cm = np.median(C[m], axis=0)
        if cm.max() - cm.min() < 32 and 40 < cm.mean() < 170 and (np.linalg.norm(C[m] - cm, axis=1) < TOL).all():
            i0, rc = int(np.argmin(np.abs(u - o))), cm
            break
    if i0 is None:
        return None                                       # no asphalt near the line (trees, shadow, grass)
    dist = np.convolve(np.linalg.norm(C - rc, axis=1), np.ones(3) / 3.0, mode="same")     # 0.6 m running mean
    ok = dist < TOL
    ok |= (sat < 30) & (val > rc.mean() + 35)             # paint
    gap = int(round(GAP / DU))
    edges = []
    for sg in (-1, 1):
        i, last, miss = i0, i0, 0
        while 0 < i < len(u) - 1:
            i += sg
            if ok[i]:
                last, miss = i, 0
            else:
                miss += 1
                if miss > gap:
                    break
        if i <= 0 or i >= len(u) - 1:
            return None                                   # never stopped: an open paved area
        edges.append(u[last] + sg * DU / 2)
    w = edges[1] - edges[0]
    off = (edges[1] + edges[0]) / 2
    if w < 2.5 or abs(off) > SEARCH + 1.0:
        return None
    return w, off


def measure(ways_xy, A, log=print):
    """ways_xy: {id: (n,2) local polyline} -> {id: dict(w, n, pieces, off)}"""
    out = {}
    for k, (wid, P) in enumerate(ways_xy.items()):
        P = np.asarray(P, float)
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        if L[-1] < 15.0:
            continue
        s = np.arange(6.0, L[-1] - 5.9, STEP) if L[-1] > 20 else np.array([L[-1] / 2])
        Q = np.c_[np.interp(s, L, P[:, 0]), np.interp(s, L, P[:, 1])]
        T = np.c_[np.interp(s + 2, L, P[:, 0]) - np.interp(s - 2, L, P[:, 0]),
                  np.interp(s + 2, L, P[:, 1]) - np.interp(s - 2, L, P[:, 1])]
        T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
        res = []
        for c0 in range(0, len(Q), 10):                    # ~120 m at a time: a long diagonal road's bounding box
            Qc = Q[c0:c0 + 10]                             # would be square kilometres of photo
            lo, hi = Qc.min(0) - HALF - 3, Qc.max(0) + HALF + 3
            img, px = A.patch(lo[0], lo[1], hi[0], hi[1])
            for q, t, si in zip(Qc, T[c0:c0 + 10], s[c0:c0 + 10]):
                r = profile_width(A, img, px, q, t)
                if r is not None:
                    res.append((si, r[0], r[1]))
        if len(res) < 2:
            continue
        R = np.array(res)
        pieces = []
        for a in np.arange(0, L[-1], 80.0):
            m = (R[:, 0] >= a) & (R[:, 0] < a + 80.0)
            if m.sum() >= 3:
                pieces.append([float(a), float(min(a + 80.0, L[-1])), round(float(np.median(R[m, 1])), 2)])
        out[str(wid)] = dict(w=round(float(np.median(R[:, 1])), 2), n=int(len(R)), off=round(float(np.median(R[:, 2])), 2),
                             iqr=round(float(np.subtract(*np.percentile(R[:, 1], [75, 25]))), 2), pieces=pieces,
                             tries=int(len(s)), L=round(float(L[-1]), 1),
                             prof=[[round(float(a), 1), round(float(b), 2), round(float(c), 2)] for a, b, c in R])
        if k % 50 == 0:
            log("road widths: %d / %d ways, %d tiles fetched" % (k, len(ways_xy), A.n_fetch))
    return out


if __name__ == "__main__":
    from pyproj import Transformer
    CACHE = os.path.join(HERE, "cache_ajka")
    ll = np.array(json.load(open(os.path.join(CACHE, "route.json"))))[:, :2]
    to_m = Transformer.from_crs(4326, 32633, always_xy=True)
    to_g = Transformer.from_crs(32633, 4326, always_xy=True)
    X, Y = to_m.transform(ll[:, 0], ll[:, 1])
    ox, oy = round(float((np.min(X) + np.max(X)) / 2), -2), round(float((np.min(Y) + np.max(Y)) / 2), -2)
    els = {}
    for fn in ("loop_osm.json", "osm_area.json", "town_osm.json"):
        for e in json.load(open(os.path.join(CACHE, fn), encoding="utf-8"))["elements"]:
            els[(e["type"], e["id"])] = e
    want = set(int(a) for a in sys.argv[1:])
    ways = {}
    for (t, i), e in els.items():
        tg = e.get("tags", {})
        if t != "way" or tg.get("highway") not in CLASSES or not e.get("geometry") or tg.get("area") == "yes":
            continue
        if want and i not in want:
            continue
        g = [p for p in e["geometry"] if p]
        a, b = to_m.transform([p["lon"] for p in g], [p["lat"] for p in g])
        P_ = np.c_[np.asarray(a) - ox, np.asarray(b) - oy]
        if not ((P_[:, 0] > -9500) & (P_[:, 0] < 8500) & (P_[:, 1] > -8000) & (P_[:, 1] < 4000)).any():
            continue                                        # (the area cache reaches far beyond the map)
        ways[i] = P_
    A = aerial.Aerial(lambda x, y: to_g.transform(np.asarray(x) + ox, np.asarray(y) + oy), CACHE)
    res = measure(ways, A)
    fn = os.path.join(CACHE, "road_widths.json")
    old = json.load(open(fn)) if os.path.exists(fn) else {"ways": {}}
    old["ways"].update(res)
    json.dump(old, open(fn, "w"), indent=0)
    print("measured %d of %d ways, %d tiles fetched -> %s" % (len(res), len(ways), A.n_fetch, fn))
