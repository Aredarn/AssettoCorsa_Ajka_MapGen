"""carriageway widths measured on aerial photos (aerial.py): every street way of the open-world area and the loop
road, profiles across the road every ~12 m, the asphalt band grown out from the centre until the colour changes
(kerb, pavement, grass); medians per ~80 m piece and per way. -> cache_ajka/road_widths.json
    {"ways": {way_id: {"w": median m, "n": profiles, "pieces": [[s0, s1, w], ...]}}}
usage (Blender's python): python road_widths.py [way ids ...]   (no ids: all)
       python road_widths.py --areas [--force] [--dry] [--out=file]   (v82: the east / south-west country areas,
       see area_test; measured with profile_width2, "v": 2 in the json; --v2 uses it for the other ways too)"""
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
# --areas (v82): the country areas of the open world - every way within AREA_BAND of the east_corridor / sw_corridor
# lines or inside their village circles, the service roads too (streets.py builds them), and road 8 east of Rendek
os.environ.setdefault("TRACK", "ajka")          # the map (trackcfg); before v86 always Ajka
import trackcfg as _TC  # noqa: E402
AREA_FILES = tuple((_TC.T.get("country_corridors") or {}).get("files") or ()) + tuple(
    f for f in (_TC.T.get("open_areas") or ()) if _TC.NAME != "ajka" and f.endswith(".json"))
AREA_EXTRA = ("service", "trunk_link", "motorway_link")
SERVICE_NO = ("driveway", "emergency_access")        # (as streets.py: not built)
MARKED = ("trunk", "primary", "secondary", "tertiary", "trunk_link", "primary_link", "secondary_link", "tertiary_link")
AREA_BAND = 45.0     # m from a corridor line (the corridors are 70 m wide)
R8_LON = 17.55       # road 8 from Ajkarendek on (Kislod, Herend)


def area_test(cache, to_m, ox, oy):
    """-> near(P (n,2) local) -> True when any point lies in a corridor band or a village circle"""
    segs, circ = [], []
    for f in AREA_FILES:
        d = json.load(open(os.path.join(cache, f), encoding="utf-8"))
        for L in d.get("lines") or []:
            L = np.asarray(L, float)
            a, b = to_m.transform(L[:, 0], L[:, 1])
            Q = np.c_[np.asarray(a) - ox, np.asarray(b) - oy]
            segs += [(Q[k], Q[k + 1]) for k in range(len(Q) - 1)]
        for lon, lat, r in d.get("circles") or []:
            a, b = to_m.transform(lon, lat)
            circ.append((a - ox, b - oy, r))
    S0 = np.array([s[0] for s in segs])
    S1 = np.array([s[1] for s in segs])
    D = S1 - S0
    DD = np.maximum((D ** 2).sum(1), 1e-9)

    def near(P):
        for cx, cy, r in circ:
            if (np.hypot(P[:, 0] - cx, P[:, 1] - cy) < r).any():
                return True
        for p in P:
            t = np.clip(((p - S0) * D).sum(1) / DD, 0, 1)
            if (np.hypot(*(S0 + D * t[:, None] - p).T) < AREA_BAND).any():
                return True
        return False
    return near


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


# ------------------------------------------------------------------ v2 (v82): the country roads
# v1 grew the asphalt through anything bright and grey as "paint" - on the villages' gravel shoulders and concrete
# pavements that doubled the width (Szentgal 73115: 9 m for 6 m) - and stopped at the step between two lanes of a
# different shade (road 8: 6 m for 11 m). v2: paint is only bridged when asphalt follows (or kept as an edge line
# up to EDGE_LINE wide), the asphalt colour follows slow drift across the road (ADAPT), a side that ends in deep
# shadow (trees, a wall's shade) or a car does not give a width, and five parallel lines vote.
TOL2 = 24.0          # RGB distance from the seed colour
ADAPT = 13.0         # RGB distance from the running colour of the last ~1 m of asphalt
SAT2 = 26.0          # asphalt is grey: max - min channel
PAINT_RUN = 1.0      # m of paint bridged inside the carriageway
EDGE_LINE = 0.45     # m of paint kept at the outer edge (the edge line)
SHADE = 0.42         # a side with deep shade (darker than this times the asphalt) within 1.2 m past its edge: no width


def _sampler(img, px):
    I = img.astype(np.float32)
    h, w = I.shape[:2]

    def sample(x, y):
        c, r = px(np.asarray(x, float), np.asarray(y, float))
        c, r = np.atleast_1d(c), np.atleast_1d(r)
        out = np.full((len(c), 3), np.nan, np.float32)
        ok = (c >= 0) & (r >= 0) & (c < w - 1) & (r < h - 1)
        c, r = c[ok], r[ok]
        i, j = np.floor(r).astype(int), np.floor(c).astype(int)
        fr, fc = (r - i)[:, None], (c - j)[:, None]
        out[ok] = (I[i, j] * (1 - fr) * (1 - fc) + I[i, j + 1] * (1 - fr) * fc + I[i + 1, j] * fr * (1 - fc) +
                   I[i + 1, j + 1] * fr * fc)
        return out
    return sample


LANE_W = 3.3         # m per OSM lane: the width a road's lanes tag leads to expect
STEP_ON = 0.8        # a profile narrower than this times the expected width looks past its edges (lanes of a
STEP_MAX = 1.2       # different shade on the photo, road 8 at Herend) - up to this times the expected width


def _road_like(c, rc):
    """(k,3) colours -> a uniform grey paved surface (no grass, no deep shade); rc: the asphalt's colour (the
    photos have a tint of their own: the asphalt itself is greenish on some)"""
    m = np.median(c, axis=0)

    def green(x):
        return x[1] - (x[0] + x[2]) / 2
    return bool(m.max() - m.min() < 30 and 0.8 * rc.mean() < m.mean() < 215 and green(m) - green(rc) < 6 and
                (np.linalg.norm(c - m, axis=1) < TOL2).all())


def _grow(C, sat, paint, i0, rc, sg):
    """the asphalt from index i0 outwards (sg = -1 / +1) -> (edge index, index past the edge) or None (open)"""
    gap = int(round(GAP / DU))
    pr, el = int(round(PAINT_RUN / DU)), int(round(EDGE_LINE / DU))
    nu = len(C)

    def asph(k, ref):
        return (np.linalg.norm(C[k] - rc) < TOL2 or np.linalg.norm(C[k] - ref) < ADAPT) and sat[k] < SAT2 + 6
    i, last = i0, i0
    run = [C[i0]]
    while True:
        j = i + sg
        if j <= 0 or j >= nu - 1:
            return None                                   # never stopped: an open paved area
        ref = np.mean(run[-5:], axis=0)
        if asph(j, ref):
            run.append(C[j])
            i = last = j
            continue
        # not asphalt: a short gap (crack, manhole) or a paint line with asphalt behind it is bridged
        k = j
        while 0 < k < nu - 1 and not asph(k, ref):
            k += sg
            if abs(k - j) > max(gap, pr):
                break
        span = abs(k - j)
        is_paint = paint[j:k:sg].all() if span else False
        if 0 < k < nu - 1 and (span <= gap or (is_paint and span <= pr)) and asph(k, ref):
            i = last = k
            run.append(C[k])
            continue
        e, q = last, j                                    # the edge: an edge line is kept
        while 0 < q < nu - 1 and paint[q] and abs(q - j) < el:
            e = q
            q += sg
        return e, q


def profile_width2(sample, p, t, exp_w=None):
    n = np.array([-t[1], t[0]])
    u = np.arange(-HALF, HALF + 1e-6, DU)
    cols = []
    for dv in (-2.0, -1.0, 0.0, 1.0, 2.0):               # five parallel lines, median colour (cars, markings)
        q = p + t * dv
        cols.append(sample(q[0] + n[0] * u, q[1] + n[1] * u))
    C = np.nanmedian(np.stack(cols), axis=0)
    if np.isnan(C).any():
        return None
    C = np.stack([np.convolve(C[:, k], np.ones(3) / 3, "same") for k in range(3)], 1)    # 0.6 m running mean
    sat = C.max(1) - C.min(1)
    val = C.mean(1)
    # the seed: grey 1.2 m windows within SEARCH of the line; the nearest one that is not brighter than their median
    # (the mapped line of a two-way road is its centre line - paint, on a blurred photo a 1-3 m bright band)
    cand = []
    for o in np.arange(-SEARCH, SEARCH + 1e-6, DU):
        m = np.abs(u - o) < 0.6
        cm = np.median(C[m], axis=0)
        if cm.max() - cm.min() < SAT2 and 45 < cm.mean() < 175 and (np.linalg.norm(C[m] - cm, axis=1) < TOL2 * 0.8).all():
            cand.append((abs(o), int(np.argmin(np.abs(u - o))), cm))
    if not cand:
        return None
    vmed = np.median([c[2].mean() for c in cand])
    _, i0, rc = min(c for c in cand if c[2].mean() <= vmed + 5.0)
    paint = (sat < 30) & (val > rc.mean() + 30)
    E = {}
    for sg in (-1, 1):
        r = _grow(C, sat, paint, i0, rc, sg)
        if r is None:
            return None
        E[sg] = r

    def width():
        return (u[E[1][0]] + DU / 2) - (u[E[-1][0]] - DU / 2)
    if exp_w and width() < STEP_ON * exp_w:
        # lanes of a different shade: past the step, more paved road of another colour -> grow on through it
        for _ in range(3):
            best = None
            for sg in (-1, 1):
                q = E[sg][1]
                for skip in range(0, 9):                  # (up to 0.6 m of a seam, or 1.6 m of a blurred double
                    a = q + sg * skip                     # centre line, first)
                    win = list(range(a, a + sg * 6, sg))  # 1.2 m beyond
                    if min(win) <= 0 or max(win) >= len(u) - 1:
                        break
                    if skip > 3 and not all(val[x] > rc.mean() + 15 and sat[x] < 36 for x in range(q, a, sg)):
                        break
                    if _road_like(C[win], rc):
                        r = _grow(C, sat, (sat < 30) & (val > np.median(C[win], axis=0).mean() + 30),
                                  win[2], np.median(C[win], axis=0), sg)
                        if r is not None:
                            E2 = dict(E)
                            E2[sg] = r
                            w2 = (u[E2[1][0]] + DU / 2) - (u[E2[-1][0]] - DU / 2)
                            if w2 <= STEP_MAX * exp_w and (best is None or abs(w2 - exp_w) < best[0]):
                                best = (abs(w2 - exp_w), E2)
                        break
            if best is None or abs(width() - exp_w) <= best[0]:
                break
            E = best[1]
            if width() >= STEP_ON * exp_w:
                break
    for sg in (-1, 1):
        q = E[sg][1]
        beyond = val[[min(max(q + sg * k, 0), len(u) - 1) for k in range(0, 7)]]     # the next 1.2 m
        if beyond.min() < SHADE * rc.mean():
            return None                                   # shadow: the asphalt may well go on under it
    lo_, hi_ = u[E[-1][0]] - DU / 2, u[E[1][0]] + DU / 2
    w, off = hi_ - lo_, (hi_ + lo_) / 2
    if w < 2.5 or abs(off) > SEARCH + 1.0 + (2.0 if exp_w else 0.0):
        return None
    return w, off


def measure(ways_xy, A, log=print, v2=False, expect=None):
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
            smp = _sampler(img, px) if v2 else None
            for q, t, si in zip(Qc, T[c0:c0 + 10], s[c0:c0 + 10]):
                r = profile_width2(smp, q, t, (expect or {}).get(wid)) if v2 else profile_width(A, img, px, q, t)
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
                             tries=int(len(s)), L=round(float(L[-1]), 1), v=2 if v2 else 1,
                             prof=[[round(float(a), 1), round(float(b), 2), round(float(c), 2)] for a, b, c in R])
        if k % 50 == 0:
            log("road widths: %d / %d ways, %d tiles fetched" % (k, len(ways_xy), A.n_fetch))
    return out


if __name__ == "__main__":
    from pyproj import Transformer
    CACHE = _TC.CACHE
    ll = np.array(json.load(open(os.path.join(CACHE, "route.json"))))[:, :2]
    to_m = Transformer.from_crs(4326, _TC.CRS, always_xy=True)
    to_g = Transformer.from_crs(_TC.CRS, 4326, always_xy=True)
    X, Y = to_m.transform(ll[:, 0], ll[:, 1])
    ox, oy = round(float((np.min(X) + np.max(X)) / 2), -2), round(float((np.min(Y) + np.max(Y)) / 2), -2)
    els = {}
    for fn in ["loop_osm.json", "osm_area.json", "town_osm.json"] + list(_TC.T.get("extra_osm") or ()):
        if not os.path.exists(os.path.join(CACHE, fn)):
            continue
        for e in json.load(open(os.path.join(CACHE, fn), encoding="utf-8"))["elements"]:
            els[(e["type"], e["id"])] = e
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = [a for a in sys.argv[1:] if a.startswith("--")]
    areas = "--areas" in flags            # v82: the country areas (east_corridor / sw_corridor lines and circles)
    force = "--force" in flags            # re-measure ways already in the json
    want = set(int(a) for a in args)
    fn = os.path.join(CACHE, "road_widths.json")
    done = set(json.load(open(fn))["ways"]) if os.path.exists(fn) and areas and not force else set()
    cls_ok = CLASSES + (AREA_EXTRA if areas else ())
    near = area_test(CACHE, to_m, ox, oy) if areas else None
    ways = {}
    for (t, i), e in els.items():
        tg = e.get("tags", {})
        if t != "way" or tg.get("highway") not in cls_ok or not e.get("geometry") or tg.get("area") == "yes":
            continue
        if tg.get("highway") == "service" and tg.get("service") in SERVICE_NO:
            continue
        if want and i not in want:
            continue
        if str(i) in done:
            continue
        g = [p for p in e["geometry"] if p]
        a, b = to_m.transform([p["lon"] for p in g], [p["lat"] for p in g])
        P_ = np.c_[np.asarray(a) - ox, np.asarray(b) - oy]
        if areas:
            r8 = (tg.get("ref") or "").split(";")[0] == "8" and min(p["lon"] for p in g) > R8_LON
            if not (r8 or near(P_)):
                continue
        elif not ((P_[:, 0] > -9500) & (P_[:, 0] < 8500) & (P_[:, 1] > -8000) & (P_[:, 1] < 4000)).any():
            continue                                        # (the area cache reaches far beyond the map)
        ways[i] = P_
    print("road widths: %d ways to measure" % len(ways))
    if "--dry" in flags:
        import collections
        print(collections.Counter(els[("way", i)]["tags"].get("highway") for i in ways).most_common())
        sys.exit(0)
    A = aerial.Aerial(lambda x, y: to_g.transform(np.asarray(x) + ox, np.asarray(y) + oy), CACHE)
    expect = {}
    for i in ways:
        tg = els[("way", i)]["tags"]
        try:
            nl = int(str(tg.get("lanes", "")).split(";")[0])
        except ValueError:
            continue
        if tg.get("highway") in MARKED and nl >= 2:
            expect[i] = nl * LANE_W
    res = measure(ways, A, v2=areas or "--v2" in flags, expect=expect)
    out_ = [a[6:] for a in flags if a.startswith("--out=")]
    if out_:                                            # (a separate file, merged into the cache later)
        fn = out_[0]
    old = json.load(open(fn)) if os.path.exists(fn) else {"ways": {}}
    old["ways"].update(res)
    json.dump(old, open(fn, "w"), indent=0)
    print("measured %d of %d ways, %d tiles fetched -> %s" % (len(res), len(ways), A.n_fetch, fn))
