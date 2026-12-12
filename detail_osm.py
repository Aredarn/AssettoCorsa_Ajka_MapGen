"""
detail_osm.py - OpenStreetMap detail for one stretch of the track (Béb - Bakonykoppány - Bakonybél on road 8301).

Fetches (once, cached) everything within a corridor of the stretch: buildings, barriers, signs, bus stops, power
lines and poles, bridges, waterways, side roads, land use, trees, crosses... and hands it over as plain lists in
lon/lat. No Blender imports.
"""
import os
import json
import math
import urllib.request
import urllib.parse

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
import trackcfg
CACHE = trackcfg.CACHE
UA = {"User-Agent": "bakony-ac-track-script/1.0"}
OVERPASS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]

# the stretch, as two places on the road; the detail corridor follows the track centre line between them
STRETCH = {"name": "Beb-Bakonybel (8301)", "from": "Béb", "to": "Bakonybél"}
CORRIDOR_M = 150.0


def _get(url, timeout=180):
    return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read())


def stretch_line():
    """lon/lat polyline of the stretch (OSRM route between the two places, cached)"""
    p = os.path.join(CACHE, "stretch_route.json")
    if os.path.exists(p):
        return np.array(json.load(open(p, encoding="utf-8")))
    pts = []
    for nm in (STRETCH["from"], STRETCH["to"]):
        r = _get("https://nominatim.openstreetmap.org/search?" +
                 urllib.parse.urlencode({"q": nm + ", " + trackcfg.COUNTRY, "format": "json", "limit": 1}))
        pts.append((float(r[0]["lon"]), float(r[0]["lat"])))
    rt = _get("https://router.project-osrm.org/route/v1/driving/%f,%f;%f,%f?overview=full&geometries=geojson"
              % (pts[0] + pts[1]))["routes"][0]
    line = rt["geometry"]["coordinates"]
    json.dump(line, open(p, "w", encoding="utf-8"))
    return np.array(line)


def fetch(bbox):
    """all detail features in bbox = (south, west, north, east); cached as raw Overpass JSON"""
    p = os.path.join(CACHE, "stretch_osm.json")
    if os.path.exists(p):
        return json.load(open(p, encoding="utf-8"))
    b = "%.5f,%.5f,%.5f,%.5f" % bbox
    q = """[out:json][timeout:180];
(
 way["building"](%(b)s); relation["building"](%(b)s);
 way["barrier"](%(b)s); node["barrier"](%(b)s);
 node["traffic_sign"](%(b)s); way["traffic_sign"](%(b)s);
 node["highway"](%(b)s);
 way["highway"](%(b)s);
 way["power"](%(b)s); node["power"](%(b)s);
 way["waterway"](%(b)s);
 way["landuse"](%(b)s); relation["landuse"](%(b)s);
 way["leisure"](%(b)s); way["amenity"](%(b)s); node["amenity"](%(b)s);
 node["historic"](%(b)s); node["man_made"](%(b)s); way["man_made"](%(b)s);
 node["natural"="tree"](%(b)s); way["natural"~"tree_row|scrub|wetland|water"](%(b)s);
 node["place"](%(b)s);
 way["boundary"="administrative"]["admin_level"="8"](%(b)s);
 node["tourism"](%(b)s); node["shop"](%(b)s);
);
out geom;""" % {"b": b}
    data, err = None, None
    for ep in OVERPASS:
        try:
            data = _get(ep + "?" + urllib.parse.urlencode({"data": q}), timeout=200)
            break
        except Exception as e:  # noqa
            err = e
    if data is None:
        raise RuntimeError("Overpass failed: %s" % err)
    json.dump(data, open(p, "w", encoding="utf-8"))
    return data


LOOP_KEYS = """
 way["building"](around.c); relation["building"](around.c);
 way["barrier"](around.c); node["barrier"](around.c);
 node["traffic_sign"](around.c); way["traffic_sign"](around.c);
 node["highway"](around.c);
 way["highway"](around.c);
 way["power"](around.c); node["power"](around.c);
 way["waterway"](around.c);
 way["landuse"](around.c); relation["landuse"](around.c);
 way["leisure"](around.c); way["amenity"](around.c); node["amenity"](around.c);
 node["historic"](around.c); node["man_made"](around.c); way["man_made"](around.c);
 node["natural"="tree"](around.c); way["natural"~"tree_row|scrub|wetland|water"](around.c);
 node["place"](around.c);
 node["tourism"](around.c); node["shop"](around.c);
"""


def fetch_loop(line_lonlat, radius=CORRIDOR_M, step_m=150.0, cache_name="loop_osm.json", log=print):
    """the same features as fetch(), but in a corridor around the WHOLE loop (Overpass polyline 'around'),
    queried in pieces of ~6 km so no single request gets too big. Cached as one merged Overpass JSON."""
    p = os.path.join(CACHE, cache_name)
    if os.path.exists(p):
        return json.load(open(p, encoding="utf-8"))
    L = np.asarray(line_lonlat, float)
    mlat, mlon = 111320.0, 111320.0 * math.cos(math.radians(L[:, 1].mean()))
    c = np.r_[0, np.cumsum(np.hypot(np.diff(L[:, 0]) * mlon, np.diff(L[:, 1]) * mlat))]
    s = np.arange(0, c[-1] + step_m, step_m)
    pts = np.c_[np.interp(s, c, L[:, 0]), np.interp(s, c, L[:, 1])]
    seen = {}
    piece = 40                                  # 40 x 150 m = 6 km of road per request

    def run(seg):
        """one corridor query; on a timeout (dense towns) the piece is halved and tried again"""
        poly = ",".join("%.6f,%.6f" % (la, lo) for lo, la in seg)
        q = "[out:json][timeout:180];(" + LOOP_KEYS.replace("around.c", "around:%d,%s" % (radius, poly)) + ");out geom;"
        err = None
        for attempt in range(2):
            for ep in OVERPASS:
                try:
                    req = urllib.request.Request(ep, data=urllib.parse.urlencode({"data": q}).encode(), headers=UA)
                    return json.loads(urllib.request.urlopen(req, timeout=240).read()).get("elements", [])
                except Exception as e:  # noqa
                    err = e
            import time as _t
            _t.sleep(10)
        if len(seg) <= 4:
            raise RuntimeError("Overpass failed: %s" % err)
        h = len(seg) // 2
        log("loop OSM: piece too heavy (%s), splitting" % type(err).__name__)
        return run(seg[:h + 1]) + run(seg[h:])
    for k0 in range(0, len(pts), piece):
        seg = pts[max(0, k0 - 1):k0 + piece + 1]
        for el in run(seg):
            seen[(el["type"], el["id"])] = el
        log("loop OSM: %d / %d km, %d elements so far" % (min(len(pts), k0 + piece) * step_m / 1000,
                                                          len(pts) * step_m / 1000, len(seen)))
    out = {"elements": list(seen.values())}
    json.dump(out, open(p, "w", encoding="utf-8"))
    return out


def corridor_filter(elements, line_m, to_m, dist_m):
    """keep elements with any vertex within dist_m (metres) of the stretch; annotate the distance"""
    from math import hypot
    L = line_m
    # coarse grid hash of the line for fast distance tests
    cell = dist_m
    grid = {}
    for k, (x, y) in enumerate(L):
        grid.setdefault((int(x // cell), int(y // cell)), []).append(k)

    def dist(x, y):
        best = 1e18
        cx, cy = int(x // cell), int(y // cell)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for k in grid.get((cx + dx, cy + dy), ()):
                    d = hypot(L[k, 0] - x, L[k, 1] - y)
                    if d < best:
                        best = d
        return best

    out = []
    for el in elements:
        if el["type"] == "node":
            pts = [(el["lon"], el["lat"])]
        elif "geometry" in el:
            pts = [(g["lon"], g["lat"]) for g in el["geometry"] if g]
        elif "members" in el:
            pts = [(g["lon"], g["lat"]) for m in el["members"] for g in m.get("geometry", []) if g]
        else:
            continue
        if not pts:
            continue
        X, Y = to_m.transform([p[0] for p in pts], [p[1] for p in pts])
        d = min(dist(x, y) for x, y in zip(X, Y))
        if d <= dist_m:
            el["_dist"] = d
            out.append(el)
    return out


def summary(elements):
    import collections
    c = collections.Counter()
    for el in elements:
        t = el.get("tags", {})
        for k in ("building", "barrier", "highway", "power", "waterway", "landuse", "amenity", "historic",
                  "man_made", "natural", "traffic_sign", "leisure", "place", "tourism", "shop", "bridge"):
            if k in t:
                c["%s=%s" % (k, t[k] if k not in ("traffic_sign",) else t[k][:20])] += 1
    return c


if __name__ == "__main__":
    from pyproj import Transformer
    tm = Transformer.from_crs(4326, trackcfg.CRS, always_xy=True)
    line = stretch_line()
    X, Y = tm.transform(line[:, 0], line[:, 1])
    L = np.c_[X, Y]
    c = np.r_[0, np.cumsum(np.hypot(np.diff(L[:, 0]), np.diff(L[:, 1])))]
    s = np.arange(0, c[-1], 5.0)
    Ld = np.c_[np.interp(s, c, L[:, 0]), np.interp(s, c, L[:, 1])]
    pad = 0.003
    bbox = (line[:, 1].min() - pad, line[:, 0].min() - pad * 1.5, line[:, 1].max() + pad, line[:, 0].max() + pad * 1.5)
    data = fetch(bbox)
    print("stretch %.1f km, Overpass elements in bbox: %d" % (c[-1] / 1000, len(data["elements"])))
    near = corridor_filter(data["elements"], Ld, tm, CORRIDOR_M)
    print("within %.0f m of the road: %d" % (CORRIDOR_M, len(near)))
    for k, v in sorted(summary(near).items(), key=lambda kv: -kv[1])[:70]:
        print("  %5d  %s" % (v, k))
