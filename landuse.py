"""Real land use around the loop from OpenStreetMap (Overpass), rasterised to a class grid.

Classes (uint8):
  0 unmapped        -> falls back to the default meadow grass
  1 forest          (landuse=forest, natural=wood)
  2 meadow          (landuse=meadow, natural=grassland, landuse=grass/village_green)
  3 field           (landuse=farmland) - each field polygon also gets a crop, see CROPS
  4 orchard         (landuse=orchard / vineyard)
  5 scrub           (natural=scrub / heath)
  6 village         (landuse=residential / farmyard / allotments / cemetery, leisure=garden/park)
  7 bare            (landuse=quarry / construction / brownfield / industrial, natural=bare_rock / scree)
  8 wet             (natural=wetland / water)
Lines: hedges (barrier=hedge) and tree rows (natural=tree_row) are returned separately.

Data (c) OpenStreetMap contributors, ODbL.
"""
import json
import math
import os
import urllib.parse
import urllib.request

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
import trackcfg
CACHE = os.path.join(trackcfg.CACHE, "landuse.json")
OVERPASS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]

UNMAPPED, FOREST, MEADOW, FIELD, ORCHARD, SCRUB, VILLAGE, BARE, WET = range(9)
NAMES = ["unmapped", "forest", "meadow", "field", "orchard", "scrub", "village", "bare", "wet"]

# crops a field can carry in early summer (Bakony plateau): (key, share)
# Street View (July 2024) along 82 / 832 / 8301: mostly harvested cereal (stubble), some wheat still standing,
# alfalfa / hay; maize and sunflower in fewer fields than the national average suggested
CROPS = [("wheat", 0.22), ("stubble", 0.30), ("maize", 0.12), ("sunflower", 0.05), ("alfalfa", 0.21),
         ("plowed", 0.10)]

# paint order: later wins (so a meadow inside a residential area stays meadow, forest beats everything)
ORDER = [VILLAGE, FIELD, MEADOW, ORCHARD, SCRUB, BARE, WET, FOREST]


def classify(t):
    lu, nat, lei = t.get("landuse"), t.get("natural"), t.get("leisure")
    if lu == "forest" or nat == "wood":
        return FOREST
    if lu in ("meadow", "grass", "village_green", "recreation_ground") or nat == "grassland":
        return MEADOW
    if lu in ("farmland",):
        return FIELD
    if lu in ("orchard", "vineyard", "plant_nursery"):
        return ORCHARD
    if nat in ("scrub", "heath"):
        return SCRUB
    if lu in ("residential", "farmyard", "allotments", "cemetery", "religious") or lei in ("garden", "park", "pitch"):
        return VILLAGE
    if lu == "industrial" or lu in ("commercial", "retail"):
        # factory and shop estates are lawns, yards and trees between the halls; only tailings / slag ponds are bare
        # (the red-mud reservoirs between Ajka and Kolontar are mapped as landuse=industrial)
        nm = (t.get("name") or "").lower()
        if t.get("man_made") == "tailings_pond" or any(k in nm for k in ("iszap", "zagy", "salak", "medd")):
            return BARE
        return VILLAGE
    if lu in ("quarry", "construction", "brownfield", "landfill") or nat in ("bare_rock", "scree", "sand")             or t.get("man_made") == "tailings_pond":
        return BARE
    if nat in ("wetland", "water") or lu in ("basin", "reservoir"):
        return WET
    return None


def _http(url, timeout=200):
    req = urllib.request.Request(url, headers={"User-Agent": "bakony-ac-track-builder/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8")


def fetch(lon0, lat0, lon1, lat1, log=print):
    if os.path.exists(CACHE):
        c = json.load(open(CACHE, encoding="utf-8"))
        b = c["bbox"]
        tol = 0.008                      # a few hundred metres short at the far terrain edge is fine
        if b[0] <= lon0 + tol and b[1] <= lat0 + tol and b[2] >= lon1 - tol and b[3] >= lat1 - tol:
            return c["data"]
    bb = "%.5f,%.5f,%.5f,%.5f" % (lat0, lon0, lat1, lon1)
    sel = ['["landuse"]', '["natural"~"^(wood|grassland|scrub|heath|bare_rock|scree|sand|wetland|water)$"]',
           '["leisure"~"^(garden|park|pitch)$"]']
    parts = []
    for s in sel:
        parts += ["way%s(%s);" % (s, bb), "relation%s(%s);" % (s, bb)]
    parts += ['way["barrier"="hedge"](%s);' % bb, 'way["natural"="tree_row"](%s);' % bb,
              'node["natural"="tree"](%s);' % bb]
    q = "[out:json][timeout:240];(" + "".join(parts) + ");out geom;"
    data, err = None, None
    for ep in OVERPASS:
        try:
            data = json.loads(_http(ep + "?" + urllib.parse.urlencode({"data": q}), timeout=260))
            break
        except Exception as e:  # noqa
            err = e
    if data is None:
        if os.path.exists(CACHE):
            # Overpass down (2026-12): the cut from the OSM API area dump (osm_api) is a little smaller than the
            # terrain box - use it; the far terrain edge outside it is grass / forest by the fallback
            c = json.load(open(CACHE, encoding="utf-8"))
            log("landuse: Overpass failed (%s), using the cached %s (bbox %s)" % (err, os.path.basename(CACHE), c["bbox"]))
            return c["data"]
        raise RuntimeError("Overpass failed: %s" % err)
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    json.dump({"bbox": [lon0, lat0, lon1, lat1], "data": data}, open(CACHE, "w", encoding="utf-8"))
    log("landuse: downloaded %d OSM elements" % len(data.get("elements", [])))
    return data


def _assemble_rings(segs):
    """join way fragments (lists of (lon, lat)) into closed rings"""
    segs = [list(map(tuple, s)) for s in segs if len(s) >= 2]
    ends = {}
    for i, s in enumerate(segs):
        ends.setdefault(s[0], []).append(i)
        ends.setdefault(s[-1], []).append(i)
    used = [False] * len(segs)
    rings = []
    for i in range(len(segs)):
        if used[i]:
            continue
        used[i] = True
        ring = list(segs[i])
        while ring[0] != ring[-1]:
            nxt = next((j for j in ends.get(ring[-1], []) if not used[j]), None)
            if nxt is None:
                break
            used[nxt] = True
            s = segs[nxt]
            ring.extend(s[1:] if s[0] == ring[-1] else s[::-1][1:])
        if len(ring) >= 4 and ring[0] == ring[-1]:
            rings.append(ring)
    return rings


def _rings(el):
    """outer/inner rings (lists of (lon,lat)) of a way or multipolygon relation"""
    if el["type"] == "way":
        g = [(p["lon"], p["lat"]) for p in el.get("geometry") or [] if p]
        return [("outer", g)] if len(g) >= 4 and g[0] == g[-1] else []
    out = []
    for role in ("outer", "inner"):
        segs = [[(p["lon"], p["lat"]) for p in mb["geometry"]] for mb in el.get("members", [])
                if mb["type"] == "way" and mb.get("role", "outer") in ((role,) if role == "inner" else ("outer", ""))
                and mb.get("geometry")]
        out += [(role, r) for r in _assemble_rings(segs)]
    return out


def polygons(data):
    """-> list of dict(cls, id, rings=[(role, Nx2 lon/lat)], tags)"""
    out = []
    for el in data.get("elements", []):
        if el["type"] not in ("way", "relation"):
            continue
        t = el.get("tags", {})
        c = classify(t)
        if c is None:
            continue
        rr = _rings(el)
        if rr:
            out.append(dict(cls=c, id=el["id"], rings=[(r, np.array(g)) for r, g in rr], tags=t))
    return out


def lines(data):
    """hedges and tree rows -> list of (kind, Nx2 lon/lat); single trees -> Nx2 lon/lat"""
    L, T = [], []
    for el in data.get("elements", []):
        t = el.get("tags", {})
        if el["type"] == "way" and (t.get("barrier") == "hedge" or t.get("natural") == "tree_row") and el.get("geometry"):
            L.append(("hedge" if t.get("barrier") == "hedge" else "tree_row",
                      np.array([(p["lon"], p["lat"]) for p in el["geometry"] if p])))
        elif el["type"] == "node" and t.get("natural") == "tree":
            T.append((el["lon"], el["lat"]))
    return L, np.array(T).reshape(-1, 2)


def crop_of(pid):
    """stable crop choice per field polygon"""
    r = (pid * 2654435761 % 2 ** 32) / 2 ** 32
    acc = 0.0
    for k, w in CROPS:
        acc += w
        if r < acc:
            return k
    return CROPS[-1][0]


def rasterize(polys, to_m, ox, oy, x0, y0, x1, y1, res):
    """class grid (rows = y) and a field-id grid (index into the returned field list, -1 = none)"""
    from PIL import Image, ImageDraw
    W = int(math.ceil((x1 - x0) / res)) + 1
    H = int(math.ceil((y1 - y0) / res)) + 1
    cls = Image.new("L", (W, H), 0)
    fid = Image.new("I", (W, H), 0)          # field index + 1
    dc, df = ImageDraw.Draw(cls), ImageDraw.Draw(fid)
    fields = []

    def pix(ring):
        X, Y = to_m.transform(ring[:, 0], ring[:, 1])
        return list(zip(((np.asarray(X) - ox - x0) / res).tolist(), ((np.asarray(Y) - oy - y0) / res).tolist()))
    # big polygons first, smaller ones on top: a meadow / clearing mapped inside a large forest polygon must win
    # (drawing by class let the coarse forest outlines swallow every clearing next to the road)
    def _area(p):
        a_ = 0.0
        for r, g in p["rings"]:
            if r != "outer" or len(g) < 3:
                continue
            X, Y = to_m.transform(g[:, 0], g[:, 1])
            X, Y = np.asarray(X), np.asarray(Y)
            a_ += 0.5 * abs(np.dot(X, np.roll(Y, 1)) - np.dot(Y, np.roll(X, 1)))
        return a_
    rank = {c: k for k, c in enumerate(ORDER)}
    order = sorted((p for p in polys if p["cls"] in rank), key=lambda p: (-_area(p), rank[p["cls"]]))
    for p in order:
        c = p["cls"]
        if True:
            outer = [pix(g) for r, g in p["rings"] if r == "outer"]
            inner = [pix(g) for r, g in p["rings"] if r == "inner"]
            if not outer:
                continue
            xs = [q[0] for o in outer for q in o]
            ys = [q[1] for o in outer for q in o]
            if max(xs) < 0 or max(ys) < 0 or min(xs) > W or min(ys) > H:
                continue
            for o in outer:
                dc.polygon(o, fill=c)
            for o in inner:
                dc.polygon(o, fill=0)
            if c == FIELD:
                fields.append(dict(id=p["id"], crop=crop_of(p["id"])))
                for o in outer:
                    df.polygon(o, fill=len(fields))
                for o in inner:
                    df.polygon(o, fill=0)
    return np.asarray(cls).copy(), np.asarray(fid).astype(np.int64) - 1, fields
