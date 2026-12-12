"""
prep_track.py - gathers everything build_track.py reads from the cache for the selected map (TRACK=...):
  route.json            geocoding + routing (build_track)
  loop_osm.json         OSM detail in a 150 m corridor around the route
  town_osm.json         OSM detail up to ~900 m around the town centres (shops, lots, bus stations...)
  places_near_loop.json villages / towns along the route (start layouts)
  railway_osm.json      railways within 900 m
  mly_loop_features.json Mapillary sign / pole / lamp detections (token needed; skipped without one)
  ms_buildings_add.json buildings OSM lacks (Microsoft open footprints)
Run with plain Python:   TRACK=ajka python prep_track.py
"""
import os
import json
import time
import urllib.request
import urllib.parse

import numpy as np
from pyproj import Transformer

import trackcfg as TC
import build_track as B
import detail_osm

UA = {"User-Agent": "bakony-ac-track-script/1.0"}
OVERPASS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]


def overpass(q, tries=3):
    err = None
    for _ in range(tries):
        for ep in OVERPASS:
            try:
                req = urllib.request.Request(ep, data=urllib.parse.urlencode({"data": q}).encode(), headers=UA)
                return json.loads(urllib.request.urlopen(req, timeout=240).read())
            except Exception as e:  # noqa
                err = e
        time.sleep(15)
    raise RuntimeError("Overpass failed: %s" % err)


def main():
    os.makedirs(TC.CACHE, exist_ok=True)
    ll = B.get_route_lonlat()[:, :2]
    tm = Transformer.from_crs(4326, TC.CRS, always_xy=True)
    X, Y = tm.transform(ll[:, 0], ll[:, 1])
    R = np.c_[X, Y]
    c = np.r_[0, np.cumsum(np.hypot(*np.diff(R, axis=0).T))]
    print("route: %.1f km, %d points" % (c[-1] / 1000, len(ll)), flush=True)
    if os.environ.get("OSM_SOURCE", "api") == "api":
        # the whole area once from the OSM API, then every cache file is cut out of it locally (the public
        # Overpass servers were not answering); OSM_SOURCE=overpass uses the Overpass queries below instead
        import osm_api
        osm_api.write_caches(ll, TC.T["town_centres"], log=lambda *a: print(*a, flush=True))
    detail_osm.fetch_loop(ll, log=print)
    s = np.arange(0, c[-1], 300.0)
    poly = ",".join("%.5f,%.5f" % (np.interp(v, c, ll[:, 1]), np.interp(v, c, ll[:, 0])) for v in s)
    fp = os.path.join(TC.CACHE, "places_near_loop.json")
    if not os.path.exists(fp):
        d = overpass('[out:json][timeout:120];node["place"~"^(city|town|village|hamlet|suburb)$"](around:1500,%s);out;' % poly)
        out = []
        for e in d["elements"]:
            x, y = tm.transform(e["lon"], e["lat"])
            dd = np.hypot(R[:, 0] - x, R[:, 1] - y)
            k = int(np.argmin(dd))
            pl = e["tags"]["place"]
            out.append(dict(name=e["tags"].get("name", "?"), place="town" if pl == "city" else ("hamlet" if pl == "suburb" else pl),
                            lat=e["lat"], lon=e["lon"], dist=round(float(dd[k])), km=round(float(c[k]) / 1000, 2)))
        out.sort(key=lambda o: o["km"])
        json.dump(out, open(fp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("places:", [(o["name"], o["place"], o["dist"]) for o in out])
    fp = os.path.join(TC.CACHE, "railway_osm.json")
    if not os.path.exists(fp):
        d = overpass('[out:json][timeout:180];(way["railway"](around:900,%s);node["railway"](around:900,%s););out geom;' % (poly, poly))
        json.dump(d, open(fp, "w", encoding="utf-8"))
        print("railway elements:", len(d["elements"]))
    fp = os.path.join(TC.CACHE, "town_osm.json")
    if not os.path.exists(fp) and TC.T["town_centres"]:
        seen = {}
        for la, lo in TC.T["town_centres"]:
            bb = "%.4f,%.4f,%.4f,%.4f" % (la - 0.009, lo - 0.013, la + 0.009, lo + 0.013)
            q = """[out:json][timeout:180];
(way["building"](%(b)s); relation["building"](%(b)s);
 way["amenity"](%(b)s); node["amenity"](%(b)s); way["shop"](%(b)s); node["shop"](%(b)s);
 way["leisure"](%(b)s); way["landuse"](%(b)s); node["historic"](%(b)s); way["historic"](%(b)s);
 node["tourism"](%(b)s); way["highway"](%(b)s); node["highway"](%(b)s); node["natural"="tree"](%(b)s);
 way["natural"="tree_row"](%(b)s); way["barrier"](%(b)s); way["man_made"](%(b)s); node["man_made"](%(b)s););
out geom;""" % {"b": bb}
            for e in overpass(q)["elements"]:
                seen[(e["type"], e["id"])] = e
        json.dump({"elements": list(seen.values())}, open(fp, "w", encoding="utf-8"))
        print("town detail elements:", len(seen))
    try:
        import mly_tiles
        if not os.path.exists(os.path.join(TC.CACHE, "mly_loop_features.json")):
            mly_tiles.main()
    except Exception as e:  # noqa
        print("Mapillary detections skipped:", type(e).__name__, str(e)[:80])
    import ms_buildings
    ms_buildings.main()


if __name__ == "__main__":
    main()
