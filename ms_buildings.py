"""
ms_buildings.py - buildings that OpenStreetMap does not have, from Microsoft's Global ML Building Footprints
(open data, ODbL; traced from aerial imagery). OSM has only the church in Kardosret, 4 buildings in Romand, none
around Beb's centre...

cache/ms_buildings_near.json (footprints within 200 m of the road, made from the Hungary tile 120231023) is merged
with the OSM buildings: an outline is added only when it does not overlap an OSM building. Outlines are tidied to
their best-fit rectangle when they nearly are one (the ML outlines are a little wobbly).
-> cache/ms_buildings_add.json : Overpass-style elements (negative ids, building=yes, source=microsoft)
"""
import os
import json
import numpy as np
from pyproj import Transformer

import detail_build as DB

HERE = os.path.dirname(os.path.abspath(__file__))
import trackcfg
CACHE = trackcfg.CACHE
REACH = 150.0


def fetch_near(reach=200.0, log=print):
    """download the Microsoft footprint tiles (zoom-9 quadkeys) covering the route and keep the outlines within
    `reach` m of it -> cache/ms_buildings_near.json"""
    import csv
    import gzip
    import io
    import math
    import urllib.request
    out_fp = os.path.join(CACHE, "ms_buildings_near.json")
    if os.path.exists(out_fp):
        return
    UA = {"User-Agent": "bakony-ac-track-script/1.0"}
    shared = os.path.join(HERE, "cache", "msbuildings")              # tiles are shared between maps
    os.makedirs(shared, exist_ok=True)
    r = np.array(json.load(open(os.path.join(CACHE, "route.json"))))[:, :2]

    def quadkey(lon, lat, z=9):
        n = 2 ** z
        x = int((lon + 180) / 360 * n)
        y = int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)
        q = ""
        for i in range(z, 0, -1):
            d, m = 0, 1 << (i - 1)
            d += 1 if x & m else 0
            d += 2 if y & m else 0
            q += str(d)
        return q
    keys = {quadkey(lo, la) for lo, la in r[::5]}
    lf = os.path.join(shared, "dataset-links.csv")
    if not os.path.exists(lf):
        open(lf, "wb").write(urllib.request.urlopen(urllib.request.Request(
            "https://minedbuildings.z5.web.core.windows.net/global-buildings/dataset-links.csv", headers=UA), timeout=120).read())
    rows = [row for row in csv.DictReader(io.open(lf, encoding="utf-8")) if row["QuadKey"] in keys]
    tm = Transformer.from_crs(4326, trackcfg.CRS, always_xy=True)
    X, Y = tm.transform(r[:, 0], r[:, 1])
    R = np.c_[X, Y]
    c = np.r_[0, np.cumsum(np.hypot(*np.diff(R, axis=0).T))]
    s_ = np.arange(0, c[-1], 8.0)
    P = np.c_[np.interp(s_, c, R[:, 0]), np.interp(s_, c, R[:, 1])]
    cell = 100.0
    rg = {}
    for k, (x, y) in enumerate(P):
        rg.setdefault((int(x // cell), int(y // cell)), []).append(k)
    lo0, lo1, la0, la1 = r[:, 0].min() - 0.01, r[:, 0].max() + 0.01, r[:, 1].min() - 0.01, r[:, 1].max() + 0.01
    out = []
    for row in rows:
        fp = os.path.join(shared, row["QuadKey"] + ".csv.gz")
        if not os.path.exists(fp):
            log("ms buildings: downloading tile %s (%s)" % (row["QuadKey"], row.get("Size")))
            open(fp, "wb").write(urllib.request.urlopen(urllib.request.Request(row["Url"], headers=UA), timeout=600).read())
        with gzip.open(fp, "rt", encoding="utf-8") as f:
            for line in f:
                try:
                    j = json.loads(line)
                except Exception:  # noqa
                    continue
                g = j.get("geometry", {})
                if g.get("type") != "Polygon":
                    continue
                ring = g["coordinates"][0]
                lo = sum(q[0] for q in ring) / len(ring)
                la = sum(q[1] for q in ring) / len(ring)
                if not (lo0 < lo < lo1 and la0 < la < la1):
                    continue
                x, y = tm.transform(lo, la)
                best = 1e9
                cx, cy = int(x // cell), int(y // cell)
                for dx in (-2, -1, 0, 1, 2):
                    for dy in (-2, -1, 0, 1, 2):
                        for k in rg.get((cx + dx, cy + dy), ()):
                            best = min(best, float(np.hypot(P[k, 0] - x, P[k, 1] - y)))
                if best < reach:
                    out.append({"ring": ring, "d": round(best, 1)})
    json.dump(out, open(out_fp, "w"))
    log("ms buildings: %d outlines within %.0f m of the route" % (len(out), reach))


def main():
    fetch_near()
    tm = Transformer.from_crs(4326, trackcfg.CRS, always_xy=True)
    tl = Transformer.from_crs(trackcfg.CRS, 4326, always_xy=True)
    osm = {}
    for fn in ("loop_osm.json", "zirc_osm.json", "csesznek_osm.json", "town_osm.json"):
        fp = os.path.join(CACHE, fn)
        if os.path.exists(fp):
            for e in json.load(open(fp, encoding="utf-8"))["elements"]:
                if e["type"] == "way" and "building" in e.get("tags", {}) and e.get("geometry"):
                    osm[e["id"]] = e
    polys = []
    for e in osm.values():
        X, Y = tm.transform([p["lon"] for p in e["geometry"]], [p["lat"] for p in e["geometry"]])
        polys.append(np.c_[X, Y])
    cen = np.array([p.mean(0) for p in polys])
    cell = 60.0
    grid = {}
    for k, c in enumerate(cen):
        grid.setdefault((int(c[0] // cell), int(c[1] // cell)), []).append(k)
    ms = json.load(open(os.path.join(CACHE, "ms_buildings_near.json")))
    out, n_dup, n_small = [], 0, 0
    for k, b in enumerate(ms):
        if b["d"] > REACH:
            continue
        ring = np.array(b["ring"])
        X, Y = tm.transform(ring[:, 0], ring[:, 1])
        F = np.c_[X, Y][:-1]
        if len(F) < 3:
            continue
        area = abs(DB.poly_area(F))
        if area < 22.0 or area > 2500.0:
            n_small += 1
            continue
        c = F.mean(0)
        dup = False
        cx, cy = int(c[0] // cell), int(c[1] // cell)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for j in grid.get((cx + dx, cy + dy), ()):
                    P = polys[j]
                    if np.hypot(*(cen[j] - c)) < 5.0 or DB.points_in_poly(np.array([c[0]]), np.array([c[1]]), P[:-1])[0] \
                            or DB.points_in_poly(np.array([cen[j][0]]), np.array([cen[j][1]]), F)[0]:
                        dup = True
        if dup:
            n_dup += 1
            continue
        rc, a, bb, th = DB.min_rect(F)
        if area / max(4 * a * bb, 1e-6) > 0.78:                 # nearly a rectangle: use the clean rectangle
            ct, st = np.cos(th), np.sin(th)
            F = np.array([(rc[0] + u * ct - v * st, rc[1] + u * st + v * ct) for u, v in ((-a, -bb), (a, -bb), (a, bb), (-a, bb))])
        lo, la = tl.transform(F[:, 0], F[:, 1])
        geom = [{"lon": float(x), "lat": float(y)} for x, y in zip(lo, la)]
        geom.append(geom[0])
        out.append({"type": "way", "id": -(k + 1), "tags": {"building": "yes", "source": "microsoft"}, "geometry": geom})
    json.dump({"elements": out}, open(os.path.join(CACHE, "ms_buildings_add.json"), "w"))
    print("OSM buildings: %d | Microsoft outlines within %d m: %d | already in OSM: %d | too small / large: %d | ADDED: %d" % (
        len(polys), REACH, sum(1 for b in ms if b["d"] <= REACH), n_dup, n_small, len(out)))
    # per village
    pl = json.load(open(os.path.join(CACHE, "places_near_loop.json"), encoding="utf-8"))
    A = np.array([tm.transform(np.mean([g["lon"] for g in e["geometry"][:-1]]), np.mean([g["lat"] for g in e["geometry"][:-1]])) for e in out])
    for p in pl:
        x, y = tm.transform(p["lon"], p["lat"])
        print("  %-20s OSM %4d  + Microsoft %4d  (within 600 m of the centre)" % (
            p["name"].encode("ascii", "replace").decode(), int((np.hypot(cen[:, 0] - x, cen[:, 1] - y) < 600).sum()),
            int((np.hypot(A[:, 0] - x, A[:, 1] - y) < 600).sum())))


if __name__ == "__main__":
    main()
