"""
osm_api.py - OpenStreetMap data for a map straight from the OSM API (api.openstreetmap.org/api/0.6/map), for the
days when the public Overpass servers do not answer.

The area (route bounding box + margin) is downloaded once in small tiles and kept as cache_<track>/osm_area.json in
the same shape Overpass returns with "out geom" (ways and relation members carry their geometry). From that one
file the pieces the build reads are cut out with the same tag filters the Overpass queries used:
    loop_osm.json  town_osm.json  railway_osm.json  places_near_loop.json  landuse.json  forest.json
(c) OpenStreetMap contributors, ODbL.
"""
import os
import json
import math
import time
import urllib.request
import xml.etree.ElementTree as ET

import numpy as np

import trackcfg

CACHE = trackcfg.CACHE
UA = {"User-Agent": "bakony-ac-track-script/1.0"}
API = "https://api.openstreetmap.org/api/0.6/map?bbox=%.5f,%.5f,%.5f,%.5f"
TILE = 0.025                 # degrees per request (the API refuses more than 50 000 nodes)
MARGIN_M = 1600.0            # around the route: terrain radius (up to 1 km) + land-use padding + UTM grid tilt


def _tile(w, s, e, n, depth=0):
    try:
        raw = urllib.request.urlopen(urllib.request.Request(API % (w, s, e, n), headers=UA), timeout=180).read()
    except urllib.error.HTTPError as ex:
        if ex.code == 400 and depth < 3:          # too many nodes: quarter the tile
            mx, my = (w + e) / 2, (s + n) / 2
            out = []
            for b in ((w, s, mx, my), (mx, s, e, my), (w, my, mx, n), (mx, my, e, n)):
                out += _tile(*b, depth=depth + 1)
            return out
        raise
    return [ET.fromstring(raw)]


def area(route_ll, log=print):
    """all tagged OSM elements around the route, Overpass 'out geom' style. Cached."""
    fp = os.path.join(CACHE, "osm_area.json")
    if os.path.exists(fp):
        return json.load(open(fp, encoding="utf-8"))
    L = np.asarray(route_ll, float)[:, :2]
    dlat = MARGIN_M / 111320.0
    dlon = MARGIN_M / (111320.0 * math.cos(math.radians(L[:, 1].mean())))
    w, e = L[:, 0].min() - dlon, L[:, 0].max() + dlon
    s, n = L[:, 1].min() - dlat, L[:, 1].max() + dlat

    def want(x0, y0, x1, y1):            # only tiles the corridor touches
        return bool(((L[:, 0] > x0 - dlon) & (L[:, 0] < x1 + dlon) & (L[:, 1] > y0 - dlat) &
                     (L[:, 1] < y1 + dlat)).any())
    els = _download(w, s, e, n, want, log)
    out = {"bbox": [float(w), float(s), float(e), float(n)], "elements": els,
           "covered": [[float(w), float(s), float(e), float(n)]]}
    os.makedirs(CACHE, exist_ok=True)
    json.dump(out, open(fp, "w", encoding="utf-8"))
    log("OSM API: %d tagged elements kept" % len(els))
    return out


def extend(bbox, log=print):
    """add a whole box (lon0, lat0, lon1, lat1) to the cached area (a whole town for the open world). The land-use
    and forest caches are cut again afterwards. Returns True when something was downloaded."""
    fp = os.path.join(CACHE, "osm_area.json")
    A = json.load(open(fp, encoding="utf-8"))
    cov = A.get("covered") or [A["bbox"]]
    w, s, e, n = bbox

    def inside_cov(x0, y0, x1, y1):
        tol = 0.002
        return any(c[0] <= x0 + tol and c[1] <= y0 + tol and c[2] >= x1 - tol and c[3] >= y1 - tol for c in cov)
    if inside_cov(w, s, e, n):
        return False
    new = _download(w, s, e, n, lambda x0, y0, x1, y1: not inside_cov(x0, y0, x1, y1), log)
    have = {(el["type"], el["id"]): k for k, el in enumerate(A["elements"])}
    n_new = 0
    for el in new:
        key = (el["type"], el["id"])
        if key in have:
            old = A["elements"][have[key]]
            if el["type"] == "way" and len(el.get("geometry", [])) > len(old.get("geometry", [])):
                A["elements"][have[key]] = el
            continue
        have[key] = len(A["elements"])
        A["elements"].append(el)
        n_new += 1
    cov.append([float(w), float(s), float(e), float(n)])
    b = A["bbox"]
    A["bbox"] = [min(b[0], w), min(b[1], s), max(b[2], e), max(b[3], n)]
    A["covered"] = cov
    json.dump(A, open(fp, "w", encoding="utf-8"))
    for nm in ("landuse.json", "forest.json"):          # cut again from the bigger area
        p = os.path.join(CACHE, nm)
        if os.path.exists(p):
            os.remove(p)
    log("OSM API: area extended by %d elements" % n_new)
    return True


def _download(w, s, e, n, want, log=print):
    nodes, ways, rels = {}, {}, {}
    xs = np.arange(w, e, TILE)
    ys = np.arange(s, n, TILE)
    k = 0
    for x0 in xs:
        for y0 in ys:
            k += 1
            x1, y1 = min(x0 + TILE, e), min(y0 + TILE, n)
            if not want(x0, y0, x1, y1):
                continue
            for root in _tile(x0, y0, x1, y1):
                for nd in root.iter("node"):
                    nodes[int(nd.get("id"))] = (float(nd.get("lon")), float(nd.get("lat")),
                                                {t.get("k"): t.get("v") for t in nd.findall("tag")})
                for wy in root.iter("way"):
                    ways[int(wy.get("id"))] = ([int(r.get("ref")) for r in wy.findall("nd")],
                                               {t.get("k"): t.get("v") for t in wy.findall("tag")})
                for rl in root.iter("relation"):
                    rels[int(rl.get("id"))] = ([(m.get("type"), int(m.get("ref")), m.get("role") or "")
                                                for m in rl.findall("member")],
                                               {t.get("k"): t.get("v") for t in rl.findall("tag")})
            log("OSM API: tile %d / %d, %d nodes, %d ways so far" % (k, len(xs) * len(ys), len(nodes), len(ways)))
            time.sleep(1.0)

    def geom(nds):
        return [{"lat": nodes[i][1], "lon": nodes[i][0]} for i in nds if i in nodes]
    els = []
    for i, (lo, la, t) in nodes.items():
        if t:
            els.append({"type": "node", "id": i, "lat": la, "lon": lo, "tags": t})
    for i, (nds, t) in ways.items():
        if t and len(nds) >= 2:
            els.append({"type": "way", "id": i, "nodes": nds, "geometry": geom(nds), "tags": t})
    for i, (mem, t) in rels.items():
        if not t:
            continue
        mm = []
        for ty, ref, role in mem:
            if ty == "way" and ref in ways:
                mm.append({"type": "way", "ref": ref, "role": role, "geometry": geom(ways[ref][0])})
        if mm:
            els.append({"type": "relation", "id": i, "members": mm, "tags": t})
    return els


# ---------------------------------------------------------------- cutting the pieces out
def _pts(el):
    if el["type"] == "node":
        return [(el["lon"], el["lat"])]
    if el["type"] == "way":
        return [(g["lon"], g["lat"]) for g in el["geometry"]]
    return [(g["lon"], g["lat"]) for m in el["members"] for g in m["geometry"]]


class _Near:
    """distance (m) from points to the route, by a grid hash over 10 m samples of the route"""

    def __init__(self, route_ll, reach):
        L = np.asarray(route_ll, float)[:, :2]
        self.lat0 = L[:, 1].mean()
        self.kx, self.ky = 111320.0 * math.cos(math.radians(self.lat0)), 111320.0
        X, Y = L[:, 0] * self.kx, L[:, 1] * self.ky
        c = np.r_[0, np.cumsum(np.hypot(np.diff(X), np.diff(Y)))]
        s = np.arange(0, c[-1], 10.0)
        self.P = np.c_[np.interp(s, c, X), np.interp(s, c, Y)]
        self.cell = float(reach)
        self.grid = {}
        for k, (x, y) in enumerate(self.P):
            self.grid.setdefault((int(x // self.cell), int(y // self.cell)), []).append(k)

    def dist(self, lon, lat):
        x, y = lon * self.kx, lat * self.ky
        cx, cy = int(x // self.cell), int(y // self.cell)
        ids = [k for dx in (-1, 0, 1) for dy in (-1, 0, 1) for k in self.grid.get((cx + dx, cy + dy), ())]
        if not ids:
            return 1e9
        Q = self.P[ids]
        return float(np.hypot(Q[:, 0] - x, Q[:, 1] - y).min())

    def el_dist(self, el):
        """smallest distance of an element (its vertices, long edges sampled every 20 m)"""
        pts = _pts(el)
        best = 1e9
        for k, (lo, la) in enumerate(pts):
            best = min(best, self.dist(lo, la))
            if k and el["type"] != "node":
                lo0, la0 = pts[k - 1]
                d = math.hypot((lo - lo0) * self.kx, (la - la0) * self.ky)
                for j in range(1, int(d // 20.0) + 1):
                    f = j * 20.0 / d
                    best = min(best, self.dist(lo0 + (lo - lo0) * f, la0 + (la - la0) * f))
        return best


def _loop_match(el):
    """the tag filter of detail_osm.LOOP_KEYS"""
    t, ty = el["tags"], el["type"]
    if ty == "node":
        return any(k in t for k in ("barrier", "traffic_sign", "highway", "power", "amenity", "historic", "man_made",
                                    "place", "tourism", "shop")) or t.get("natural") == "tree"
    if ty == "way":
        return any(k in t for k in ("building", "barrier", "traffic_sign", "highway", "power", "waterway", "landuse",
                                    "leisure", "amenity", "man_made")) or \
            t.get("natural") in ("tree_row", "scrub", "wetland", "water")
    return "building" in t or "landuse" in t


def _town_match(el):
    t, ty = el["tags"], el["type"]
    if ty == "node":
        return any(k in t for k in ("amenity", "shop", "historic", "tourism", "highway", "man_made")) or \
            t.get("natural") == "tree"
    if ty == "way":
        return any(k in t for k in ("building", "amenity", "shop", "leisure", "landuse", "historic", "highway",
                                    "barrier", "man_made")) or t.get("natural") == "tree_row"
    return "building" in t


def _lu_match(el):
    t, ty = el["tags"], el["type"]
    if ty == "node":
        return t.get("natural") == "tree"
    if "landuse" in t or t.get("man_made") == "tailings_pond" or t.get("natural") in ("wood", "grassland", "scrub", "heath", "bare_rock", "scree", "sand",
                                              "wetland", "water") or t.get("leisure") in ("garden", "park", "pitch"):
        return True
    return ty == "way" and (t.get("barrier") == "hedge" or t.get("natural") == "tree_row")


def write_caches(route_ll, town_centres, log=print):
    """cut the build's cache files out of the area dump (only the ones that do not exist yet)"""
    names = ["loop_osm.json", "railway_osm.json", "places_near_loop.json", "landuse.json", "forest.json"]
    if all(os.path.exists(os.path.join(CACHE, n_)) for n_ in names + (["town_osm.json"] if town_centres else [])):
        return
    A = area(route_ll, log=log)
    els = A["elements"]

    def put(name, obj):
        json.dump(obj, open(os.path.join(CACHE, name), "w", encoding="utf-8"), ensure_ascii=False)

    def missing(name):
        return not os.path.exists(os.path.join(CACHE, name))
    if missing("loop_osm.json"):
        nr = _Near(route_ll, 160.0)
        out = [e for e in els if _loop_match(e) and nr.el_dist(e) <= 150.0]
        put("loop_osm.json", {"elements": out})
        log("loop_osm.json: %d elements within 150 m of the route" % len(out))
    if missing("town_osm.json") and town_centres:
        out = []
        for e in els:
            if not _town_match(e):
                continue
            if any(abs(la - c[0]) < 0.009 and abs(lo - c[1]) < 0.013 for lo, la in _pts(e) for c in town_centres):
                out.append(e)
        put("town_osm.json", {"elements": out})
        log("town_osm.json: %d elements around the town centres" % len(out))
    if missing("railway_osm.json"):
        nr = _Near(route_ll, 910.0)
        out = [e for e in els if e["type"] in ("way", "node") and "railway" in e["tags"] and nr.el_dist(e) <= 900.0]
        put("railway_osm.json", {"elements": out})
        log("railway_osm.json: %d elements" % len(out))
    if missing("places_near_loop.json"):
        nr = _Near(route_ll, 1510.0)
        L = np.asarray(route_ll, float)[:, :2]
        c = np.r_[0, np.cumsum(np.hypot(np.diff(L[:, 0]) * nr.kx, np.diff(L[:, 1]) * nr.ky))]
        out = []
        for e in els:
            pl = e["tags"].get("place")
            if e["type"] != "node" or pl not in ("city", "town", "village", "hamlet", "suburb"):
                continue
            dd = np.hypot((L[:, 0] - e["lon"]) * nr.kx, (L[:, 1] - e["lat"]) * nr.ky)
            k = int(np.argmin(dd))
            if dd[k] > 1500.0:
                continue
            out.append(dict(name=e["tags"].get("name", "?"),
                            place="town" if pl == "city" else ("hamlet" if pl == "suburb" else pl),
                            lat=e["lat"], lon=e["lon"], dist=round(float(dd[k])), km=round(float(c[k]) / 1000, 2)))
        out.sort(key=lambda o: o["km"])
        json.dump(out, open(os.path.join(CACHE, "places_near_loop.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        log("places: %s" % [(o["name"], o["place"], o["dist"]) for o in out])
    if missing("landuse.json"):
        out = [e for e in els if _lu_match(e)]
        put("landuse.json", {"bbox": A["bbox"], "data": {"elements": out}})
        log("landuse.json: %d elements" % len(out))
    if missing("forest.json"):
        out = [e for e in els if e["type"] != "node" and (e["tags"].get("landuse") == "forest" or
                                                           e["tags"].get("natural") == "wood")]
        put("forest.json", {"bbox": A["bbox"], "data": {"elements": out}})
        log("forest.json: %d elements" % len(out))
