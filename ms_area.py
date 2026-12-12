"""
ms_area.py - houses OpenStreetMap does not have, for a whole open-world area: Microsoft's Global ML Building Footprints
(open data, ODbL), the same tiles as ms_buildings.py (cache/msbuildings), cut to the open_areas of the map and to
what lies within REACH m of a street. -> <cache>/ms_buildings_area.json (Overpass-style elements, negative ids)
"""
import glob
import gzip
import json
import os

import numpy as np
from pyproj import Transformer

import detail_build as DB
import trackcfg

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = trackcfg.CACHE
REACH = 110.0
ID0 = -1000000


def main(log=print):
    tm = Transformer.from_crs(4326, trackcfg.CRS, always_xy=True)
    tl = Transformer.from_crs(trackcfg.CRS, 4326, always_xy=True)
    osm, roads = {}, []
    for fn in ("loop_osm.json", "osm_area.json", "town_osm.json"):
        fp = os.path.join(CACHE, fn)
        if not os.path.exists(fp):
            continue
        for e in json.load(open(fp, encoding="utf-8"))["elements"]:
            if e["type"] != "way" or not e.get("geometry"):
                continue
            t = e.get("tags", {})
            g = [p for p in e["geometry"] if p]
            if "building" in t:
                osm[e["id"]] = g
            elif t.get("highway") in ("residential", "unclassified", "tertiary", "secondary", "primary", "living_street"):
                X, Y = tm.transform([p["lon"] for p in g], [p["lat"] for p in g])
                roads.append(np.c_[X, Y])
    polys = [np.c_[tm.transform([p["lon"] for p in g], [p["lat"] for p in g])] for g in osm.values()]
    cell = 60.0
    grid = {}
    cen = np.array([p.mean(0) for p in polys])
    ext = np.array([np.ptp(p, axis=0).max() for p in polys])
    for k, p in enumerate(polys):
        lo, hi = p.min(0) // cell, p.max(0) // cell
        for a in range(int(lo[0]), int(hi[0]) + 1):
            for b in range(int(lo[1]), int(hi[1]) + 1):
                grid.setdefault((a, b), []).append(k)
    rg = set()
    for P in roads:
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        s = np.arange(0, L[-1] + 1, 15.0)
        q = np.floor(np.c_[np.interp(s, L, P[:, 0]), np.interp(s, L, P[:, 1])] / 30.0).astype(int)
        rg.update(map(tuple, q.tolist()))
    m = int(np.ceil(REACH / 30.0))
    near = {(a + i, b + j) for a, b in rg for i in range(-m, m + 1) for j in range(-m, m + 1) if i * i + j * j <= (m + 0.5) ** 2}
    allr = np.vstack(roads)
    lo0, la0 = tl.transform(*(allr.min(0) - 200))
    lo1, la1 = tl.transform(*(allr.max(0) + 200))
    have = {tuple(np.round(np.mean([[p["lon"], p["lat"]] for p in e["geometry"][:-1]], axis=0), 6))
            for e in (json.load(open(os.path.join(CACHE, "ms_buildings_add.json")))["elements"]
                      if os.path.exists(os.path.join(CACHE, "ms_buildings_add.json")) else [])}
    add_c = np.array([tm.transform(*c) for c in have]) if have else np.zeros((0, 2))
    out = []
    n = n_dup = 0
    for fp in sorted(glob.glob(os.path.join(HERE, "cache", "msbuildings", "*.csv.gz"))):
        with gzip.open(fp, "rt", encoding="utf-8") as f:
            for line in f:
                try:
                    g = json.loads(line)["geometry"]
                except Exception:  # noqa
                    continue
                if g.get("type") != "Polygon":
                    continue
                r = np.array(g["coordinates"][0], float)
                c = r[:-1].mean(0)
                if not (lo0 < c[0] < lo1 and la0 < c[1] < la1):
                    continue
                F = np.c_[tm.transform(r[:-1, 0], r[:-1, 1])]
                q = F.mean(0)
                if (int(q[0] // 30.0), int(q[1] // 30.0)) not in near or len(F) < 3:
                    continue
                n += 1
                area = abs(DB.poly_area(F))
                if area < 24.0 or area > 2500.0:
                    continue
                dup = len(add_c) and np.hypot(*(add_c - q).T).min() < 4.0
                if not dup:
                    for k in grid.get((int(q[0] // cell), int(q[1] // cell)), ()):
                        P = polys[k]
                        if np.hypot(*(cen[k] - q)) < 5.0 or DB.points_in_poly(q[:1], q[1:], P[:-1])[0] or \
                                DB.points_in_poly(F[:, 0], F[:, 1], P[:-1]).any() or \
                                DB.points_in_poly(P[:-1, 0], P[:-1, 1], F).any():
                            dup = True
                            break
                if dup:
                    n_dup += 1
                    continue
                rc, a, b, th = DB.min_rect(F)
                if area / max(4 * a * b, 1e-6) > 0.74:
                    ct, st = np.cos(th), np.sin(th)
                    F = np.array([(rc[0] + u * ct - v * st, rc[1] + u * st + v * ct) for u, v in ((-a, -b), (a, -b), (a, b), (-a, b))])
                lo, la = tl.transform(F[:, 0], F[:, 1])
                geom = [{"lon": float(x), "lat": float(y)} for x, y in zip(lo, la)]
                geom.append(dict(geom[0]))
                out.append({"type": "way", "id": ID0 - len(out), "tags": {"building": "yes", "source": "microsoft"}, "geometry": geom})
    json.dump({"elements": out}, open(os.path.join(CACHE, "ms_buildings_area.json"), "w"))
    log("Microsoft outlines near the streets: %d, already mapped: %d, ADDED: %d" % (n, n_dup, len(out)))


if __name__ == "__main__":
    main()
