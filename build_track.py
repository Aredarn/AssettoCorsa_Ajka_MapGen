"""
build_track.py - Bakony loop (Bakonykoppany - Bakonybel - Zirc - Csesznek - back)
for Assetto Corsa, built in Blender 5.x. No GDAL needed.

Run (from the Blender folder):
    blender.exe -b --python bakony_ac/build_track.py

Pipeline
  1. waypoints  : geocode the places (Nominatim)         -> bakony_ac/cache/waypoints.json
  2. route      : OSRM driving route through them, closed -> bakony_ac/cache/route.json
                  (or your own GPX / GeoJSON via ROUTE_FILE)
  3. elevation  : Terrarium DEM tiles (AWS open data), mosaicked and sampled with pyproj/numpy
  4. centreline : projected to UTM, resampled every ROAD_STEP m, smoothed in plan and in height
  5. road mesh  : ROAD_WIDTH ribbon, chunked, named 1ROAD_nnn
  6. terrain    : constrained Delaunay triangulation (mathutils) that is welded to the road
                  edges, carved/blended around the road, chunked, named 1GRASS_nnn
  7. AC extras  : AC_START / AC_PIT / AC_HOTLAP_START / AC_TIME empties, .blend + FBX export

Everything is cached, so re-runs only redo the geometry. Edit the CONFIG block below.
"""
import os
import sys
import json
import math
import time
import urllib.request
import urllib.parse
import shutil
import xml.etree.ElementTree as ET

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)              # the helper modules (detail_osm, detail_build, ...) live next to this file

# ============================== CONFIG ==============================
import trackcfg as TC                          # which map: TRACK=bakony (default) or TRACK=ajka ...
PLACES = TC.T["places"]                        # loop closes back to the first
VIA = TC.T["via"]                              # optional extra [lat, lon] points inserted before closing the loop
VIA_BEFORE = TC.T["via_before"]                # forced points on the main road before / after a waypoint (lat, lon)
VIA_AFTER = TC.T["via_after"]
ROUTE_FILE = ""       # path to a .gpx or .geojson to use INSTEAD of routing (recommended once you
                      # have drawn the exact roads you want)

CACHE_DIR = TC.CACHE
OUT_DIR = TC.OUT
OUT_NAME = TC.T["out_name"]

CRS_EPSG = TC.CRS      # UTM 33N (trackcfg "crs"), metres. (Hungary's EOV would be 23700.)
WIDTH_SCALE = float(TC.T.get("width_scale", 1.0))     # every carriageway wider by this factor (trackcfg)
ROAD_WIDTH = float(TC.T.get("road_width", 7.0)) * WIDTH_SCALE   # m, the widest carriageway of the map
ROAD_REF_W = {k_: v_ * WIDTH_SCALE for k_, v_ in TC.T["road_ref_w"].items()}                # m, by road number
ROAD_CLASS_W = {k_: v_ * WIDTH_SCALE for k_, v_ in {"trunk": 7.0, "primary": 7.0, "secondary": 6.0, "tertiary": 5.6}.items()}   # fallback by class
ROAD_STEP = 2.0       # m between centreline samples
SMOOTH_XY = 2.5       # m, gaussian sigma applied to the OSM polyline
SMOOTH_Z = 20.0       # m, gaussian sigma applied to the road height profile
PROFILE_LAMBDA = float(TC.T.get("profile_lambda", 500.0))    # was 6000 ("flatter"); the user found real hills / dips missing: keep ~500 m features   # strength of the road-height trend filter (0 = off). Real roads have steady grades with few
                          # bends; the 30 m elevation data adds 3-8 m humps (300-600 m long) that the road does not have.
                          # Higher = flatter/straighter profile, lower = follows the elevation data more closely.
MAX_GRADE = 0.13       # road gradient cap (13 %): the 30 m elevation data has local spikes steeper than any real road here
MIN_RADIUS = 8.0      # m, tighter bends are locally rounded off (must be > ROAD_WIDTH/2)

DEM_ZOOM = 13         # Terrarium zoom (13 ~ 13 m/px at this latitude; source data is ~30 m anyway)

TERRAIN_RADIUS = float(TC.T.get("terrain_radius", 800.0))   # m of terrain kept around the road
TERRAIN_GRID = 25.0      # m spacing of the far terrain
BLEND_DIST = 32.0        # m over which terrain is pulled from road height back to the DEM
RING_OFFSETS = (4.0, 10.0, 20.0, 32.0)   # m from road edge, dense points next to the road
RING_STEP = 8.0          # m along the road between ring points

CHUNK_ROAD_M = 2000.0    # road chunk length
CHUNK_TERRAIN_M = 2000.0 # terrain chunk size
TEX_ROAD_LEN = 12.0      # m of road per texture tile (the centre-line dash cycle is 3 m paint + 9 m gap)
ROAD_MARKINGS = True     # edge lines + dashed centre line baked into the road texture
TEX_DIR = os.path.join(HERE, "textures")
SPRITE_DIR = os.path.join(TEX_DIR, "sprites")
REGEN_TEXTURES = False   # True to regenerate road_diff.png / road_nrm.png
TEX_TERRAIN = 6.0        # m per texture tile on the terrain (grass / forest / rock)
FOREST = True            # use OSM forest polygons (Overpass) to put the forest-floor texture under trees
FOREST_RES = 10.0        # m per pixel of the forest mask
TOWN_CENTRES = TC.T["town_centres"]   # (lat, lon) of town centres
TOWN_RADIUS = 650.0      # m around a place=town node (Zirc) that gets kerbs, lamps, street trees, taller blocks
HOUSE_PADS = True        # level the ground under and around every house near the road (no pedestal houses)
RAILWAY = True           # railways near the loop (railway.py, cache/railway_osm.json): track, level crossings, platforms
COPERNICUS = True        # Copernicus HRL 10 m tree cover density + leaf type: real woods, clearings, tree groups, species
WORLDCOVER = True        # ESA WorldCover 2021 (10 m): OSM forest that the satellite map sees as open land -> meadow
FOREST_SETBACK = 4.0     # m from the road edge that stay grass (verge) even inside forest
LANDUSE = True           # real land use from OSM (landuse.py): fields with crops, meadows, orchards, scrub, hedges
LANDUSE_RES = 4.0        # m per pixel of the land-use raster
VERGE_M = 6.5            # m from the road edge kept as mown verge grass in front of fields and meadows
CROP_CARDS = True        # the front rows of maize / sunflower / wheat next to the road as alpha cards
FOREST_SHRUBS = True     # shrub wall at forest edges + understory near the road (sprite_grade.py makes the sprites)
SHOULDER = True          # pale limestone gravel shoulder along both road edges (as on road 8301 since the 2018 resurfacing)
SIDEWALKS = True         # concrete sidewalk along the main road through villages and towns (Street View: Zirc, Bakonyszentkiraly)
SIDEWALK_FROM = 1.9      # m from the road edge
SIDEWALK_W = 1.4         # m
SHOULDER_W = 0.55        # m (2024: a narrow, partly grassed-over strip; 2018 right after resurfacing ~1 m)
HOUSE_COLOURS_FROM_PHOTOS = False   # mly_house_colors.py: checked 2026-11-15, the samples land on signs / trees / sky
NIGHT_LIGHTS = True      # CSP: street lamps light the road at night, some house windows and lamp heads glow
GRASS_FX = True          # write extension/ext_config.ini: CSP Grass FX 3D grass on verges, lawns, meadows, alfalfa
DITCHES = True           # roadside V-ditches on the detailed stretch (OSM ditches + rural-road rule)
DITCH_FROM = 1.3         # m from the road edge where the ditch starts (the shoulder before it stays level)
DITCH_WIDTH = 2.6        # m across the top
DITCH_DEPTH = 0.35       # m
DETAIL_WHOLE_LOOP = True # houses, signs, poles, guardrails, ditches... on the whole loop (not only Beb-Bakonybel)
DETAIL = True            # village & roadside detail on the Beb - Bakonykoppany - Bakonybel stretch (detail_osm.py)
TREES = True             # 3D trees on forest ground (near: low-poly meshes, far: cross-plane billboards)
TREE_BANDS = (           # (from, to) m from the road edge, "near" = also a collidable trunk, grid cell m, size multiplier
    (7.0, 18.0, "near", 6.5, 1.00),
    (18.0, 110.0, "far", 7.5, 1.00),
    (110.0, 300.0, "far", 13.0, 1.25),
    (2.8, 7.0, "near", 5.5, 1.00),          # only on twisty forest roads (canopy over the road), see build()
)
TREE_BROAD_SQUEEZE = 0.58   # Sapling trees are open-grown (as wide as tall); squeeze their width to forest-grown proportions
PHYSICS_DIST = 32.0        # m from the centre line: terrain closer than this is collision geometry
TREE_DENSITY = 1.0       # multiplier on all bands; lower it (e.g. 0.5) if the FBX is too heavy
TREE_MAX_SLOPE = 30.0    # degrees; no trees on steeper ground
TREE_MAX_VERTS = 60000   # per object (Assetto Corsa meshes are limited to 16-bit indices)
CHUNK_TREES_M = 600.0
TREE_SHADOW_M = 50.0     # m from the nearest road: trees further out cast no shadow (ac_package: TREEF chunks)
ROCK_SLOPE = 21.0       # degrees; steeper triangles get the rock texture (30 m DEM smooths cliffs away)

VILLAGE_STARTS = True    # one Assetto Corsa layout per village on the loop, each starting there
VILLAGE_MAX_DIST = 900.0 # m: OSM place nodes further than this from the road are not on the loop
N_START = 12             # AC_START_0..n  (Kunos tracks use 24; staggered grid, 7 m between rows)
N_PIT = 12               # AC_PIT_0..n    (placeholders: there is no pit lane yet)
START_ROW_M = 7.0        # distance between grid rows
PIT_BACK_M = 110.0       # the pit slots stand behind the whole grid: the game's PIT marshal stood in the lane at the start
START_LANE_M = 1.75      # grid slots alternate between +/- this lateral offset
TRACK_TITLE = TC.T["title"]
TRACK_DESC = TC.T["desc"] + TC.CREDITS + (TC.LIDAR_CREDIT if TC.T.get("dem_lidar") else "")

EXPORT_FBX = False       # also export an FBX (for editing in KS Editor); the .kn5 below does not need it
WRITE_KN5 = True         # write the .kn5 directly and zip the track for Content Manager
UA = "bakony-ac-track-script/1.0"
# ====================================================================


def log(*a):
    print("[track]", *a, flush=True)


STAGES = []                                          # (name, seconds since the epoch): the build's clock (v98)


def stage(name):
    """a main step of the build begins: its time goes into the log, the table at the end tells where the time went"""
    now = time.time()
    if STAGES:
        log("[time] %s: %.0f s" % (STAGES[-1][0], now - STAGES[-1][1]))
    STAGES.append((name, now))


def stage_table():
    stage("end")
    d = [(b[1] - a[1], a[0]) for a, b in zip(STAGES[:-1], STAGES[1:])]
    tot = max(sum(q[0] for q in d), 1e-9)
    log("[time] all steps %.0f s: %s" % (tot, ", ".join("%s %.0f s (%.0f %%)" % (n_, t_, 100 * t_ / tot) for t_, n_ in sorted(d, reverse=True))))


def K5_NM_PROPS(amb, dif, spec, exp):
    import kn5_writer
    return kn5_writer.NM_PROPS(amb, dif, spec, exp)


def K5_PP_PROPS(amb, dif):
    import kn5_writer
    return kn5_writer.PERPIXEL_PROPS(amb, dif)


def phys_name(i, key):
    """Kunos naming for collision meshes: two-digit index, surface key, optional 3-digit suffix (01ROAD, 03ROAD015).
    The key must match surfaces.ini or one of the built-in names (ROAD, GRASS, SAND, WALL)."""
    return "%02d%s" % ((i + 1) % 100, key) + ("%03d" % ((i + 1) // 100) if i + 1 >= 100 else "")


# ---------------------------------------------------------------- web helpers
def http_get(url, binary=False, tries=3, timeout=60):
    last = None
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = r.read()
            return data if binary else data.decode("utf-8")
        except Exception as e:  # noqa
            last = e
            time.sleep(1.5 * (k + 1))
    raise RuntimeError("request failed: %s (%s)" % (url, last))


def load_json(path):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return _places_patch(data, os.path.basename(path))
    return None


_RELB = {}


def _relation_buildings(data, name):
    """(v100) the buildings OSM holds as multipolygon relations as closed ways, and the Microsoft outlines on them dropped"""
    if not isinstance(data, dict) or "elements" not in data:
        return data
    import bldrel as _BR
    if name in ("loop_osm.json", "osm_area.json", "town_osm.json"):
        w_ = _BR.ways(data["elements"])
        return dict(data, elements=list(data["elements"]) + w_) if w_ else data
    if name in ("ms_buildings_area.json", "ms_buildings_add.json"):
        if "w" not in _RELB:
            d_ = {}
            for fn_ in ("loop_osm.json", "osm_area.json", "town_osm.json"):
                p_ = os.path.join(CACHE_DIR, fn_)
                if os.path.exists(p_):
                    with open(p_, encoding="utf-8") as f_:
                        d_.update((q_["id"], q_) for q_ in _BR.ways(json.load(f_).get("elements", [])))
            _RELB["w"] = list(d_.values())
        bad_ = _BR.inside(data["elements"], _RELB["w"])
        return dict(data, elements=[e_ for e_ in data["elements"] if e_["id"] not in bad_]) if bad_ else data
    return data


# side streets that end a few metres before the road they open on (OSM): way -> the road. Without the last metres the two got heights of their own
# (v99, Bakonyszentkiraly (28459, 28896): a step of 1.5 m between Ady utca and Kossuth utca)
JOIN_WAYS = {170928550: 277784402}


# nodes moved a few metres east / north, by way and node number (v103: the lane past the MOL shop in Veszprem ran under the shop's corner)
MOVE_NODES = {734172261: {-1: (2.0, -4.5)}, 734172262: {0: (2.0, -4.5), 1: (2.0, -5.5), 2: (0.0, -4.0)}}


def _join_ways(data, name):
    if not name.endswith(".json") or not isinstance(data, dict) or not data.get("elements"):
        return data
    for e in data["elements"]:
        if e.get("type") == "way" and e.get("id") in MOVE_NODES and e.get("geometry") and not e.get("moved_"):
            e["geometry"] = [dict(p) if p else p for p in e["geometry"]]
            for k_, (dx_, dy_) in MOVE_NODES[e["id"]].items():
                if len(e["geometry"]) > (k_ if k_ >= 0 else -k_ - 1) and e["geometry"][k_]:
                    e["geometry"][k_]["lon"] += dx_ / 75800.0
                    e["geometry"][k_]["lat"] += dy_ / 111200.0
            e["moved_"] = True
    by = {e["id"]: e for e in data["elements"] if e.get("type") == "way" and (e["id"] in JOIN_WAYS or e["id"] in JOIN_WAYS.values())}
    for a_, b_ in JOIN_WAYS.items():
        g, h = (by.get(a_) or {}).get("geometry"), (by.get(b_) or {}).get("geometry")
        if not g or not h:
            continue
        d_ = lambda p, q: math.hypot((p["lon"] - q["lon"]) * 75800.0, (p["lat"] - q["lat"]) * 111200.0)   # noqa: E731
        k_, t_ = min(((k, q) for k in (0, -1) for q in h), key=lambda v: d_(g[v[0]], v[1]))
        if 0.5 < d_(g[k_], t_) < 20.0:
            by[a_]["geometry"] = [dict(t_)] + g if k_ == 0 else g + [dict(t_)]
            by[a_].pop("nodes", None)
    return data


def _places_patch(data, name):
    """the OSM data as it is at the places the driver knows (places.py): applied to every OSM file the build reads"""
    data = _relation_buildings(data, name)
    data = _join_ways(data, name)
    if TC.T.get("fuel_stations") and name.endswith(".json") and isinstance(data, dict) and "elements" in data:
        import fuel as _FU                                  # the real fuel stations (fuel.py): forecourts and lanes
        data = _FU.patch(data, name)
    if name not in ("loop_osm.json", "osm_area.json", "town_osm.json", "ms_buildings_area.json") or not data:
        return data
    import places as _PLp
    return _PLp.patch(data, name) if _PLp.STATE else data


def save_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


# ---------------------------------------------------------------- route
def get_waypoints():
    path = os.path.join(CACHE_DIR, "waypoints.json")
    wp = load_json(path)
    if wp and [w["name"] for w in wp] == PLACES:
        return wp
    wp = []
    for name in PLACES:
        q = urllib.parse.urlencode({"q": name + ", " + TC.COUNTRY, "format": "json", "limit": 1,
                                    "countrycodes": "hu"})
        res = json.loads(http_get("https://nominatim.openstreetmap.org/search?" + q))
        if not res:
            raise RuntimeError("could not geocode %r" % name)
        wp.append({"name": name, "lat": float(res[0]["lat"]), "lon": float(res[0]["lon"]),
                   "display": res[0].get("display_name", "")})
        log("geocoded %-14s %.5f, %.5f" % (name, wp[-1]["lat"], wp[-1]["lon"]))
        time.sleep(1.1)  # Nominatim usage policy: max 1 request/second
    save_json(path, wp)
    return wp


def route_osrm():
    path = os.path.join(CACHE_DIR, "route.json")
    cached = load_json(path)
    if cached:
        return np.array(cached, dtype=float)
    wp = get_waypoints()
    for w in wp:                       # geocoded points that are off the main road: pinned in trackcfg
        fix_ = TC.T.get("waypoint_fix", {}).get(w["name"])
        if fix_:
            w["lat"], w["lon"] = fix_
    pts = []
    for w in wp:                       # forced points on the main road before / after a waypoint (lat, lon)
        pts += [(v[1], v[0]) for v in VIA_BEFORE.get(w["name"], [])]
        pts.append((w["lon"], w["lat"]))
        pts += [(v[1], v[0]) for v in VIA_AFTER.get(w["name"], [])]
    pts += [(v[1], v[0]) for v in VIA] + [(wp[0]["lon"], wp[0]["lat"])]
    # Route leg by leg. OSRM's fastest route often returns along the road it came on, so for every
    # leg we ask for alternatives and keep the one that re-uses the least already-chosen road.
    from pyproj import Transformer
    tm = Transformer.from_crs(4326, CRS_EPSG, always_xy=True)

    def dense(line, step=10.0):
        a = np.array(line, dtype=float)
        x, y = tm.transform(a[:, 0], a[:, 1])
        x, y = np.asarray(x), np.asarray(y)
        c = np.r_[0.0, np.cumsum(np.hypot(np.diff(x), np.diff(y)))]
        s = np.arange(0.0, c[-1], step)
        return np.c_[np.interp(s, c, x), np.interp(s, c, y)]

    def shared_len(chosen, cand):
        """metres of cand lying within 12 m of already chosen legs"""
        if not chosen:
            return 0.0
        cells = {}
        for p in np.vstack(chosen):
            cells.setdefault((int(p[0] // 12), int(p[1] // 12)), []).append(p)
        n = 0
        for p in cand:
            cx, cy = int(p[0] // 12), int(p[1] // 12)
            if any(np.hypot(*(q - p)) < 12.0 for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                   for q in cells.get((cx + dx, cy + dy), [])):
                n += 1
        return n * 10.0

    legs_ll, legs_d = [], []
    for k in range(len(pts) - 1):
        a, b = pts[k], pts[k + 1]
        url = ("https://router.project-osrm.org/route/v1/driving/%.6f,%.6f;%.6f,%.6f"
               "?overview=full&geometries=geojson&alternatives=3&steps=false" % (a + b))
        res = json.loads(http_get(url))
        if res.get("code") != "Ok":
            raise RuntimeError("OSRM: %s" % res)
        best = None
        for rt in res["routes"]:
            line = rt["geometry"]["coordinates"]
            d = dense(line)
            sh = shared_len(legs_d, d)
            score = sh + 0.05 * rt["distance"]        # mostly avoid overlap, slightly prefer short
            if best is None or score < best[0]:
                best = (score, line, d, rt["distance"], sh)
        log("leg %d: %.1f km (%d alternatives, %.1f km shared with earlier legs)" %
            (k + 1, best[3] / 1000.0, len(res["routes"]), best[4] / 1000.0))
        legs_ll.append(best[1])
        legs_d.append(best[2])
        time.sleep(0.3)
    line = []
    for seg in legs_ll:
        line += seg if not line else seg[1:]
    log("OSRM loop: %d points" % len(line))
    save_json(path, line)
    return np.array(line, dtype=float)


def route_from_file(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".gpx":
        root = ET.parse(path).getroot()
        pts = [(float(e.get("lon")), float(e.get("lat")))
               for e in root.iter() if e.tag.split("}")[-1] in ("trkpt", "rtept")]
    else:
        gj = load_json(path)
        feats = gj["features"] if gj.get("type") == "FeatureCollection" else [gj]
        pts = []
        for f in feats:
            g = f.get("geometry", f)
            if g["type"] == "LineString":
                pts += [(c[0], c[1]) for c in g["coordinates"]]
            elif g["type"] == "MultiLineString":
                for ls in g["coordinates"]:
                    pts += [(c[0], c[1]) for c in ls]
    if len(pts) < 10:
        raise RuntimeError("route file has too few points")
    return np.array(pts, dtype=float)


def get_route_lonlat():
    if ROUTE_FILE:
        return route_from_file(ROUTE_FILE)
    return route_osrm()


# ---------------------------------------------------------------- DEM
class TerrariumDem:
    """Mapzen/AWS Terrarium tiles: height = R*256 + G + B/256 - 32768"""

    URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/%d/%d/%d.png"

    def __init__(self, lon0, lat0, lon1, lat1, zoom, cache):
        from PIL import Image
        import io
        self.z = zoom
        n = 2 ** zoom

        def tile(lon, lat):
            return ((lon + 180.0) / 360.0 * n,
                    (1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n)

        xa, ya = tile(lon0, lat1)
        xb, yb = tile(lon1, lat0)
        self.tx0, self.tx1 = int(math.floor(xa)), int(math.floor(xb))
        self.ty0, self.ty1 = int(math.floor(ya)), int(math.floor(yb))
        W = (self.tx1 - self.tx0 + 1) * 256
        H = (self.ty1 - self.ty0 + 1) * 256
        self.h = np.zeros((H, W), np.float32)
        os.makedirs(cache, exist_ok=True)
        total = (self.tx1 - self.tx0 + 1) * (self.ty1 - self.ty0 + 1)
        log("DEM: %d tiles at zoom %d" % (total, zoom))
        for ty in range(self.ty0, self.ty1 + 1):
            for tx in range(self.tx0, self.tx1 + 1):
                fn = os.path.join(cache, "terrarium_%d_%d_%d.png" % (zoom, tx, ty))
                if os.path.exists(fn):
                    with open(fn, "rb") as f:
                        raw = f.read()
                else:
                    raw = http_get(self.URL % (zoom, tx, ty), binary=True)
                    with open(fn, "wb") as f:
                        f.write(raw)
                a = np.asarray(Image.open(io.BytesIO(raw)).convert("RGB"), dtype=np.float32)
                hh = a[..., 0] * 256.0 + a[..., 1] + a[..., 2] / 256.0 - 32768.0
                y0 = (ty - self.ty0) * 256
                x0 = (tx - self.tx0) * 256
                self.h[y0:y0 + 256, x0:x0 + 256] = hh

    def sample(self, lon, lat):
        n = (2 ** self.z) * 256.0
        px = (lon + 180.0) / 360.0 * n - self.tx0 * 256 - 0.5
        py = (1.0 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) / 2.0 * n - self.ty0 * 256 - 0.5
        H, W = self.h.shape
        px = np.clip(px, 0, W - 1.001)
        py = np.clip(py, 0, H - 1.001)
        ix = np.floor(px).astype(np.int64)
        iy = np.floor(py).astype(np.int64)
        fx = px - ix
        fy = py - iy
        h = self.h
        return ((h[iy, ix] * (1 - fx) + h[iy, ix + 1] * fx) * (1 - fy) +
                (h[iy + 1, ix] * (1 - fx) + h[iy + 1, ix + 1] * fx) * fy)


class LidarDtm:
    """Bare-earth LiDAR terrain model on a regular grid (trackcfg "dem_lidar": a GeoTIFF + .tfw world file and its
    EPSG code), e.g. the Lechner Knowledge Center 25 m DTM of Veszprem county (EOV, CC BY 4.0). Unlike the radar
    models (SRTM / Terrarium, GLO-30) it has no tree or building tops in it (Ajka 7339 km 9: Terrarium +10 m over a
    wood). Cells <= 0 (outside the county) and points off the grid fall back to the given DEM; the two are blended
    over `edge` metres so no step shows at the county line. Same level as Terrarium in the open (+0.02 m)."""

    def __init__(self, tif, epsg, fallback, edge=150.0):
        from PIL import Image
        from pyproj import Transformer
        Image.MAX_IMAGE_PIXELS = None
        self.a = np.asarray(Image.open(tif), np.float32)
        t = [float(v) for v in open(os.path.splitext(tif)[0] + ".tfw").read().split()]
        self.dx, self.dy, self.x0, self.y0 = t[0], t[3], t[4], t[5]
        self.tr = Transformer.from_crs(4326, int(epsg), always_xy=True)
        self.fb = fallback
        self.edge = edge
        ok = self.a > 0
        # weight 1 well inside the data, 0 at its edge (box-blurred mask, separable)
        k = max(1, int(round(edge / abs(self.dx))))
        w = ok.astype(np.float32)
        for ax in (0, 1):
            c = np.cumsum(np.pad(w, [(k + 1, k) if i == ax else (0, 0) for i in range(2)], mode="constant"), axis=ax)
            w = (np.take(c, range(2 * k + 1, c.shape[ax]), axis=ax) -
                 np.take(c, range(0, c.shape[ax] - 2 * k - 1), axis=ax)) / (2 * k + 1)
        self.w = np.where(ok, np.clip((w - 0.5) * 2.0, 0, 1), 0).astype(np.float32)
        log("DEM: LiDAR DTM %s %dx%d cells, %.0f m grid, %.1f%% with data; fallback Terrarium" % (
            os.path.basename(tif), self.a.shape[1], self.a.shape[0], self.dx, 100 * ok.mean()))

    def _bilin(self, g, c, r):
        H, W = g.shape
        c = np.clip(c, 0, W - 1.001); r = np.clip(r, 0, H - 1.001)
        ic, ir = np.floor(c).astype(np.int64), np.floor(r).astype(np.int64)
        fc, fr = c - ic, r - ir
        return ((g[ir, ic] * (1 - fc) + g[ir, ic + 1] * fc) * (1 - fr) +
                (g[ir + 1, ic] * (1 - fc) + g[ir + 1, ic + 1] * fc) * fr)

    def sample(self, lon, lat):
        lon, lat = np.asarray(lon, float), np.asarray(lat, float)
        E, N = self.tr.transform(lon, lat)
        c = (np.asarray(E) - self.x0) / self.dx
        r = (np.asarray(N) - self.y0) / self.dy
        H, W = self.a.shape
        inside = (c >= 0) & (c <= W - 1) & (r >= 0) & (r <= H - 1)
        w = np.where(inside, self._bilin(self.w, c, r), 0.0)
        z = self._bilin(self.a, c, r)
        out = np.asarray(self.fb.sample(lon, lat), float)
        return np.where(w > 0, w * z + (1 - w) * out, out) if np.ndim(out) else (
            float(w * z + (1 - w) * out) if w > 0 else float(out))


def clip_to_seam(records, seam, to_m, ox, oy, log=print):
    """merged map: where two regions meet (trackcfg "seam": lon, lat_from, lat_to, keep "west" / "east") each keeps
    only its own side of the north-south line x = X(lon, mid lat) inside the lat band, by face centroid; both
    regions compute X from the same numbers round the same world origin, so their pieces meet on one line.
    Outside the band nothing is cut (the Bakony loop runs west of Herend's meridian further north)."""
    lon, la0, la1 = float(seam["lon"]), float(seam["lat_from"]), float(seam["lat_to"])
    X0 = float(to_m.transform(lon, (la0 + la1) / 2)[0]) - ox
    Y0, Y1 = float(to_m.transform(lon, la0)[1]) - oy, float(to_m.transform(lon, la1)[1]) - oy
    west = seam.get("keep", "west") == "west"
    out, n_cut, n_drop = [], 0, 0
    for r in records:
        V, F = r["V"], r["F"]
        if len(F) == 0 or str(r.get("name", "")).startswith("TERRAIN_FAR"):     # (the hills on the horizon: one region has them)
            out.append(r)
            continue
        C = V[F].mean(axis=1)
        band = (C[:, 1] >= Y0) & (C[:, 1] <= Y1)
        other = band & ((C[:, 0] > X0) if west else (C[:, 0] < X0))
        if not other.any():
            out.append(r)
            continue
        if other.all():
            n_drop += 1
            continue
        keep = ~other
        F2 = F[keep]
        used, inv = np.unique(F2, return_inverse=True)
        r2 = dict(r, V=V[used], F=inv.reshape(F2.shape), UV=r["UV"][used])
        if r.get("face_mat") is not None:
            r2["face_mat"] = np.asarray(r["face_mat"])[keep]
        out.append(r2)
        n_cut += 1
    log("seam at lon %.4f (x %.1f, y %.0f..%.0f), keeping the %s side: %d meshes cut, %d dropped" % (
        lon, X0, Y0, Y1, "west" if west else "east", n_cut, n_drop))
    return out


FP_CELL = 10.0     # m: grid of the terrain footprint


def save_footprint(path, P, log=print):
    """the cells (FP_CELL m) this region's terrain covers: its vertices binned, holes of up to 3 cells closed"""
    x0, y0 = np.floor(P.min(0) / FP_CELL) * FP_CELL - 5 * FP_CELL
    ij = ((P - (x0, y0)) // FP_CELL).astype(np.int64)
    W, H = int(ij[:, 0].max()) + 6, int(ij[:, 1].max()) + 6
    m = np.zeros((H, W), bool)
    m[ij[:, 1], ij[:, 0]] = True

    def grow(m, k, val):
        for _ in range(k):
            p = np.pad(m, 1, constant_values=not val)
            if val:
                m = p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
            else:
                m = p[1:-1, 1:-1] & p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
        return m
    m = grow(grow(m, 3, True), 3, False)            # closing: the far terrain's 25 m grid leaves empty cells
    np.savez_compressed(path, mask=m, x0=x0, y0=y0, cell=FP_CELL)
    log("footprint: %d cells of %.0f m (%.1f km2) -> %s" % (int(m.sum()), FP_CELL, m.sum() * FP_CELL ** 2 / 1e6, path))


def clip_to_footprint(records, path, inset, log=print):
    """merged map: drop this region's faces (by centroid) that lie on another region's terrain (its saved footprint,
    shrunk by `inset` cells so the two overlap a little rather than leave a gap). Same world origin, same frame."""
    if not os.path.exists(path):
        log("footprint %s missing: nothing deferred" % path)
        return records
    z = np.load(path)
    m, x0, y0, c = z["mask"], float(z["x0"]), float(z["y0"]), float(z["cell"])
    for _ in range(inset):
        p = np.pad(m, 1, constant_values=False)
        m = p[1:-1, 1:-1] & p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
    H, W = m.shape
    out, n_cut, n_drop = [], 0, 0
    for r in records:
        V, F = r["V"], r["F"]
        if len(F) == 0:
            out.append(r)
            continue
        C = V[F].mean(axis=1)
        i = ((C[:, 0] - x0) // c).astype(np.int64)
        j = ((C[:, 1] - y0) // c).astype(np.int64)
        ok = (i >= 0) & (i < W) & (j >= 0) & (j < H)
        other = np.zeros(len(F), bool)
        other[ok] = m[j[ok], i[ok]]
        if not other.any():
            out.append(r)
            continue
        if other.all():
            n_drop += 1
            continue
        keep = ~other
        F2 = F[keep]
        used, inv = np.unique(F2, return_inverse=True)
        r2 = dict(r, V=V[used], F=inv.reshape(F2.shape), UV=r["UV"][used])
        if r.get("face_mat") is not None:
            r2["face_mat"] = np.asarray(r["face_mat"])[keep]
        out.append(r2)
        n_cut += 1
    log("deferred to %s: %d meshes cut, %d dropped" % (os.path.basename(os.path.dirname(path)), n_cut, n_drop))
    return out


def real_dem_provider(lon0, lat0, lon1, lat1):
    terr = TerrariumDem(lon0, lat0, lon1, lat1, DEM_ZOOM, os.path.join(CACHE_DIR, "dem"))
    li = TC.T.get("dem_lidar")
    if li and os.path.exists(os.path.join(CACHE_DIR, li[0])):
        try:
            return LidarDtm(os.path.join(CACHE_DIR, li[0]), li[1], terr)
        except Exception as e:  # noqa
            log("LiDAR DTM skipped:", e)
    return terr


# ---------------------------------------------------------------- forest (OSM via Overpass)
OVERPASS = ["https://overpass-api.de/api/interpreter",
            "https://overpass.kumi.systems/api/interpreter"]


def _assemble_rings(segs):
    """join way fragments (lists of (lon, lat)) into closed rings"""
    segs = [list(s) for s in segs if len(s) >= 2]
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
            nxt = None
            for j in ends.get(ring[-1], []):
                if not used[j]:
                    nxt = j
                    break
            if nxt is None:
                break
            used[nxt] = True
            s = segs[nxt]
            ring += (s[1:] if s[0] == ring[-1] else s[::-1][1:])
        if len(ring) >= 4 and ring[0] == ring[-1]:
            rings.append(ring)
    return rings


def real_forest_provider(lon0, lat0, lon1, lat1):
    """-> list of ('outer'|'inner', Nx2 array of lon/lat) for forest / wood polygons in the bbox"""
    path = os.path.join(CACHE_DIR, "forest.json")
    cached = load_json(path)
    if cached and cached["bbox"][0] <= lon0 + 0.008 and cached["bbox"][1] <= lat0 + 0.008 and \
            cached["bbox"][2] >= lon1 - 0.008 and cached["bbox"][3] >= lat1 - 0.008:
        data = cached["data"]
    else:
        bb = "%.5f,%.5f,%.5f,%.5f" % (lat0, lon0, lat1, lon1)
        q = ('[out:json][timeout:180];(way["landuse"="forest"](%s);way["natural"="wood"](%s);'
             'relation["landuse"="forest"](%s);relation["natural"="wood"](%s););out geom;' % (bb, bb, bb, bb))
        data, err = None, None
        for ep in OVERPASS:
            try:
                data = json.loads(http_get(ep + "?" + urllib.parse.urlencode({"data": q}), timeout=200))
                break
            except Exception as e:  # noqa
                err = e
        if data is None:
            raise RuntimeError("Overpass failed: %s" % err)
        save_json(path, {"bbox": [lon0, lat0, lon1, lat1], "data": data})
        log("forest: downloaded %d OSM elements" % len(data.get("elements", [])))
    out = []
    for el in data.get("elements", []):
        if el["type"] == "way" and el.get("geometry"):
            g = [(p["lon"], p["lat"]) for p in el["geometry"]]
            if len(g) >= 4 and g[0] == g[-1]:
                out.append(("outer", np.array(g)))
        elif el["type"] == "relation":
            for role in ("outer", "inner"):
                segs = [[(p["lon"], p["lat"]) for p in mb["geometry"]]
                        for mb in el.get("members", [])
                        if mb["type"] == "way" and mb.get("role") == role and mb.get("geometry")]
                for r in _assemble_rings(segs):
                    out.append((role, np.array(r)))
    return out


def rasterize_forest(rings, to_m, ox, oy, x0, y0, x1, y1, res):
    """boolean mask (rows = y, cols = x) over [x0,x1]x[y0,y1] local metres"""
    from PIL import Image, ImageDraw
    Wd = int(math.ceil((x1 - x0) / res)) + 1
    Hd = int(math.ceil((y1 - y0) / res)) + 1
    img = Image.new("L", (Wd, Hd), 0)
    dr = ImageDraw.Draw(img)
    for role in ("outer", "inner"):
        for r, ring in rings:
            if r != role:
                continue
            X, Y = to_m.transform(ring[:, 0], ring[:, 1])
            px = (np.asarray(X) - ox - x0) / res
            py = (np.asarray(Y) - oy - y0) / res
            if px.max() < 0 or py.max() < 0 or px.min() > Wd or py.min() > Hd:
                continue
            dr.polygon(list(zip(px.tolist(), py.tolist())), fill=255 if role == "outer" else 0)
    return np.asarray(img) > 0


# ---------------------------------------------------------------- geometry helpers
def smoothstep(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def flat_zone_planes(dem_at, zones, log=print):
    """trackcfg "flat_zones": (lat, lon, R, blend) districts that are flat in Street View, where the 30 m radar data
    has humps of 1-2 m (its blocks of flats and tree crowns count as ground; Ajka centre round the lights of Fo ut /
    Petofi u.). One plane per zone, fitted to the ground under the humps: samples every 15 m within R, those the
    data puts more than 0.8 m above the fit (roofs, crowns) left out. -> [(x, y, R, blend, a, b, c)] (local)"""
    out = []
    for fx, fy, R, B in zones or ():
        fx, fy, R, B = float(fx), float(fy), float(R), float(B)
        gx, gy = np.meshgrid(np.arange(-R, R + 1.0, 15.0), np.arange(-R, R + 1.0, 15.0))
        g = np.c_[gx.ravel(), gy.ravel()]
        g = g[np.hypot(g[:, 0], g[:, 1]) <= R]
        zg = np.asarray(dem_at(g[:, 0] + fx, g[:, 1] + fy), float)
        A = np.c_[g, np.ones(len(g))]
        ok = np.isfinite(zg)
        keep = ok.copy()
        for _ in range(5):
            coef = np.linalg.lstsq(A[keep], zg[keep], rcond=None)[0]
            res = zg - A @ coef
            keep = ok & (res < 0.8)
        out.append((fx, fy, R, B, float(coef[0]), float(coef[1]), float(coef[2])))
        log("flat zone (%.0f, %.0f) %.0f m (+%.0f m blend): the elevation data stood %.1f..%.1f m off a plane of "
            "%.2f %% grade there (%d of %d samples under the roofs/crowns kept); flattened to it" % (
                fx, fy, R, B, float(res[ok].min()), float(res[ok].max()), 100 * math.hypot(coef[0], coef[1]),
                int(keep.sum()), int(ok.sum())))
    return out


def dem_patch_grids(dem_at, patches, to_m, ox, oy, log=print, cell=5.0):
    """trackcfg "dem_patches": places where the 30 m Terrarium data (SRTM, 2000) misses a landform that the
    Copernicus GLO-30 surface model (TanDEM-X, 2011-15, cache_ajka/glo30/N47E017.tif) shows - the Jokai mine's
    spoil heaps (Terrarium 4-8 m, GLO-30 20-35 m high, the driver: "brutally steep"). Inside the OSM outline (plus
    `blend` m) the height becomes GLO-30's, levelled to Terrarium on a ring around it, so the edges meet.
    -> [(x0, y0, cell, delta (H, W))] local, added to the elevation data"""
    from PIL import Image as _Im
    out = []
    if not patches:
        return out
    tif = os.path.join(CACHE_DIR, "glo30", "N47E017.tif")
    if not os.path.exists(tif):
        log("dem patches: no GLO-30 tile (%s), skipped" % tif)
        return out
    G = np.asarray(_Im.open(tif), np.float32)
    to_ll_ = __import__("pyproj").Transformer.from_crs(TC.CRS, 4326, always_xy=True)

    def glo(px, py):
        lo, la = to_ll_.transform(px + ox, py + oy)
        fx, fy = (np.asarray(lo) - 17.0) * 3600 - 0.5, (48.0 - np.asarray(la)) * 3600 - 0.5
        i0, j0 = np.floor(fx).astype(np.int64), np.floor(fy).astype(np.int64)
        u, v = fx - i0, fy - j0
        return (G[j0, i0] * (1 - u) * (1 - v) + G[j0, i0 + 1] * u * (1 - v) + G[j0 + 1, i0] * (1 - u) * v +
                G[j0 + 1, i0 + 1] * u * v)
    els = {}
    for fn in ("osm_area.json", "town_osm.json"):
        for e in (load_json(os.path.join(CACHE_DIR, fn)) or {}).get("elements", []):
            els[(e.get("type"), e.get("id"))] = e
    import matplotlib.path as _mp
    for pt in patches:
        e = els.get(("way", int(pt["osm"])))
        g = [p for p in ((e or {}).get("geometry") or []) if p]
        if len(g) < 4:
            log("dem patch %s: outline not in the data" % pt.get("osm"))
            continue
        a_, b_ = to_m.transform([p["lon"] for p in g], [p["lat"] for p in g])
        P = np.c_[np.asarray(a_) - ox, np.asarray(b_) - oy]
        bl = float(pt.get("blend", 40.0))
        x0, y0 = P.min(0) - bl - 100.0
        x1, y1 = P.max(0) + bl + 100.0
        xs, ys = np.arange(x0, x1 + cell, cell), np.arange(y0, y1 + cell, cell)
        GX, GY = np.meshgrid(xs, ys)
        Q = np.c_[GX.ravel(), GY.ravel()]
        ins = _mp.Path(P).contains_points(Q).reshape(GX.shape)
        dist = np.full(GX.shape, 1e9)
        for k in range(len(P) - 1):
            p0, p1 = P[k], P[k + 1]
            dd = p1 - p0
            t = np.clip(((GX - p0[0]) * dd[0] + (GY - p0[1]) * dd[1]) / max(float(dd @ dd), 1e-9), 0, 1)
            dist = np.minimum(dist, np.hypot(GX - p0[0] - t * dd[0], GY - p0[1] - t * dd[1]))
        T_ = np.asarray(dem_at(GX.ravel(), GY.ravel()), float).reshape(GX.shape)
        G_ = glo(GX.ravel(), GY.ravel()).reshape(GX.shape).astype(float)
        ring = (~ins) & (dist > bl) & (dist < bl + 80.0)
        bias = float(np.median((G_ - T_)[ring]))
        w = np.where(ins, 1.0, 1.0 - smoothstep(dist / bl))
        delta = (G_ - bias - T_) * w
        sc = float(pt.get("scale", 1.0))              # relief above the hillside, scaled (1 = as GLO-30 has it)
        if sc != 1.0:
            # the hillside under the heap: a plane through the ring around it; the heap's height over it scaled
            A_ = np.c_[GX[ring], GY[ring], np.ones(int(ring.sum()))]
            cf = np.linalg.lstsq(A_, T_[ring], rcond=None)[0]
            base = cf[0] * GX + cf[1] * GY + cf[2]
            over_ = np.maximum(T_ + delta - base, 0.0)
            delta = delta + over_ * (sc - 1.0) * w
        out.append((float(x0), float(y0), cell, delta.astype(np.float32)))
        top = T_ + delta
        log("dem patch %s: GLO-30 over the outline (bias %.1f m): top %.1f m (Terrarium had %.1f), %.1f m over the "
            "ring around it, steepest %.0f %%" % (pt["osm"], bias, float(top[ins].max()), float(T_[ins].max()),
                                                 float(top[ins].max() - np.median(T_[ring])),
                                                 100 * float(np.nanmax(np.hypot(*np.gradient(np.where(ins, top, np.nan), cell))))))
    return out


def dem_patch_z(px, py, z, grids):
    for x0, y0, cell, D in grids:
        H, W = D.shape
        fx, fy = (px - x0) / cell, (py - y0) / cell
        m = (fx >= 0) & (fy >= 0) & (fx < W - 1) & (fy < H - 1)
        if not m.any():
            continue
        i0, j0 = np.floor(fx[m]).astype(np.int64), np.floor(fy[m]).astype(np.int64)
        u, v = fx[m] - i0, fy[m] - j0
        z = np.array(z, float, copy=True)
        z[m] += (D[j0, i0] * (1 - u) * (1 - v) + D[j0, i0 + 1] * u * (1 - v) + D[j0 + 1, i0] * (1 - u) * v +
                 D[j0 + 1, i0 + 1] * u * v)
    return z


def flatten_z(px, py, z, planes):
    """heights inside the flat zones replaced by their plane (smoothly over the blend ring)"""
    for fx, fy, R, B, a, b, c in planes:
        w = 1.0 - smoothstep((np.hypot(px - fx, py - fy) - R) / B)
        z = z * (1.0 - w) + (a * (px - fx) + b * (py - fy) + c) * w
    return z


def gauss_closed(a, sigma_samples):
    if sigma_samples < 0.3:
        return a.copy()
    r = int(math.ceil(3 * sigma_samples))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma_samples) ** 2)
    k /= k.sum()
    reps = int(math.ceil(r / len(a))) + 1
    ext = np.concatenate([a] * (2 * reps + 1))
    out = np.convolve(ext, k, mode="same")
    return out[reps * len(a):(reps + 1) * len(a)]


def resample_closed(x, y, step):
    keep = np.r_[True, np.hypot(np.diff(x), np.diff(y)) > 1e-6]
    x, y = x[keep], y[keep]
    if math.hypot(x[0] - x[-1], y[0] - y[-1]) < 1.0:  # drop the duplicated closing point
        x, y = x[:-1], y[:-1]
    xc = np.r_[x, x[0]]
    yc = np.r_[y, y[0]]
    cum = np.r_[0.0, np.cumsum(np.hypot(np.diff(xc), np.diff(yc)))]
    L = cum[-1]
    n = max(16, int(round(L / step)))
    s = np.linspace(0.0, L, n, endpoint=False)
    return np.interp(s, cum, xc), np.interp(s, cum, yc), L


def prune_spurs(x, y, step, tol=7.0, min_len=20.0, max_len=700.0):
    """Remove out-and-back excursions (OSRM driving into a village point and back out).
    x, y: closed loop sampled every `step` m. Returns pruned arrays and a list of removed lengths."""
    P = np.c_[x, y]
    removed = []
    minm, maxm = int(min_len / step), int(max_len / step)
    k = max(2, int(20.0 / step))
    for _ in range(200):
        n = len(P)
        a = P - np.roll(P, k, axis=0)
        b = np.roll(P, -k, axis=0) - P
        cosang = (a * b).sum(1) / (np.hypot(*a.T) * np.hypot(*b.T) + 1e-9)
        cand = np.where(cosang < -0.8)[0]
        done = True
        for J in cand:
            m = 0
            while m < maxm and np.hypot(*(P[(J - m - 1) % n] - P[(J + m + 1) % n])) < tol:
                m += 1
            if m >= minm:
                P = np.roll(P, n // 2 - J, axis=0)       # tip now at n//2
                c = n // 2
                P = np.concatenate([P[:c - m + 1], P[c + m + 1:]])
                removed.append(2 * m * step)
                done = False
                break
        if done:
            break
    return P[:, 0], P[:, 1], removed


def radii(x, y):
    ds = np.hypot(np.roll(x, -1) - x, np.roll(y, -1) - y)
    tx, ty, _, _ = frame(x, y)
    dth = np.abs(np.arctan2(np.roll(tx, -1) * ty - np.roll(ty, -1) * tx,
                            np.roll(tx, -1) * tx + np.roll(ty, -1) * ty))
    return ds / np.maximum(dth, 1e-9), ds


def snap_roundabouts(x, y, step, ox, oy, to_m):
    """the loop road runs round a roundabout on the ring's centre line (OSM circle), not on the smoothed short cut:
    smoothing and relax_tight pulled it 2 m inside the ring (Ajka, Petofi S. u.: the loop's asphalt ate into the
    island, the outer 2 m of the ring were grass). Samples on the ring are put on the circle; the shift fades out
    along the approaches. -> x, y, [(centre, R, bool mask of the samples on the ring)]"""
    import town_extras as _TE
    els = {}
    for fn in ("loop_osm.json", "osm_area.json"):
        for e in (load_json(os.path.join(CACHE_DIR, fn)) or {}).get("elements", []):
            els[(e["type"], e["id"])] = e

    def to_local(lo, la):
        X_, Y_ = to_m.transform(lo, la)
        return np.asarray(X_) - ox, np.asarray(Y_) - oy

    def nearest(px, py):
        d_ = np.hypot(x - px, y - py)
        i_ = int(np.argmin(d_))
        return i_, float(d_[i_])
    out = []
    for rb in _TE.find_roundabouts(list(els.values()), to_local, nearest):
        if rb.get("odd"):
            continue
        c, R = rb["c"], rb["R"]
        d = np.hypot(x - c[0], y - c[1])
        near_ = d < R + 2.0
        if near_.sum() < 8:                  # (14 left out two rings of Papa that the loop only touches: it cut across the island)
            continue
        # the run of samples round the ring (the loop passes each roundabout once); its core goes onto the circle at
        # evenly spaced angles, five samples (10 m) at each end stay free for the ease-in (a radial projection of the
        # entry samples bunched them into a 0.9 m kink)
        idx_ = np.nonzero(near_)[0]
        if idx_[-1] - idx_[0] + 1 != len(idx_):                 # wraps over the start of the loop
            idx_ = np.r_[idx_[idx_ > len(x) // 2], idx_[idx_ <= len(x) // 2]]
        k_ = min(5, max(1, len(idx_) // 4))
        core_ = idx_[k_:-k_]
        th = np.unwrap(np.arctan2(y[core_] - c[1], x[core_] - c[0]))
        th = np.linspace(th[0], th[-1], len(core_))
        arc = np.zeros(len(x), bool)
        arc[core_] = True
        tx_, ty_ = np.zeros(len(x)), np.zeros(len(x))
        tx_[core_], ty_[core_] = c[0] + R * np.cos(th), c[1] + R * np.sin(th)
        ax_, ay_ = np.where(arc, tx_ - x, 0.0), np.where(arc, ty_ - y, 0.0)
        dx, dy = ax_.copy(), ay_.copy()
        for _ in range(5):                                   # spread into the approaches, exact on the ring
            dx = np.where(arc, ax_, gauss_closed(dx, 4.0 / step))
            dy = np.where(arc, ay_, gauss_closed(dy, 4.0 / step))
        moved = float(np.hypot(ax_, ay_)[arc].max())
        x, y = x + dx, y + dy
        out.append((c, R, arc))
        log("roundabout on the loop at (%.0f, %.0f), R %.1f m: %d samples put on the ring (moved up to %.1f m)" % (
            c[0], c[1], R, int(arc.sum()), moved))
    return x, y, out


def snap_corners(x, y, corners, reach=32.0, log=print):
    """the loop turns through these town junctions on the corner (straight legs into the junction, a fillet of radius
    r), not cutting across the corner where the side street and a slip lane are (Ajka: Petofi u. -> Fo ut passed 7 m
    inside the junction's corner, the crossroads lost its shape). corners: [(x, y, r)] local"""
    N = len(x)
    x, y = x.copy(), y.copy()
    for cx_, cy_, rf in corners:
        d = np.hypot(x - cx_, y - cy_)
        i = int(np.argmin(d))
        if d[i] > 25.0:
            continue
        a = i
        while np.hypot(x[a % N] - cx_, y[a % N] - cy_) < reach and i - a < N // 4:
            a -= 1
        b = i
        while np.hypot(x[b % N] - cx_, y[b % N] - cy_) < reach and b - i < N // 4:
            b += 1
        C = np.array([cx_, cy_])
        A = np.array([x[a % N], y[a % N]])
        Bq = np.array([x[b % N], y[b % N]])
        u1, u2 = (A - C) / np.linalg.norm(A - C), (Bq - C) / np.linalg.norm(Bq - C)
        phi = math.acos(float(np.clip(u1 @ u2, -1, 1)))                 # the angle between the two legs
        if phi > math.radians(170):
            continue
        t = rf / math.tan(phi / 2)
        T1, T2 = C + u1 * t, C + u2 * t
        bis = (u1 + u2) / np.linalg.norm(u1 + u2)
        O = C + bis * rf / math.sin(phi / 2)                            # the fillet's centre
        a1, a2 = math.atan2(*(T1 - O)[::-1]), math.atan2(*(T2 - O)[::-1])
        da = (a2 - a1 + math.pi) % (2 * math.pi) - math.pi
        arc = [O + rf * np.array([math.cos(a1 + da * k / 12), math.sin(a1 + da * k / 12)]) for k in range(13)]
        path = np.vstack([A, T1] + arc[1:-1] + [T2, Bq])
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(path, axis=0).T))]
        n = b - a
        s_new = np.linspace(0, L[-1], n + 1)
        for k in range(n + 1):
            j = (a + k) % N
            x[j] = np.interp(s_new[k], L, path[:, 0])
            y[j] = np.interp(s_new[k], L, path[:, 1])
        log("loop: corner at (%.0f, %.0f) taken through the junction (radius %.1f m, it passed %.1f m inside)" % (
            cx_, cy_, rf, d[i]))
    return x, y


def relax_tight(x, y, rmin, step, iters=60, frozen=None):
    """Locally round off bends tighter than rmin (junction corners, noisy OSM hairpins). frozen: samples that stay
    (a roundabout's ring)"""
    n = len(x)
    fixed = 0
    for _ in range(iters):
        r, _ = radii(x, y)
        bad = np.where(r < rmin)[0]
        if not len(bad):
            break
        # full within 8 m of a tight bend, fading out to 20 m (a hard-edged window left an S-kink of 10-30 degrees at
        # its rim: the road's edge jogged sideways in front of roundabouts)
        wt = np.zeros(n)
        kf = int(20 / step)
        for off in range(-kf, kf + 1):
            f_ = min(max((20.0 - abs(off) * step) / 12.0, 0.0), 1.0)
            wt[(bad + off) % n] = np.maximum(wt[(bad + off) % n], f_ * f_ * (3 - 2 * f_))
        if frozen is not None:
            wt[frozen] = 0.0
            if not (wt > 0.5).any():
                break
        xs, ys = gauss_closed(x, 3.0 / step * 2), gauss_closed(y, 3.0 / step * 2)
        x = x + wt * (xs - x)
        y = y + wt * (ys - y)
        fixed += 1
    return x, y, fixed


def _banded_ldl_solve(A0, A1, A2, b):
    """solve A z = b for symmetric pentadiagonal A (A[i,i]=A0[i], A[i+1,i]=A1[i], A[i+2,i]=A2[i]); banded LDL^T"""
    m = len(b)
    D = np.zeros(m)
    L1 = np.zeros(m)
    L2 = np.zeros(m)
    for i in range(m):
        d = A0[i]
        if i >= 1:
            d -= L1[i] * L1[i] * D[i - 1]
        if i >= 2:
            d -= L2[i] * L2[i] * D[i - 2]
        D[i] = d
        if i + 1 < m:
            v = A1[i]
            if i >= 1:
                v -= L2[i + 1] * D[i - 1] * L1[i]
            L1[i + 1] = v / d
        if i + 2 < m:
            L2[i + 2] = A2[i] / d
    z = np.array(b, float)
    for i in range(m):
        if i >= 1:
            z[i] -= L1[i] * z[i - 1]
        if i >= 2:
            z[i] -= L2[i] * z[i - 2]
    z /= D
    for i in range(m - 1, -1, -1):
        if i + 1 < m:
            z[i] -= L1[i + 1] * z[i + 1]
        if i + 2 < m:
            z[i] -= L2[i + 2] * z[i + 2]
    return z


def l1_trend_closed(z, s_arc, total_len, lam, grid_m=10.0, pre_sigma_m=20.0, iters=25, pad_m=400.0, weights=None,
                    lam_at=None):
    """Piecewise-linear 'road-like' height profile for a closed loop.
    Minimises sum (f - z)^2 + lam * sum |second difference of f| (L1 trend filtering, solved by iteratively
    reweighted least squares) on a 10 m grid, so noise humps are removed while real grade changes survive.
    z are heights at arc positions s_arc of a loop of length total_len; returns the filtered heights there."""
    n10 = int(total_len / grid_m)
    s10 = np.linspace(0.0, total_len, n10, endpoint=False)
    y = np.interp(s10, np.r_[s_arc, total_len], np.r_[z, z[0]])
    y = gauss_closed(y, pre_sigma_m / (total_len / n10))
    npad = int(pad_m / grid_m)
    yp = np.r_[y[-npad:], y, y[:npad]]               # wrap-around padding keeps the loop seamless
    m = len(yp)
    # per-sample trust in the elevation data (weights, 0..1): low where the radar DEM measured tree tops
    if weights is not None:
        wv = np.interp(s10, np.r_[s_arc, total_len], np.r_[weights, weights[0]])
        wv = np.r_[wv[-npad:], wv, wv[:npad]]
    else:
        wv = np.ones(m)
    # smoothing strength along the road (lam_at: per-sample lambda, e.g. weaker where a real crest is confirmed)
    if lam_at is not None:
        lv = np.interp(s10, np.r_[s_arc, total_len], np.r_[lam_at, lam_at[0]])
        lv = np.r_[lv[-npad:], lv, lv[:npad]][1:-1]
    else:
        lv = lam
    f = yp.copy()
    for _ in range(iters):
        d2 = f[:-2] - 2 * f[1:-1] + f[2:]
        w = lv / np.maximum(np.abs(d2), 1e-3)
        A0 = wv.copy()
        A1 = np.zeros(m)
        A2 = np.zeros(m)
        A0[:-2] += w
        A0[1:-1] += 4 * w
        A0[2:] += w
        A1[:-2] += -2 * w
        A1[1:-1] += -2 * w
        A2[:-2] += w
        f = _banded_ldl_solve(A0, A1, A2, wv * yp)
    f = f[npad:-npad]
    return np.interp(s_arc, np.r_[s10, total_len], np.r_[f, f[0]])


def loop_self_bridges(x, y, zr, s_arc, length, hw, kd, loop_osm, to_m, ox, oy, log=print):
    """v101: where the loop crosses itself and one pass is an OSM bridge (Veszprem: under the 82 bridge by Burger King at
    km 10.66, over it at km 10.92 after the cloverleaf ramp). The bridge pass is lifted clear of the other (a smooth
    hump along it, the other pass keeps its height); its samples on the OSM bridge are a deck span (no ground of its
    own under it; bridges_auto.loop_decks draws the beams, rails, soffit, piers and abutments).
    -> [dict(span=sample indices, dz=(N,) lift, need, s_up, s_low, low=sample indices of the pass under it, at=(x, y))]"""
    import bridges_auto as BA_
    N = len(x)
    L = np.c_[x, y]
    br = []
    for e_ in (loop_osm or {}).get("elements", []):
        t_ = e_.get("tags", {})
        g_ = [q_ for q_ in (e_.get("geometry") or []) if q_]
        if e_.get("type") == "way" and t_.get("highway") and t_.get("bridge") not in (None, "no") and len(g_) >= 2:
            gx_, gy_ = to_m.transform([q_["lon"] for q_ in g_], [q_["lat"] for q_ in g_])
            br.append(np.c_[np.asarray(gx_) - ox, np.asarray(gy_) - oy])

    def bdist(P):
        P = np.atleast_2d(np.asarray(P, float))
        d = np.full(len(P), 1e9)
        for B in br:
            a, ab = B[:-1], np.diff(B, axis=0)
            for k in range(len(P)):
                if (np.abs(B - P[k]).min(0) > 80).any():
                    continue
                t = np.clip(((P[k] - a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-9), 0, 1)
                d[k] = min(d[k], float(np.hypot(*(a + ab * t[:, None] - P[k]).T).min()))
        return d

    def cdist(a, b):
        d = abs(a - b) % length
        return min(d, length - d)

    def at_s(q):
        q = np.asarray(q, float) % length
        return np.c_[np.interp(q, s_arc, x, period=length), np.interp(q, s_arc, y, period=length)]
    # candidates: samples with another part of the loop (60+ m of road away) within reach
    xs = []
    for i in range(N):
        for _, j, d in kd.find_range((x[i], y[i], 0.0), 6.0):
            if j > i and cdist(s_arc[i], s_arc[j]) > 60.0:
                ii = np.arange(i - 4, i + 5) % N
                jj = np.arange(j - 4, j + 5) % N
                for a_, t_, b_, u_ in BA_._segx(L[ii], L[jj]):
                    sa = s_arc[ii[a_]] + t_ * cdist(s_arc[ii[a_]], s_arc[ii[a_ + 1]])
                    sb = s_arc[jj[b_]] + u_ * cdist(s_arc[jj[b_]], s_arc[jj[b_ + 1]])
                    if not any(cdist(sa, q0) < 30.0 and cdist(sb, q1) < 30.0 for q0, q1, *_ in xs):
                        xs.append((sa % length, sb % length, ii[a_], jj[b_]))
    out = []
    for sa, sb, ia, ib in xs:
        p = at_s([sa])[0]
        dA = bdist(at_s([sa - 8, sa + 8])).min()
        dB = bdist(at_s([sb - 8, sb + 8])).min()
        v1, v2 = L[(ia + 1) % N] - L[ia], L[(ib + 1) % N] - L[ib]
        sn = abs(v1[0] * v2[1] - v1[1] * v2[0]) / max(np.hypot(*v1) * np.hypot(*v2), 1e-9)
        if min(dA, dB) > 4.0 or max(dA, dB) < 4.0 or sn < 0.3:
            log("loop crosses itself at (%.0f, %.0f), km %.3f / %.3f: %s, left as it is" % (
                p[0], p[1], sa / 1000, sb / 1000, "no OSM bridge on either pass" if min(dA, dB) > 4.0 else
                ("both passes on a bridge" if max(dA, dB) < 4.0 else "the same road twice")))
            continue
        (s_up, i_up), (s_low, i_low) = ((sa, ia), (sb, ib)) if dA < dB else ((sb, ib), (sa, ia))
        z_up, z_low = float(np.interp(s_up, s_arc, zr)), float(np.interp(s_low, s_arc, zr))
        need = z_low + BA_.CLEAR_ROAD + BA_.THICK + 0.1 - z_up
        gap = cdist(s_up, s_low)
        R = min(max(80.0, 1.6 * max(need, 0.0) / 0.045), gap - 40.0)
        dd = np.abs(s_arc - s_up)
        dd = np.minimum(dd, length - dd)
        tt = np.clip(1.0 - dd / max(R, 1.0), 0.0, 1.0)
        dz = max(need, 0.0) * tt * tt * (3 - 2 * tt)
        half = (hw + BA_.EDGE + 2.5) / max(sn, 0.3) + 1.0
        # the deck: as long as the OSM bridge along the loop (up to +-45 m), at least over the road under it
        near_ = np.nonzero(dd <= 45.0)[0]
        onb_ = near_[bdist(L[near_]) < 4.0]
        lo_, hi_ = -half, half
        if len(onb_):
            sg_ = np.array([((s_arc[k] - s_up + length / 2) % length) - length / 2 for k in onb_])
            lo_, hi_ = min(lo_, float(sg_.min())), max(hi_, float(sg_.max()))
        sg_all = ((s_arc - s_up + length / 2) % length) - length / 2
        span = np.nonzero((sg_all >= lo_) & (sg_all <= hi_))[0]
        dl = np.abs(s_arc - s_low)
        low = np.nonzero(np.minimum(dl, length - dl) <= 50.0)[0]
        out.append(dict(span=span, dz=dz, need=need, s_up=s_up, s_low=s_low, low=low, at=(float(p[0]), float(p[1]))))
        log("loop crosses itself at (%.0f, %.0f): km %.3f over km %.3f on a bridge - lifted %.1f m (over +-%.0f m) to "
            "%.2f m over the road under it, a %.0f m deck" % (p[0], p[1], s_up / 1000, s_low / 1000, max(need, 0.0), R,
                                                             BA_.CLEAR_ROAD + BA_.THICK + 0.1, hi_ - lo_))
        if 1.5 * max(need, 0.0) / max(R, 1.0) > 0.08:
            log("  WARNING: the ramp to it is steep (%.0f %%)" % (150 * need / R))
    return out


def limit_grade(z, ds, gmax, step, sigma_m=18.0, iters=600):
    """Spread climbs steeper than gmax over a longer distance. Only the stretches that break the limit (plus 60 m
    each side) are smoothed, over and over until none does, so the rest of the profile and the end heights
    are untouched. z, ds: closed loop of heights and sample distances."""
    z = z.copy()
    n = len(z)
    w = int(60.0 / step)
    for it in range(iters):
        g = np.abs(np.roll(z, -1) - z) / ds
        bad = np.where(g > gmax)[0]
        if not len(bad):
            return z, it
        mask = np.zeros(n, bool)
        for off in range(-w, w + 1):
            mask[(bad + off) % n] = True
        z = np.where(mask, gauss_closed(z, sigma_m / step), z)
    return z, iters


def frame(x, y):
    dx = np.roll(x, -1) - np.roll(x, 1)
    dy = np.roll(y, -1) - np.roll(y, 1)
    ln = np.hypot(dx, dy)
    tx, ty = dx / ln, dy / ln
    return tx, ty, -ty, tx  # tangent, left normal


def nearest_many(kd, pts):
    n = len(pts)
    idx = np.empty(n, np.int64)
    dist = np.empty(n, np.float64)
    find = kd.find
    for k in range(n):
        _, i, d = find((pts[k, 0], pts[k, 1], 0.0))
        idx[k] = i
        dist[k] = d
    return idx, dist


def runs(indices, N, gap=10):
    out = []
    for i in sorted(indices):
        if out and i - out[-1][1] <= gap:
            out[-1][1] = i
        else:
            out.append([i, i])
    return out


# ---------------------------------------------------------------- the build

def write_grass_fx(ac_dir, det_mats, with_landuse):
    """CSP Grass FX (Custom Shaders Patch): procedural 3D grass on the verges, lawns, meadows and alfalfa.
    Keys as documented at cup.acstuff.club/docs/csp/tracks/grass-fx. Without CSP the file is simply ignored."""
    grass = ["terrain_grass"] + (["terrain_meadow", "terrain_alfalfa"] if with_landuse else [])
    occl = ["road_asphalt", "road_asphalt_b", "road_asphalt_r", "road_shoulder"] + [m for m in ("det_asphalt", "det_street", "det_track", "det_streetm",
                                                                                "det_streetr", "det_street_old", "det_water", "det_gravel", "det_paver", "det_concrete", "det_kerb",
                                                                                "det_edge", "det_ballast", "det_ballast_old") if m in det_mats]
    mask = ("MASK_MAIN_THRESHOLD = -1\nMASK_RED_THRESHOLD = 0\nMASK_MIN_LUMINANCE = -1\nMASK_MAX_LUMINANCE = 1\n")
    txt = ("; Grass FX for Custom Shaders Patch - written by build_track.py\n"
           "[GRASS_FX]\n"
           "GRASS_MATERIALS = %s\n"
           "OCCLUDING_MATERIALS = %s\n"
           "ORIGINAL_GRASS_MATERIALS =\n"
           "%s"
           "SHAPE_SIZE = 1.25\nSHAPE_TIDY = 0.35\nSHAPE_CUT = 0.45\nSHAPE_WIDTH = 1.0\n" % (
               ", ".join(grass), ", ".join(occl), mask))
    if with_landuse:
        txt += ("\n; uncut summer meadow: tall, untidy\n[GRASS_FX_CONFIGURATION_A]\n%s"
                "SHAPE_SIZE = 2.6\nSHAPE_TIDY = 0.0\nSHAPE_CUT = 0.0\nSHAPE_WIDTH = 0.85\n"
                "\n; alfalfa: dense, medium height, even\n[GRASS_FX_CONFIGURATION_B]\n%s"
                "SHAPE_SIZE = 1.8\nSHAPE_TIDY = 0.6\nSHAPE_CUT = 0.2\nSHAPE_WIDTH = 1.2\n"
                "\n[GRASS_FX_ADJUSTMENT_MEADOW]\nMATERIALS = terrain_meadow\nMAP = A, 1\n"
                "\n[GRASS_FX_ADJUSTMENT_ALFALFA]\nMATERIALS = terrain_alfalfa\nMAP = B, 1\n" % (mask, mask))
    d = os.path.join(ac_dir, "extension")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "ext_config.ini"), "w", encoding="utf-8") as f:
        f.write(txt)
        if "det_water" in det_mats:
            f.write("\n; lakes and streams: CSP's water surface\n[INCLUDE: common/materials_track.ini]\n\n[Material_Water]\n"
                    "Materials = det_water\nType = LAKE\n")
        if NIGHT_LIGHTS:
            # street lamps and some house windows at night (syntax as in CSP's own track configs: LIGHT_SERIES by
            # material, one light per lamp head; NIGHT_SMOOTH comes from common/conditions.ini)
            f.write("\n[INCLUDE]\nINCLUDE = common/conditions.ini\n"
                    "\n[LIGHT_SERIES_0]\nACTIVE = 1\nDESCRIPTION = street lamps\nMATERIALS = det_lamp\n"
                    "OFFSET = 0, -0.15, 0\nDIRECTION = 0, -1, 0\nSPOT = 150\nSPOT_SHARPNESS = 0.3\nRANGE = 26\n"
                    "RANGE_GRADIENT_OFFSET = 0.3\nFADE_AT = 500\nFADE_SMOOTH = 60\nCLUSTER_THRESHOLD = 4\n"
                    "COLOR = 255, 190, 120, 0.035\nCOLOR_OFF = 0\nCONDITION = NIGHT_SMOOTH\n"
                    "\n[MATERIAL_ADJUSTMENT_0]\nACTIVE = 1\nDESCRIPTION = lamp heads glow\nMATERIALS = det_lamp\n"
                    "KEY_0 = ksEmissive\nVALUE_0 = 255, 200, 140, 0.05\nVALUE_0_OFF = 0, 0, 0\nCONDITION = NIGHT_SMOOTH\n"
                    "\n[MATERIAL_ADJUSTMENT_1]\nACTIVE = 1\nDESCRIPTION = lit house windows\nMATERIALS = det_window_lit, det_bldlit\n"
                    "KEY_0 = ksEmissive\nVALUE_0 = 255, 176, 96, 0.014\nVALUE_0_OFF = 0, 0, 0\nCONDITION = NIGHT_SMOOTH\n"
                    "\n[MATERIAL_ADJUSTMENT_2]\nACTIVE = 1\nDESCRIPTION = traffic signals: the red lamp\nMATERIALS = det_sig_red\n"
                    "KEY_0 = ksEmissive\nVALUE_0 = 255, 30, 20, 0.03\nVALUE_0_OFF = 255, 30, 20, 0.012\nCONDITION = NIGHT_SMOOTH\n"
                    "\n[MATERIAL_ADJUSTMENT_4]\nACTIVE = 1\nDESCRIPTION = traffic signals: the green lamp\nMATERIALS = det_sig_green\n"
                    "KEY_0 = ksEmissive\nVALUE_0 = 30, 255, 140, 0.03\nVALUE_0_OFF = 30, 255, 140, 0.012\nCONDITION = NIGHT_SMOOTH\n"
                    "\n[MATERIAL_ADJUSTMENT_3]\nACTIVE = 1\nDESCRIPTION = level crossings: the white lamp (the way is clear)\n"
                    "MATERIALS = det_xing_white\nKEY_0 = ksEmissive\nVALUE_0 = 255, 250, 235, 0.03\n"
                    "VALUE_0_OFF = 255, 250, 235, 0.012\nCONDITION = NIGHT_SMOOTH\n")
        if "det_beacon_red" in det_mats:
            # radio towers: the red obstruction lights flash day and night (CSP FLASHING condition, about once a second)
            f.write("\n[CONDITION_0]\nNAME = BEACON_FLASH\nINPUT = ONE\nFLASHING_FREQUENCY = 0.8\nFLASHING_SMOOTHNESS = 0.15\n"
                    "FLASHING_SKIP_OFF_STATE = 0\nFLASHING_NOISE_AMPLITUDE = 0\nFLASHING_MIN_VALUE = 0.0\nFLASHING_SYNCED = 1\n"
                    "\n[MATERIAL_ADJUSTMENT_9]\nACTIVE = 1\nDESCRIPTION = radio tower obstruction lights\n"
                    "MATERIALS = det_beacon_red\nKEY_0 = ksEmissive\nVALUE_0 = 255, 25, 10, 0.6\nVALUE_0_OFF = 0, 0, 0\n"
                    "CONDITION = BEACON_FLASH\n"
                    "\n[LIGHT_SERIES_9]\nACTIVE = 1\nDESCRIPTION = radio tower obstruction lights\nMATERIALS = det_beacon_red\n"
                    "OFFSET = 0, 0.4, 0\nRANGE = 60\nFADE_AT = 3000\nFADE_SMOOTH = 200\nCOLOR = 255, 20, 10, 0.4\n"
                    "COLOR_OFF = 0\nCONDITION = BEACON_FLASH\n")
    log("Grass FX config written (CSP): %s%s" % (", ".join(grass), " + night lights" if NIGHT_LIGHTS else ""))


def write_track_files(ac_dir, name, length_m, run):
    """Starter Assetto Corsa track folder: models.ini, data/surfaces.ini, data/lighting.ini, ui/ui_track.json.
    Formats mirror the files of an installed Kunos track. The .kn5, the AI line, map.png and the ui images still
    have to be made with KS Editor and the game (see README_NEXT_STEPS.txt)."""
    os.makedirs(os.path.join(ac_dir, "data"), exist_ok=True)
    os.makedirs(os.path.join(ac_dir, "ui"), exist_ok=True)
    with open(os.path.join(ac_dir, "models.ini"), "w", encoding="utf-8", newline="\r\n") as f:
        f.write("[MODEL_0]\nFILE=%s.kn5\nPOSITION=0,0,0\nROTATION=0,0,0\n" % name)

    def block(i, key, fric, damp, wav, pitch, ff, dirt, black, valid, sin_h, sin_l, pit, vib_g, vib_l):
        return ("[SURFACE_%d]\nKEY=%s\nFRICTION=%s\nDAMPING=%s\nWAV=%s\nWAV_PITCH=%s\nFF_EFFECT=%s\n"
                "DIRT_ADDITIVE=%s\nBLACK_FLAG_TIME=%s\nIS_VALID_TRACK=%s\nSIN_HEIGHT=%s\nSIN_LENGTH=%s\n"
                "IS_PITLANE=%s\nVIBRATION_GAIN=%s\nVIBRATION_LENGTH=%s\n\n"
                % (i, key, fric, damp, wav, pitch, ff, dirt, black, valid, sin_h, sin_l, pit, vib_g, vib_l))
    with open(os.path.join(ac_dir, "data", "surfaces.ini"), "w", encoding="utf-8", newline="\r\n") as f:
        # keys used by the collision meshes. ROAD / GRASS / WALL / SAND are not defined in Kunos tracks either
        # (the game seems to have built-ins for them); defining ROAD and GRASS here just makes the grip explicit.
        # WAV_PITCH=extended-0 on SURFACE_0 + [_SCRIPTING_PHYSICS]: Custom Shaders Patch's traffic cars (Traffic
        # mode, Traffic planner tool) need scripted physics on the track (csp-traffic-tool/readme.txt)
        f.write(block(0, "ROAD", 0.97, 0, "", "extended-0", "NULL", 0, 0, 1, 0, 0, 0, 0, 0))
        f.write(block(1, "GRASS", 0.6, 0, "grass.wav", 0, "NULL", 1, 5, 0, 0.03, 0.5, 0, 0.2, 0.6))
        f.write("[_SCRIPTING_PHYSICS]\nALLOW_TOOLS=1\n\n")
    with open(os.path.join(ac_dir, "data", "lighting.ini"), "w", encoding="utf-8", newline="\r\n") as f:
        f.write("[LIGHTING]\nSUN_PITCH_ANGLE=35\nSUN_HEADING_ANGLE=300\n")
    ui = {"name": TRACK_TITLE, "description": TRACK_DESC,
          "tags": ["circuit", "road", "real world", TC.COUNTRY], "geotags": TC.T["geotags"],
          "country": TC.COUNTRY, "city": TC.T["city"], "length": str(int(round(length_m))), "width": "7",
          "pitboxes": str(N_PIT), "run": run}
    with open(os.path.join(ac_dir, "ui", "ui_track.json"), "w", encoding="utf-8") as f:
        json.dump(ui, f, indent=1, ensure_ascii=False)
    with open(os.path.join(ac_dir, "README_NEXT_STEPS.txt"), "w", encoding="utf-8") as f:
        f.write(NEXT_STEPS)


def write_ai_and_maps(ac_dir, layout_dummies, x, y, zrb, ai):
    """ai/fast_lane.ai + map.png + data/map.ini in every layout folder (ai_lines.py).
    ai = dict(nx, ny, hwv, cap (n,) speed limit m/s for the traffic layout, streets [polylines] for the map,
              traffic=set of slugs that get the right-lane traffic line)"""
    import ai_lines as AL
    nx_, ny_, hwv_ = ai["nx"], ai["ny"], ai["hwv"]
    grids = {}                                                # the racing line's and the traffic lane's grid, made once
    for slug, (nm, i0, _) in layout_dummies.items():
        r = lambda a_: np.roll(a_, -i0)                                       # noqa: E731
        X, Y, Z, NX, NY, HW = r(x), r(y), r(zrb), r(nx_), r(ny_), r(hwv_)
        traffic = slug in ai.get("traffic", ())
        if traffic:
            # right-hand lane, at the speed limits (50 in towns and villages, 90 outside, slower in bends)
            off = -0.5 * HW
            X, Y = X + NX * off, Y + NY * off
            Z = Z - 0.02
            v, kap, turn = AL.speeds(X, Y, Z, a_lat=2.6, a_brake=2.5, a_acc=1.6, v_max=25.0, v_cap=r(ai["cap"]))
            hl, hr = HW * 0.5 + 0.2, HW * 0.5 - 0.3
        else:
            v, kap, turn = AL.speeds(X, Y, Z)
            hl, hr = HW.copy(), HW.copy()
        d = os.path.join(ac_dir, slug)
        if traffic not in grids:
            b_ = lambda a_: np.roll(a_, i0)                                   # noqa: E731
            grids[traffic] = AL.nearest_grid(np.c_[b_(X), b_(Y), b_(Z)])
        sz = AL.write_ai(os.path.join(d, "ai", "fast_lane.ai"), np.c_[X, Y, Z + 0.02], hl, hr, v, kap, turn,
                         grid=grids[traffic], start=i0)
        AL.write_map(d, np.c_[r(x), r(y), r(zrb)], extra_lines=ai.get("streets", ()), S=ai.get("S"), touge=ai.get("touge") or (),
                     water=ai.get("water"), max_px=2400 if ai.get("S") else 1600)
        log("layout %s: AI line %d points (%.1f MB, %s, average %.0f km/h), map.png" % (
            slug, len(X), sz / 1e6, "traffic lane" if traffic else "racing line", float(np.mean(v)) * 3.6))


SPRINTS_UI = set()                                   # the point-to-point layouts (filled by the build)


def write_layouts(ac_dir, name, layout_dummies, x, y, zrb, length_m, run, ac_package):
    """Kunos multi-layout track (like ks_nordschleife): one layout per village start.
         <name>.kn5                    the shared track (no AC_ empties)
         layout_<slug>.kn5             that layout's start / grid / pit / timing empties
         models_<slug>.ini             -> both kn5s
         <slug>/data/                  surfaces.ini, lighting.ini
         ui/<slug>/                    ui_track.json, outline.png (red dot = this start), preview.png
       The single-layout files at the root (models.ini, data/, ui/ui_track.json ...) are removed."""
    old = load_json(os.path.join(ac_dir, "layouts.json")) or []
    for slug in old:                                         # clean the previous build's layouts
        for pth in (os.path.join(ac_dir, "layout_%s.kn5" % slug), os.path.join(ac_dir, "models_%s.ini" % slug)):
            if os.path.exists(pth):
                os.remove(pth)
        for pth in (os.path.join(ac_dir, slug), os.path.join(ac_dir, "ui", slug)):
            if os.path.isdir(pth):
                shutil.rmtree(pth)
    root_ui = load_json(os.path.join(ac_dir, "ui", "ui_track.json")) or {}
    src_data = os.path.join(ac_dir, "data")
    for slug, (nm, i0, dummies) in layout_dummies.items():
        ac_package.write_layout_kn5(os.path.join(ac_dir, "layout_%s.kn5" % slug), dummies, (x[i0], y[i0], zrb[i0]),
                                    TEX_DIR, os.path.join(CACHE_DIR, "dds"))
        with open(os.path.join(ac_dir, "models_%s.ini" % slug), "w", encoding="utf-8", newline="\r\n") as f:
            f.write("[MODEL_0]\nFILE=%s.kn5\nPOSITION=0,0,0\nROTATION=0,0,0\n\n"
                    "[MODEL_1]\nFILE=layout_%s.kn5\nPOSITION=0,0,0\nROTATION=0,0,0\n" % (name, slug))
        shutil.copytree(src_data, os.path.join(ac_dir, slug, "data"), dirs_exist_ok=True)
        ud = os.path.join(ac_dir, "ui", slug)
        os.makedirs(ud, exist_ok=True)
        ui = dict(root_ui)
        ui["name"] = "%s - start %s" % (TRACK_TITLE, nm)
        ui["city"] = nm
        ui["description"] = ("Full loop, start / finish in %s. " % nm) + root_ui.get("description", "")
        if slug in SPRINTS_UI:
            ui["name"] = "%s - %s" % (TRACK_TITLE, nm)
            ui["run"] = "point-to-point"
            ui["description"] = "%s: timed from the start gate to the finish gate (A to B). " % nm + root_ui.get("description", "")
        with open(os.path.join(ud, "ui_track.json"), "w", encoding="utf-8") as f:
            json.dump(ui, f, indent=1, ensure_ascii=False)
        ac_package.make_outline(os.path.join(ud, "outline.png"), np.roll(x, -i0), np.roll(y, -i0))
        ac_package.make_preview(os.path.join(ud, "preview.png"), os.path.join(OUT_DIR, "preview_beech_oak.png"))
    for pth in ("models.ini", os.path.join("ui", "ui_track.json"), os.path.join("ui", "outline.png"),
                os.path.join("ui", "preview.png")):
        if os.path.exists(os.path.join(ac_dir, pth)):
            os.remove(os.path.join(ac_dir, pth))
    shutil.rmtree(src_data, ignore_errors=True)
    save_json(os.path.join(ac_dir, "layouts.json"), list(layout_dummies))
    log("layouts: %d village starts (%s)" % (len(layout_dummies), ", ".join(layout_dummies)))


NEXT_STEPS = """What is in this folder (made by build_track.py)
  <name>.kn5        the track, written directly by kn5_writer.py (UNTESTED in the game, see below)
  <name>.fbx        the same scene as an FBX with Kunos' settings (triangulated, Y-up, metres), textures in .\\texture,
                    in case you prefer to make the .kn5 yourself in KS Editor
  models.ini        points at <name>.kn5
  data/surfaces.ini keys for the collision meshes (ROAD, GRASS); WALL is used by the roadside trunks
  data/lighting.ini sun angles
  ui/               ui_track.json, preview.png, outline.png
  ../<name>_cm.zip  the same track, zipped for Content Manager (drag it onto the Content Manager window)

Not done
  * ai/fast_lane.ai : record an AI line in the game (AI cars will not drive without it)
  * map.png / data/map.ini (the in-game minimap), pit lane, cameras, grid/pit positions are placeholders
  * the .kn5 has never been loaded by the game; if it fails, import the FBX in KS Editor instead
"""


def _grow(m, it):
    """binary dilation by ~it cells (alternating square / cross steps: a near-round octagon)"""
    for k in range(it):
        p = np.pad(m, 1)
        c = p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
        if k % 2 == 0:
            c = c | p[:-2, :-2] | p[:-2, 2:] | p[2:, :-2] | p[2:, 2:]
        m = c
    return m


def open_region(areas, ll, to_m, ox, oy, log=print, cell=20.0, reach=220.0, close=400.0):
    """the open-world town areas (trackcfg "open_areas": Nominatim boundary files in the cache): every street inside
    the boundary is drivable, and the terrain reaches `reach` m around those streets (holes between town parts up
    to `close` m filled). Downloads the OSM data of the whole boundary box once (osm_api.extend).
    Returns dict(inside=f(P (n, 2) local) -> bool, bbox=(x0, y0, x1, y1) local) or None"""
    import osm_api as _OA
    import streets as _ST
    from PIL import Image as _Im, ImageDraw as _Dr
    rings = []
    lines_, circles_ = [], []           # line corridors (lon/lat polylines, width m) and round village areas
    for fn in areas:
        d_ = load_json(os.path.join(CACHE_DIR, fn)) or {}
        g = d_.get("geojson")
        if d_.get("lines") or d_.get("circles"):
            lines_ += [(np.asarray(l_, float), float(d_.get("width_m", 70.0))) for l_ in d_.get("lines") or ()]
            circles_ += [tuple(c_) for c_ in d_.get("circles") or ()]
            continue
        if not g:
            log("open area %s: no boundary file" % fn)
            continue
        rr = [g["coordinates"][0]] if g["type"] == "Polygon" else [p[0] for p in g["coordinates"]]
        rings += [np.asarray(r, float) for r in rr]
    if not rings and not lines_ and not circles_:
        return None
    pts_ = list(rings) + [l_ for l_, _ in lines_]
    for lo_, la_, r_ in circles_:
        dlo_, dla_ = r_ / (111320.0 * math.cos(math.radians(la_))), r_ / 111320.0
        pts_.append(np.array([[lo_ - dlo_, la_ - dla_], [lo_ + dlo_, la_ + dla_]]))
    allr = np.vstack(pts_)
    bb = (float(allr[:, 0].min()) - 0.004, float(allr[:, 1].min()) - 0.003,
          float(allr[:, 0].max()) + 0.004, float(allr[:, 1].max()) + 0.003)
    _OA.extend(bb, log=log)
    _OA.write_caches(ll, TOWN_CENTRES, log=log)          # re-cuts land use / forest after an extension

    def loc(lonlat):
        X_, Y_ = to_m.transform(lonlat[:, 0], lonlat[:, 1])
        return np.c_[np.asarray(X_) - ox, np.asarray(Y_) - oy]
    lrings = [loc(r) for r in rings]
    A = np.vstack([loc(q_) for q_ in pts_])
    x0, y0 = A.min(0) - 1000.0
    x1, y1 = A.max(0) + 1000.0
    W, H = int((x1 - x0) / cell) + 1, int((y1 - y0) / cell) + 1
    im = _Im.new("L", (W, H), 0)
    dr = _Dr.Draw(im)
    for r in lrings:
        dr.polygon([tuple(q) for q in ((r - [x0, y0]) / cell)], fill=255)
    for l_, w_ in lines_:
        dr.line([tuple(q) for q in ((loc(l_) - [x0, y0]) / cell)], fill=255, width=max(1, int(round(w_ / cell))))
    for lo_, la_, r_ in circles_:
        c_ = (loc(np.array([[lo_, la_]]))[0] - [x0, y0]) / cell
        dr.ellipse([c_[0] - r_ / cell, c_[1] - r_ / cell, c_[0] + r_ / cell, c_[1] + r_ / cell], fill=255)
    inb = np.asarray(im) > 0                          # row = y index (south at row 0 in this local frame)

    def cells(P):
        c = np.floor((P[:, 0] - x0) / cell).astype(np.int64)
        r = np.floor((P[:, 1] - y0) / cell).astype(np.int64)
        ok = (c >= 0) & (c < W) & (r >= 0) & (r < H)
        return np.clip(c, 0, W - 1), np.clip(r, 0, H - 1), ok
    m = np.zeros((H, W), bool)
    A_ = load_json(os.path.join(CACHE_DIR, "osm_area.json")) or {}
    n_w, n_m = 0, 0.0
    for e in A_.get("elements", []):
        t = e.get("tags", {})
        if e["type"] != "way" or (t.get("highway") not in _ST.CLASS and e["id"] not in (TC.T.get("forest_roads") or ())) or not e.get("geometry"):
            continue
        if t.get("highway") == "service" and t.get("service") in _ST.SERVICE_NO:
            continue
        Q = loc(np.array([(p["lon"], p["lat"]) for p in e["geometry"]], float))
        c, r, ok = cells(Q)
        if not (ok & inb[r, c]).any():
            continue
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(Q, axis=0).T))]
        s = np.arange(0, L[-1] + 1e-6, cell * 0.5)
        Qs = np.c_[np.interp(s, L, Q[:, 0]), np.interp(s, L, Q[:, 1])]
        c, r, ok = cells(Qs)
        sel = ok & inb[r, c]
        m[r[sel], c[sel]] = True
        n_w += 1
        n_m += float(L[-1])
    ri = int(round(reach / cell))
    ci = int(round(close / 2 / cell))
    m = _grow(m, ri + ci)
    m = ~_grow(~m, ci)
    if not m.any():
        return None
    rr_, cc_ = np.nonzero(m)
    bbox = (x0 + cc_.min() * cell, y0 + rr_.min() * cell, x0 + (cc_.max() + 1) * cell, y0 + (rr_.max() + 1) * cell)
    log("open areas: %d streets (%.0f km) inside %s; terrain %.1f km2 around them, box %.1f x %.1f km" % (
        n_w, n_m / 1000, ", ".join(areas), m.sum() * cell * cell / 1e6, (bbox[2] - bbox[0]) / 1000,
        (bbox[3] - bbox[1]) / 1000))

    def inside(P):
        P = np.asarray(P, float).reshape(-1, 2)
        c, r, ok = cells(P)
        return ok & m[r, c]
    return dict(inside=inside, bbox=bbox)


def build(route_provider=None, dem_provider=None, export_fbx=None, forest_provider=None):
    import bpy
    import mathutils
    from mathutils import Vector, kdtree
    from mathutils.geometry import delaunay_2d_cdt
    from pyproj import Transformer

    route_provider = route_provider or get_route_lonlat
    dem_provider = dem_provider or real_dem_provider
    if forest_provider is None and FOREST:
        forest_provider = real_forest_provider
    export_fbx = EXPORT_FBX if export_fbx is None else export_fbx
    t_start = time.time()
    hw = ROAD_WIDTH / 2.0

    stage("route")
    # ---- 1. route -> metric plane
    ll = route_provider()
    to_m = Transformer.from_crs(4326, CRS_EPSG, always_xy=True)
    to_ll = Transformer.from_crs(CRS_EPSG, 4326, always_xy=True)
    X, Y = to_m.transform(ll[:, 0], ll[:, 1])
    X, Y = np.asarray(X), np.asarray(Y)
    ox = round(float((X.min() + X.max()) / 2), -2)
    oy = round(float((Y.min() + Y.max()) / 2), -2)
    if TC.T.get("world_origin"):
        # merged map (Ajka + Bakony + county): every region is built round the same origin, so their kn5 files sit
        # together in one track folder at POSITION=0 (Ajka's own origin, so its touge / place coordinates stay valid)
        ox, oy = (float(v) for v in TC.T["world_origin"])
        log("world origin (shared by the regions): %.0f, %.0f" % (ox, oy))
    if TC.T.get("known_places"):
        try:
            import places as _PL
            _PL.init(lambda lo_, la_: (lambda a_: (np.asarray(a_[0]) - ox, np.asarray(a_[1]) - oy))(to_m.transform(lo_, la_)),
                     lambda x_, y_: to_ll.transform(np.asarray(x_) + ox, np.asarray(y_) + oy), CACHE_DIR, log=log)
        except Exception as e:  # noqa
            import traceback
            log("places skipped:", e)
            traceback.print_exc()
    x, y, _ = resample_closed(X - ox, Y - oy, 5.0)
    p0 = (x[0], y[0])
    x, y, removed = prune_spurs(x, y, 5.0)
    if removed:
        log("removed %d out-and-back spur(s): %s m" % (len(removed), ", ".join("%.0f" % r for r in removed)))
    j0 = int(np.argmin(np.hypot(x - p0[0], y - p0[1])))        # keep the start at the first waypoint
    x, y = np.roll(x, -j0), np.roll(y, -j0)
    x, y, L0 = resample_closed(x, y, ROAD_STEP)
    step = L0 / len(x)
    x = gauss_closed(x, SMOOTH_XY / step)
    y = gauss_closed(y, SMOOTH_XY / step)
    x, y, nfix = relax_tight(x, y, MIN_RADIUS, step)
    if nfix:
        log("rounded off tight bends (%d passes, min radius %.1f m)" % (nfix, MIN_RADIUS))
    loop_rings = []
    if TC.T.get("snap_roundabouts"):
        x, y, loop_rings = snap_roundabouts(x, y, step, ox, oy, to_m)
        if loop_rings:
            # the ease onto the ring must not be tighter than the rest of the road (the road edge folded there and
            # the terrain triangulation made vertices at 0 m): round it off again, the ring itself stays
            ring_ = np.zeros(len(x), bool)
            for _, _, arc_ in loop_rings:
                ring_ |= arc_
            x, y, nfix2 = relax_tight(x, y, MIN_RADIUS, step, frozen=ring_)
            r_, _ = radii(x, y)
            log("roundabout approaches rounded off (%d passes); tightest radius off the rings %.1f m" % (
                nfix2, float(r_[~ring_].min())))
    if TC.T.get("sharp_corners"):
        x, y = snap_corners(x, y, [(*(np.asarray(to_m.transform(lo_, la_)) - (ox, oy)), r_) for la_, lo_, r_ in TC.T["sharp_corners"]],
                            log=log)
    N = len(x)
    ds = np.hypot(np.roll(x, -1) - x, np.roll(y, -1) - y)
    s_arc = np.r_[0.0, np.cumsum(ds)[:-1]]
    length = float(ds.sum())
    log("centreline: %d samples, %.2f km" % (N, length / 1000))

    tx, ty, nx, ny = frame(x, y)

    # curvature check
    dth = np.abs(np.arctan2(np.roll(tx, -1) * ty - np.roll(ty, -1) * tx,
                            np.roll(tx, -1) * tx + np.roll(ty, -1) * ty))
    with np.errstate(divide="ignore"):
        radius = ds / np.maximum(dth, 1e-9)
    # twisty sections (the Csesznek valley on road 82): mean curvature over +-100 m above 1/180 m
    kcurv = np.convolve(np.r_[dth[-200:], dth, dth[:200]] / np.maximum(ds.mean(), 1e-6),
                        np.ones(int(200 / max(ds.mean(), 0.5))) / int(200 / max(ds.mean(), 0.5)), mode="same")[200:-200]
    twisty = kcurv > 1.0 / 180.0
    log("twisty sections (forest up to the road): %.1f km" % (twisty.sum() * ds.mean() / 1000))
    tight = np.where(radius < hw * 1.2)[0]
    log("tightest radius: %.1f m" % radius.min())
    if len(tight):
        for a, b in runs(tight, N):
            log("  WARNING: radius < %.1f m near %.2f km (local %.0f, %.0f) - road edge will fold; "
                "edit the route there" % (hw * 1.2, s_arc[a] / 1000, x[a], y[a]))

    # centreline KD tree + self overlap check
    kd = kdtree.KDTree(N)
    for i in range(N):
        kd.insert((x[i], y[i], 0.0), i)
    kd.balance()
    sep = int(300.0 / step)
    over = []
    for i in range(0, N, 4):
        for _, j, d in kd.find_range((x[i], y[i], 0.0), 2 * hw + 1.0):
            dj = abs(i - j)
            if min(dj, N - dj) > sep:
                over.append(i)
                break
    if over:
        log("  WARNING: the route overlaps itself (same road driven twice, or a crossing) at:")
        for a, b in runs(over, N, gap=40):
            log("    %.2f - %.2f km (local %.0f, %.0f)" % (s_arc[a] / 1000, s_arc[b] / 1000, x[a], y[a]))
        log("    the generated geometry will have overlapping roads there; use ROUTE_FILE to fix the route.")

    stage("streets read")
    # ---- 1b. open-world towns: the whole town (every street), beyond the terrain band around the loop
    region = None
    if TC.T.get("open_areas"):
        try:
            region = open_region(TC.T["open_areas"], ll, to_m, ox, oy, log=log)
        except Exception as e:  # noqa
            import traceback
            log("open areas skipped:", e)
            traceback.print_exc()
    in_region = region["inside"] if region else (lambda P_: np.zeros(len(np.asarray(P_).reshape(-1, 2)), bool))
    # terrain box: the band around the loop and the open areas
    tb_x0, tb_y0 = float(x.min()) - TERRAIN_RADIUS, float(y.min()) - TERRAIN_RADIUS
    tb_x1, tb_y1 = float(x.max()) + TERRAIN_RADIUS, float(y.max()) + TERRAIN_RADIUS
    if region:
        tb_x0, tb_y0 = min(tb_x0, region["bbox"][0]), min(tb_y0, region["bbox"][1])
        tb_x1, tb_y1 = max(tb_x1, region["bbox"][2]), max(tb_y1, region["bbox"][3])

    stage("elevation data")
    # ---- 2. DEM
    m = 300.0
    cx = np.array([tb_x0 - m, tb_x1 + m, tb_x0 - m, tb_x1 + m])
    cy = np.array([tb_y0 - m, tb_y0 - m, tb_y1 + m, tb_y1 + m])
    lon_c, lat_c = to_ll.transform(cx + ox, cy + oy)
    dem = dem_provider(min(lon_c), min(lat_c), max(lon_c), max(lat_c))

    def dem_at(px, py):
        lo, la = to_ll.transform(np.asarray(px) + ox, np.asarray(py) + oy)
        return dem.sample(np.asarray(lo), np.asarray(la))

    # flat districts: the elevation data itself is flattened there, so the loop, the streets, the car parks, the
    # ground and every house on it follow the one plane
    FLAT_ = flat_zone_planes(dem_at, [(*(np.asarray(to_m.transform(lo_, la_)) - (ox, oy)), R_, B_)
                                      for la_, lo_, R_, B_ in TC.T.get("flat_zones") or ()], log=log)
    if FLAT_:
        dem_raw_at = dem_at

        def dem_at(px, py):
            px_, py_ = np.asarray(px, float), np.asarray(py, float)
            return flatten_z(px_, py_, np.asarray(dem_raw_at(px, py), float), FLAT_)

    # landforms the 30 m data misses (the spoil heaps): Copernicus GLO-30 there
    try:
        PATCH_ = dem_patch_grids(dem_at, TC.T.get("dem_patches"), to_m, ox, oy, log=log)
    except Exception as e:  # noqa
        log("dem patches skipped:", e)
        PATCH_ = []
    if PATCH_:
        dem_unpatched_at = dem_at

        def dem_at(px, py):
            px_, py_ = np.atleast_1d(np.asarray(px, float)), np.atleast_1d(np.asarray(py, float))
            z_ = dem_patch_z(px_.ravel(), py_.ravel(), np.asarray(dem_unpatched_at(px_, py_), float).ravel(), PATCH_)
            return z_.reshape(np.shape(px)) if np.ndim(px) else float(z_[0])

    stage("road profile")
    # ---- 3. road height profile
    z_raw = dem_at(x, y)
    try:                                              # v103: banks and cuttings the 25 m ground model has not (road_heights.py)
        import road_heights as _RH
        if _RH.on():
            dzr_, okr_ = _RH.dz_line(np.c_[x, y])
            z_raw = z_raw + dzr_
            log("road profile: photo heights known on %.1f km of the loop, moved by up to %.1f m, %.1f km by more than 0.5 m" % (
                okr_.sum() * step / 1000, float(np.abs(dzr_).max()), (np.abs(dzr_) > 0.5).sum() * step / 1000))
    except Exception as e:  # noqa
        log("road heights skipped:", e)
    zr = gauss_closed(z_raw, SMOOTH_Z / step)
    if os.environ.get("PROFILE_DUMP"):
        # only the raw heights along the route are wanted (finding the bridges for profile_ignore_km)
        np.savez(os.environ["PROFILE_DUMP"], x=x, y=y, s=s_arc, z=z_raw, length=length, step=step, ox=ox, oy=oy)
        sys.stdout.flush()
        os._exit(0)
    trust = None
    if TC.T.get("canopy_correction"):
        # the radar elevation models (SRTM / Copernicus) see the tree tops: where a wood stands at the road the
        # profile gets humps that are not there (7339 km 8.9-9.3: +10 m in the data, flat in Street View). Trust the
        # data less there (Copernicus 10 m tree cover within 12 m of the road), so the profile bridges the wood
        # from the open ground on both sides.
        try:
            import copernicus_trees as _CT
            cop_r = _CT.fetch(float(x.min()) + ox - 100, float(y.min()) + oy - 100, float(x.max()) + ox + 100,
                              float(y.max()) + oy + 100, log=lambda *a_: None)
            at_r = _CT.sampler(cop_r)
            # how much real woodland lies beside the road: mean tree cover 10-80 m out, the more wooded side.
            # Narrow tree belts and rows (road 8) do not bias the 30 m radar data; a wood that is wide and at least
            # 200 m long does (7339 km 8.9-9.9).
            def side_cover(sg_):
                return np.mean([np.minimum(at_r(x + nx * sg_ * o_ + ox, y + ny * sg_ * o_ + oy)[0], 100)
                                for o_ in (10, 20, 30, 45, 60, 80)], axis=0).astype(float)
            wood = np.maximum(gauss_closed(side_cover(1.0), 20.0 / step), gauss_closed(side_cover(-1.0), 20.0 / step))
            kk_ = max(1, int(100.0 / step))
            wood_run = np.convolve(np.r_[wood[-kk_:], wood, wood[:kk_]], np.ones(2 * kk_ + 1) / (2 * kk_ + 1),
                                   mode="same")[kk_:-kk_]                       # mean over 200 m
            woody_ = (wood_run > 45.0) & (wood > 35.0)
            if TC.T.get("canopy_fix_km"):
                # only where Street View confirmed the radar hump (elsewhere the same kind of wood matched it)
                rng_ = np.zeros(N, bool)
                for k0_, k1_ in TC.T["canopy_fix_km"]:
                    rng_ |= (s_arc >= k0_ * 1000.0) & (s_arc <= k1_ * 1000.0)
                woody_ &= rng_
            inwood = gauss_closed(woody_.astype(float), 40.0 / step)
            trust = 1.0 - 0.998 * np.clip(inwood * 2.0, 0, 1)
            log("road profile: %.1f km beside woods with the elevation data down-weighted (canopy correction)" % (
                (trust < 0.5).sum() * step / 1000))
        except Exception as e:  # noqa
            log("canopy correction skipped:", e)
    if TC.T.get("profile_ignore_km"):
        # stretches where the road runs on a bridge / embankment: the elevation data there is the ground below,
        # so the profile spans them from the road on either side (both humps and dips ignored)
        if trust is None:
            trust = np.ones(N)
        for k0_, k1_ in TC.T["profile_ignore_km"]:
            trust[(s_arc >= k0_ * 1000.0) & (s_arc <= k1_ * 1000.0)] = 0.002
    if PROFILE_LAMBDA > 0:
        zr_old = zr
        pre_ = float(TC.T.get("profile_pre_sigma", 20.0))
        lam_at = None
        if TC.T.get("profile_keep_km"):
            # real crests / dips confirmed in Street View: smoothed less there, so they keep their full height
            lam_at = np.full(N, PROFILE_LAMBDA)
            for k0_, k1_, l_ in TC.T["profile_keep_km"]:
                lam_at[(s_arc >= k0_ * 1000.0) & (s_arc <= k1_ * 1000.0)] = l_
            lam_at = np.exp(gauss_closed(np.log(lam_at), 30.0 / step))
        if trust is not None:
            # trees only ever push the radar heights UP: in the woods drop the samples that stand above the
            # bridged baseline (canopy humps), keep the ones at or below it (real dips)
            base_ = l1_trend_closed(z_raw, s_arc, length, PROFILE_LAMBDA, pre_sigma_m=pre_, weights=trust,
                                    lam_at=lam_at)
            above_ = gauss_closed((z_raw > base_ + 0.4).astype(float), 10.0 / step)
            trust = 1.0 - (1.0 - trust) * np.clip(above_ * 2.0, 0, 1)
            for k0_, k1_ in TC.T.get("profile_ignore_km", ()):
                trust[(s_arc >= k0_ * 1000.0) & (s_arc <= k1_ * 1000.0)] = 0.002
        zr = l1_trend_closed(z_raw, s_arc, length, PROFILE_LAMBDA, pre_sigma_m=pre_, weights=trust, lam_at=lam_at)
        log("road profile: trend filter (lambda %.0f) moved the heights by RMS %.1f m, at most %.1f m; "
            "up+down travel %.0f m -> %.0f m" % (
                PROFILE_LAMBDA, float(np.sqrt(np.mean((zr - zr_old) ** 2))), float(np.abs(zr - zr_old).max()),
                float(np.abs(np.diff(zr_old)).sum()), float(np.abs(np.diff(zr)).sum())))
    if FLAT_:
        # the trend filter rounds the plane's ridge where the loop turns through a flat zone (Fo ut / Petofi u.: the
        # junction stood 1.5 m under its streets): inside the zones the loop lies on the plane itself
        zr_f_ = flatten_z(x, y, zr, FLAT_)
        log("flat zones: the loop moved onto their planes by at most %.2f m" % float(np.abs(zr_f_ - zr).max()))
        zr = zr_f_
    g0 = np.abs(np.roll(zr, -1) - zr) / ds
    zr_unlimited = zr
    zr, n_it = limit_grade(zr, ds, MAX_GRADE, step)
    grade = np.abs(np.roll(zr, -1) - zr) / ds
    dz_lim = zr - zr_unlimited
    log("road grade before the %.0f %% cap: %.1f %% of the road over the cap, steepest %.0f %%; after (%d passes): "
        "steepest %.1f %%. Heights moved by RMS %.1f m, at most %.1f m" %
        (MAX_GRADE * 100, 100 * np.mean(g0 > MAX_GRADE), 100 * g0.max(), n_it, 100 * grade.max(),
         float(np.sqrt(np.mean(dz_lim ** 2))), float(np.abs(dz_lim).max())))
    log("road elevation %.0f - %.0f m, max grade %.1f %%, median %.1f %%, total climb ~%.0f m" %
        (zr.min(), zr.max(), grade.max() * 100, 100 * np.median(grade), np.clip(np.diff(np.r_[zr, zr[0]]), 0, None).sum()))
    # v101: the loop over itself on a bridge (Burger King's cloverleaf in Veszprem): lifted clear, a deck span
    loop_xs, loop_deck = [], np.zeros(N, bool)
    try:
        loop_xs = loop_self_bridges(x, y, zr, s_arc, length, hw, kd, load_json(os.path.join(CACHE_DIR, "loop_osm.json")),
                                    to_m, ox, oy, log=log)
        for xs_ in loop_xs:
            zr = zr + xs_["dz"]
            loop_deck[xs_["span"]] = True
    except Exception as e:  # noqa
        import traceback
        log("loop crossings skipped:", e)
        traceback.print_exc()
    kd_nd = kd_fl = None
    if loop_deck.any():
        # ... and without the lifted road either side of it: the ground under and beside a deck is the land's own
        lift_ = np.zeros(N)
        for xs_ in loop_xs:
            lift_ = lift_ + xs_["dz"]
        fl_idx = np.nonzero((lift_ < 0.3) & ~loop_deck)[0]
        kd_fl = kdtree.KDTree(len(fl_idx))
        for k_, i_ in enumerate(fl_idx):
            kd_fl.insert((x[i_], y[i_], 0.0), k_)
        kd_fl.balance()
        # the centre line without the deck spans: the ground under a deck follows the road below it
        nd_idx = np.nonzero(~loop_deck)[0]
        kd_nd = kdtree.KDTree(len(nd_idx))
        for k_, i_ in enumerate(nd_idx):
            kd_nd.insert((x[i_], y[i_], 0.0), k_)
        kd_nd.balance()

    def near_ground_(P_, pi_, pd_):
        """nearest loop sample of points P_ for the ground: not a deck span sample"""
        if kd_nd is None:
            return pi_, pd_
        m_ = loop_deck[pi_]
        if m_.any():
            # (the flat road only: the lifted road at a span's ends would take the ground in front of its abutments)
            q_, d_ = nearest_many(kd_fl, np.asarray(P_, float)[m_])
            pi_, pd_ = pi_.copy(), pd_.copy()
            pi_[m_], pd_[m_] = fl_idx[q_], d_
        return pi_, pd_

    # ---- real carriageway width per road (OSM has no width tags here; measured on Street View / satellite:
    #      82 ~7 m, 832 ~6.6 m, 8301 ~6 m, 83123 ~5.6 m). hw stays the widest half width for all clearances.
    hwv = np.full(N, hw)
    ref_at = np.array([""] * N, dtype=object)               # road number under every centre-line sample
    try:
        import detail_osm as _DO
        rw_ = _places_patch(_DO.fetch_loop(np.asarray(ll, float)[:, :2], log=log), "loop_osm.json")
        wp_, ww_, wr_ = [], [], []
        for e_ in rw_["elements"]:
            t_ = e_.get("tags", {})
            if e_["type"] != "way" or not e_.get("geometry") or t_.get("highway") not in ROAD_CLASS_W:
                continue
            w_ = ROAD_REF_W.get(t_.get("ref"), ROAD_CLASS_W[t_["highway"]])
            g_ = [q_ for q_ in e_["geometry"] if q_]
            gx_, gy_ = to_m.transform([q_["lon"] for q_ in g_], [q_["lat"] for q_ in g_])
            Q_ = np.c_[np.asarray(gx_) - ox, np.asarray(gy_) - oy]
            for a_, b_ in zip(Q_[:-1], Q_[1:]):
                m_ = max(1, int(np.hypot(*(b_ - a_)) / 5.0))
                for k_ in range(m_ + 1):
                    wp_.append(a_ + (b_ - a_) * k_ / m_)
                    ww_.append(w_)
                    wr_.append(t_.get("ref", ""))
        if wp_:
            kdw_ = kdtree.KDTree(len(wp_))
            for k_, (a_, b_) in enumerate(wp_):
                kdw_.insert((float(a_), float(b_), 0.0), k_)
            kdw_.balance()
            wv_ = np.full(N, ROAD_WIDTH)
            for i_ in range(N):
                _, k_, d_ = kdw_.find((float(x[i_]), float(y[i_]), 0.0))
                if d_ < 12.0:
                    wv_[i_] = ww_[k_]
                    ref_at[i_] = wr_[k_]
            kk_ = int(40.0 / step)                                    # 80 m transitions
            wv_ = np.convolve(np.r_[wv_[-kk_:], wv_, wv_[:kk_]], np.ones(2 * kk_ + 1) / (2 * kk_ + 1), mode="same")[kk_:-kk_]
            hwv = np.minimum(wv_ / 2.0, hw)
            log("road width: %.1f - %.1f m (%.0f km at <= 6.1 m)" % (2 * hwv.min(), 2 * hwv.max(),
                                                                    (hwv <= 3.05).sum() * step / 1000))
    except Exception as e:  # noqa
        log("road widths: using %.1f m everywhere (%s)" % (ROAD_WIDTH, e))

    # ---- road surface waviness: the long, gentle swells of old asphalt (settled sub-base, patches) that a 30 m
    #      elevation model cannot hold. Band-limited (wavelengths ~12-60 m), a few cm, per road number (trackcfg
    #      "road_waviness": {ref or "default": RMS metres}); deterministic, the same on every build
    wav = TC.T.get("road_waviness")
    if wav:
        rng_w = np.random.default_rng(73)
        wn = rng_w.normal(0.0, 1.0, N)
        bw = gauss_closed(wn, 4.0 / step) - gauss_closed(wn, 14.0 / step)
        bw /= max(float(np.sqrt(np.mean(bw ** 2))), 1e-9)
        amp = np.array([wav.get(r_, wav.get("default", 0.0)) for r_ in ref_at], float)
        amp = gauss_closed(amp, 40.0 / step)
        zr = zr + bw * amp
        log("road waviness: RMS %.1f cm (max %.1f cm), %s" % (100 * float(np.sqrt(np.mean((bw * amp) ** 2))),
                                                          100 * float(np.abs(bw * amp).max()), wav))

    # ---- 4. boundary (road edges)
    Lx, Ly = x + nx * hwv, y + ny * hwv
    Rx, Ry = x - nx * hwv, y - ny * hwv
    bnd = np.vstack([np.c_[Lx, Ly], np.c_[Rx, Ry]])
    zb = np.r_[zr, zr]
    nB = 2 * N

    stage("detail prep, streets")
    # ---- detail prep: the detailed stretch and its OSM data are needed before the terrain (ditches)
    det_prep = None
    if DETAIL:
        try:
            import detail_osm
            import detail_build
            if DETAIL_WHOLE_LOOP:
                sl = np.asarray(ll, float)[:, :2]                  # the whole loop, not one stretch
            else:
                sl = detail_osm.stretch_line()
            SX, SY = to_m.transform(sl[:, 0], sl[:, 1])
            SX, SY = np.asarray(SX), np.asarray(SY)
            cs = np.r_[0, np.cumsum(np.hypot(np.diff(SX), np.diff(SY)))]
            ss = np.arange(0, cs[-1], 5.0)
            Ld = np.c_[np.interp(ss, cs, SX), np.interp(ss, cs, SY)]
            kd_s = kdtree.KDTree(len(Ld))
            for k_, (a_, b_) in enumerate(Ld - np.array([ox, oy])):
                kd_s.insert((a_, b_, 0.0), k_)
            kd_s.balance()
            stretch_mask = np.array([kd_s.find((x[i], y[i], 0.0))[2] < 20.0 for i in range(N)])
            pad = 0.003
            bbox = (sl[:, 1].min() - pad, sl[:, 0].min() - pad * 1.5, sl[:, 1].max() + pad, sl[:, 0].max() + pad * 1.5)
            raw = _places_patch(detail_osm.fetch_loop(sl, log=log) if DETAIL_WHOLE_LOOP else detail_osm.fetch(bbox), "loop_osm.json")
            elements = detail_osm.corridor_filter(raw["elements"], Ld, to_m, detail_osm.CORRIDOR_M)
            # Zirc and the Csesznek valley in more depth (buildings, shops, lots up to 350 m from the road)
            seen_ = {(e_["type"], e_["id"]) for e_ in elements}
            for fn_ in tuple(TC.T["extra_osm"]) + ("ms_buildings_add.json",):
                # (ms_buildings_add.json: houses OSM lacks, from Microsoft's open footprints - ms_buildings.py)
                ex_ = load_json(os.path.join(CACHE_DIR, fn_))
                if ex_:
                    for e_ in detail_osm.corridor_filter(ex_["elements"], Ld, to_m, 350.0 if "osm" in fn_ else 150.0):
                        if (e_["type"], e_["id"]) not in seen_:
                            seen_.add((e_["type"], e_["id"]))
                            elements.append(e_)
            log("detail: %d OSM features within %.0f m of the %s" % (
                len(elements), detail_osm.CORRIDOR_M, "whole loop" if DETAIL_WHOLE_LOOP else "stretch"))

            def to_local(lon, lat):
                X_, Y_ = to_m.transform(np.asarray(lon), np.asarray(lat))
                return np.asarray(X_) - ox, np.asarray(Y_) - oy
            det_prep = dict(stretch_mask=stretch_mask, elements=elements, to_local=to_local)
            if TC.T.get("open_streets"):
                # open world: every town street within the terrain becomes drivable (streets.py), and the houses,
                # fences, lots and landmarks along those streets come into the detail as well
                import streets as _ST
                import town_extras as _TE
                area_ = (load_json(os.path.join(CACHE_DIR, "osm_area.json")) or {}).get("elements", [])
                # (ms_area.py: the houses OSM lacks along the open-world streets - 211 of them in Bode alone)
                area_ = list(area_) + (load_json(os.path.join(CACHE_DIR, "ms_buildings_area.json")) or {}).get("elements", [])
                near_loop_ = lambda P_: nearest_many(kd, np.asarray(P_, float))            # noqa: E731
                rbs_ = _TE.find_roundabouts(elements, to_local, lambda a_, b2_: kd.find((a_, b2_, 0.0))[1:])
                S_ = _ST.prepare(area_, to_local, near_loop_, hw, TERRAIN_RADIUS - 40.0, log=log, roundabouts=rbs_,
                                 inside=in_region if region else None)
                det_prep["streets"] = S_
                # kerbs and footpaths only in the towns (Ajka's boundary, Devecser, Herend): the villages of the
                # corridors (Urkut, Kislod, Nyirad ...) have grass / gravel edges (Mapillary, the driver v80)
                kt_ = TC.T.get("kerb_towns")
                kerb_paths_, kerb_circ_ = [], []
                if kt_:
                    import matplotlib.path as _mpk
                    for fn_ in kt_.get("files", ()):
                        g_ = (load_json(os.path.join(CACHE_DIR, fn_)) or {}).get("geojson")
                        if g_:
                            for r_ in ([g_["coordinates"][0]] if g_["type"] == "Polygon" else [p_[0] for p_ in g_["coordinates"]]):
                                r_ = np.asarray(r_, float)
                                a_, b_ = to_m.transform(r_[:, 0], r_[:, 1])
                                kerb_paths_.append(_mpk.Path(np.c_[np.asarray(a_) - ox, np.asarray(b_) - oy]))
                    for lo_, la_, r_ in kt_.get("circles", ()):
                        a_, b_ = to_m.transform(lo_, la_)
                        kerb_circ_.append((a_ - ox, b_ - oy, r_))

                def kerb_area_(m_):
                    if not kt_:
                        return bool(in_region(m_[None])[0])
                    return any(p_.contains_point((float(m_[0]), float(m_[1]))) for p_ in kerb_paths_) or \
                        any(math.hypot(m_[0] - cx_, m_[1] - cy_) < r_ for cx_, cy_, r_ in kerb_circ_)
                for w_ in S_["ways"]:                     # footpaths in the towns (Ajka, Devecser)
                    m_ = w_["P"].mean(0)
                    w_["town"] = any(float(np.hypot(*(m_ - np.r_[to_local(np.array([lo_]), np.array([la_]))].ravel())))
                                     < 1300.0 for la_, lo_ in TOWN_CENTRES) or \
                        (w_["cls"] in ("residential", "living_street", "tertiary", "secondary", "primary") and
                         kerb_area_(m_))
                bc_ = []
                for e_ in list(elements) + list(area_):
                    if e_["type"] == "way" and "building" in e_.get("tags", {}) and e_.get("geometry"):
                        g_ = [p_ for p_ in e_["geometry"] if p_]
                        bc_.append((sum(p_["lon"] for p_ in g_) / len(g_), sum(p_["lat"] for p_ in g_) / len(g_)))
                if bc_:
                    bc_ = np.unique(np.round(np.array(bc_), 6), axis=0)
                    bx_, by_ = to_local(bc_[:, 0], bc_[:, 1])
                    kdb_ = kdtree.KDTree(len(bx_))
                    for k_, (a_, b2_) in enumerate(zip(bx_, by_)):
                        kdb_.insert((float(a_), float(b2_), 0.0), k_)
                    kdb_.balance()
                    n_bu_ = 0
                    for w_ in S_["ways"]:
                        if w_["town"] or w_["cls"] not in ("residential", "living_street", "unclassified", "tertiary", "secondary", "primary"):
                            continue
                        if not kerb_area_(w_["P"].mean(0)):
                            continue                      # (a village: no kerbs, whatever the houses)
                        P_ = w_["P"]
                        Lw_ = float(np.hypot(*np.diff(P_, axis=0).T).sum())
                        hs_ = {q_[1] for k_ in range(0, len(P_), 4) for q_ in kdb_.find_range((float(P_[k_, 0]), float(P_[k_, 1]), 0.0), 42.0)}
                        if Lw_ > 25.0 and len(hs_) >= max(3, Lw_ / 32.0):
                            w_["town"] = True
                            n_bu_ += 1
                    log("open streets: %d more streets between houses get kerbs and footpaths" % n_bu_)
                    # main roads through open country inside the boundaries (road 8 between Rendek and Kislod, the
                    # Padrag roads - Mapillary, the driver v80: woods to the road, no footpaths): hardly a house
                    # within 45 m and out of the town centres -> country road
                    n_cr_ = 0
                    for w_ in S_["ways"]:
                        if w_.get("touge") or w_.get("ring") or w_["cls"] not in ("primary", "secondary", "tertiary", "unclassified"):
                            continue
                        P_ = w_["P"]
                        Lw_ = float(np.hypot(*np.diff(P_, axis=0).T).sum())
                        if Lw_ < 120.0:
                            continue
                        m_ = P_.mean(0)
                        if any(float(np.hypot(*(m_ - np.r_[to_local(np.array([lo_]), np.array([la_]))].ravel()))) < 1300.0
                               for la_, lo_ in TOWN_CENTRES):
                            continue
                        hs_ = {q_[1] for k_ in range(0, len(P_), 3) for q_ in kdb_.find_range((float(P_[k_, 0]), float(P_[k_, 1]), 0.0), 45.0)}
                        if len(hs_) <= max(1, int(Lw_ / 250.0)):
                            w_["town"] = False
                            w_["rural"] = True
                            w_["rural_notrees"] = True
                            n_cr_ += 1
                    log("open streets: %d main-road pieces through open country made country roads" % n_cr_)
                if TC.T.get("main_roads"):
                    # v102: the ring road and every other main road signed 70 and more: no kerbs, footpaths, village lamps along them (ragged strips of
                    # pavement lay beside the 2 x 2 lanes and round the 8 / 77 junction); the slip roads go with the road they leave
                    n_mr_, fast_ = 0, []
                    for w_ in S_["ways"]:
                        if w_.get("dual") or w_.get("aux") or (w_["cls"] in ("trunk", "primary", "secondary") and (w_.get("vmax") or 0) >= 70):
                            w_["town"], w_["rural"], w_["rural_notrees"] = False, True, True
                            fast_.append(np.asarray(w_["P"], float)[[0, -1]])
                            n_mr_ += 1
                    if fast_:
                        fast_ = np.vstack(fast_)
                        for w_ in S_["ways"]:
                            if w_["cls"].endswith("_link") and min(np.hypot(*(fast_ - w_["P"][e_]).T).min() for e_ in (0, -1)) < 12.0:
                                w_["town"], w_["rural"], w_["rural_notrees"] = False, True, True
                                n_mr_ += 1
                    log("open streets: %d pieces of fast main road and their slip roads without kerbs and footpaths" % n_mr_)
                rural_ = set(TC.T.get("rural_ways") or ())
                for w_ in S_["ways"]:                     # country roads inside the town's boundary (the driver):
                    if w_["id"] in rural_:                # no lamps, no footpaths, no kerbs - trees along them
                        w_["town"] = False
                        w_["rural"] = True
                cc_ = TC.T.get("country_corridors")
                if cc_:
                    # the roads between the villages of the line corridors (east_corridor.json): country roads -
                    # no lamps, footpaths or kerbs; the woods beside them come from the tree cover (wood_corridors)
                    import matplotlib.path as _mpc
                    tw_paths_, circ_ = [], []
                    for fn_ in cc_.get("towns", ()):
                        g_ = (load_json(os.path.join(CACHE_DIR, fn_)) or {}).get("geojson")
                        if g_:
                            for r_ in ([g_["coordinates"][0]] if g_["type"] == "Polygon" else [p_[0] for p_ in g_["coordinates"]]):
                                r_ = np.asarray(r_, float)
                                a_, b_ = to_m.transform(r_[:, 0], r_[:, 1])
                                tw_paths_.append(_mpc.Path(np.c_[np.asarray(a_) - ox, np.asarray(b_) - oy]))
                    for fn_ in cc_.get("files", ()):
                        for lo_, la_, r_ in (load_json(os.path.join(CACHE_DIR, fn_)) or {}).get("circles") or ():
                            a_, b_ = to_m.transform(lo_, la_)
                            circ_.append((a_ - ox, b_ - oy, r_))
                    for lo_, la_, r_ in cc_.get("circles", ()):     # towns the corridors start in (Devecser)
                        a_, b_ = to_m.transform(lo_, la_)
                        circ_.append((a_ - ox, b_ - oy, r_))
                    n_cc_ = 0
                    ids_cc_ = set(cc_.get("ways", ()))
                    for w_ in S_["ways"]:
                        if w_.get("rural") or w_.get("touge") or len(w_["P"]) < 2:
                            continue
                        if w_["id"] in ids_cc_:
                            w_["town"] = False
                            w_["rural"] = True
                            w_["rural_notrees"] = True
                            n_cc_ += 1
                            continue
                        m_ = w_["P"][len(w_["P"]) // 2]
                        if any(p_.contains_point((float(m_[0]), float(m_[1]))) for p_ in tw_paths_):
                            continue
                        if any(math.hypot(m_[0] - cx_, m_[1] - cy_) < r_ + 60.0 for cx_, cy_, r_ in circ_):
                            continue
                        w_["town"] = False
                        w_["rural"] = True
                        w_["rural_notrees"] = True
                        n_cc_ += 1
                    log("open streets: %d pieces of country road between the villages of the corridors" % n_cc_)
                if rural_:
                    log("open streets: %d pieces of country road (no lamps, footpaths, kerbs)" %
                        sum(1 for w_ in S_["ways"] if w_.get("rural")))
                offw_ = np.cumsum([0] + [len(w_["P"]) for w_ in S_["ways"]])
                n_nw_ = 0
                for k_, w_ in enumerate(S_["ways"]):      # village lanes are narrower than the town's streets (4-4.5 m)
                    if not w_["town"] and w_["cls"] in ("residential", "unclassified") and abs(w_["w"] - _ST.CLASS[w_["cls"]][0]) < 0.01:
                        w_["w"] = 4.4
                        S_["shw"][offw_[k_]:offw_[k_ + 1]] = 2.2
                        n_nw_ += 1
                log("open streets: %d village lanes 4.4 m wide" % n_nw_)
                import touge as _TG
                _TG.mark(S_, log=log)                     # the forest road: smoothed line, no town furniture
                if S_["ways"]:
                    sidx_ = _ST.Index(S_, cell=50.0)
                    have_ = {(e_["type"], e_["id"]) for e_ in elements}
                    n_add_ = 0
                    for e_ in area_:
                        t_ = e_.get("tags", {})
                        if (e_["type"], e_["id"]) in have_ or "highway" in t_ or "power" in t_ or "railway" in t_:
                            continue
                        if not any(k_ in t_ for k_ in ("building", "barrier", "amenity", "leisure", "shop", "historic",
                                                       "tourism", "man_made")) and t_.get("landuse") != "cemetery" \
                                and t_.get("natural") not in ("tree", "tree_row"):
                            continue
                        if e_["type"] == "node":
                            q_ = [(e_["lon"], e_["lat"])]
                        elif e_["type"] == "way" and e_.get("geometry"):
                            q_ = [(p_["lon"], p_["lat"]) for p_ in e_["geometry"]][::3] or []
                        else:
                            continue
                        if not q_:
                            continue
                        bld_ = "building" in t_ and e_["type"] == "way"
                        if bld_:
                            # a building: its whole outline, every 10 m (a factory hall has 4 corners 100 m apart;
                            # checking every third node left the big halls out - they became plain white skyline
                            # boxes beside the service roads)
                            g_ = [(p_["lon"], p_["lat"]) for p_ in e_["geometry"] if p_]
                            gx_, gy_ = to_local(np.array([p_[0] for p_ in g_]), np.array([p_[1] for p_ in g_]))
                            G_ = np.c_[gx_, gy_]
                            seg_ = [G_[j_] + (G_[j_ + 1] - G_[j_]) * f_ for j_ in range(len(G_) - 1)
                                    for f_ in np.arange(0, 1, 10.0 / max(float(np.hypot(*(G_[j_ + 1] - G_[j_]))), 10.0))]
                            Qd_ = np.array(seg_) if seg_ else G_
                            qx_, qy_ = Qd_[:, 0], Qd_[:, 1]
                            dmin_ = min(sidx_.query(float(a_), float(b2_), 3)[1] for a_, b2_ in zip(qx_, qy_))
                        else:
                            qx_, qy_ = to_local(np.array([p_[0] for p_ in q_]), np.array([p_[1] for p_ in q_]))
                            dmin_ = min(sidx_.query(float(a_), float(b2_))[1] for a_, b2_ in zip(qx_, qy_))
                        if dmin_ > (120.0 if bld_ else 45.0):
                            continue
                        _, dl_ = nearest_many(kd, np.c_[qx_, qy_])
                        if dl_.min() > TERRAIN_RADIUS - 30.0 and not in_region(np.c_[qx_, qy_]).all():
                            continue
                        elements.append(e_)
                        have_.add((e_["type"], e_["id"]))
                        n_add_ += 1
                    log("open streets: %d more OSM features along the streets (houses, fences, lots, landmarks)" % n_add_)
            town = detail_build.town_mask(x, y, detail_build.collect(elements, to_local)["buildings"])
            # named town centres (OSM place=town): the whole main road within TOWN_RADIUS is "town" - Zirc's centre
            # has big detached blocks, too sparse for the building-count test
            for lat_, lon_ in TOWN_CENTRES:
                tx_, ty_ = to_local(np.array([lon_]), np.array([lat_]))
                town |= np.hypot(x - tx_[0], y - ty_[0]) < TOWN_RADIUS
            det_prep["town"] = town
            log("town centre (kerbs, lamps, no gravel shoulder): %.1f km of road" % (town.sum() * step / 1000))
            if RAILWAY:
                rw_data = load_json(os.path.join(CACHE_DIR, "railway_osm.json"))
                # (the lines of the whole open-world area: what its bridges cross)
                have_rw_ = {(e_["type"], e_["id"]) for e_ in (rw_data or {}).get("elements", [])}
                add_rw_ = [e_ for e_ in (load_json(os.path.join(CACHE_DIR, "osm_area.json")) or {}).get("elements", [])
                           if (e_.get("tags") or {}).get("railway") and (e_["type"], e_["id"]) not in have_rw_]
                if add_rw_:
                    rw_data = dict(rw_data or {}, elements=list((rw_data or {}).get("elements", [])) + add_rw_)
                if rw_data:
                    import railway as _RW
                    det_prep["railway"] = _RW.prepare(rw_data, to_local, lambda P_: nearest_many(kd, P_),
                                                      lambda px_, py_: dem_at(px_, py_), lambda i_: float(zr[i_]),
                                                      hw, log=log, inside=in_region if region else None)
        except Exception as e:  # noqa
            import traceback
            log("DETAIL prep failed:", e)
            traceback.print_exc()

    ditch = None
    if DITCHES and det_prep is not None:
        dctx = dict(x=x, y=y, z=zr, tx=tx, ty=ty, nx=nx, ny=ny, hw=hw, kd=kd, stretch_mask=det_prep["stretch_mask"],
                    step=step, ground=None, to_local=det_prep["to_local"], hwv=hwv,
                    town_extras=bool(TC.T.get("town_extras")))
        ditch, dstats = detail_build.ditch_plan(dctx, det_prep["elements"])
        if ditch is not None and loop_deck.any():
            ditch[loop_deck] = False                             # (v101: none along a bridge span of the loop)
        log("ditches: %.1f km of roadside ditch (%d OSM ditches used, %d culverts at side roads)" %
            (dstats["ditch_km"], dstats["osm_ditches"], dstats["culverts"]))

    stage("land use")
    # ---- real land use (OSM): raster for the terrain materials, crops and open-land vegetation
    lu, lu_data = None, None
    if LANDUSE:
        try:
            import landuse
            import landuse_build
            pad_m = 100.0
            lx0, ly0 = tb_x0 - pad_m, tb_y0 - pad_m
            lx1, ly1 = tb_x1 + pad_m, tb_y1 + pad_m
            llo, lla = to_ll.transform(np.array([lx0, lx1]) + ox, np.array([ly0, ly1]) + oy)
            lu_data = landuse.fetch(float(min(llo)), float(min(lla)), float(max(llo)), float(max(lla)), log=log)
            lu = landuse_build.prepare(lu_data, to_m, ox, oy, lx0, ly0, lx1, ly1, LANDUSE_RES)
            if det_prep is not None:
                # gardens: the ground within ~18 m of houses is village (lawn, garden trees, sidewalks) even where
                # OSM has no residential area drawn around them (Kardosret, Gic...)
                try:
                    from PIL import Image as _Im, ImageDraw as _Dr, ImageFilter as _Fl
                    Hh, Ww = lu["cls"].shape
                    im_ = _Im.new("L", (Ww, Hh), 0)
                    dr_ = _Dr.Draw(im_)
                    for b_ in detail_build.collect(det_prep["elements"], det_prep["to_local"])["buildings"]:
                        F_ = (np.asarray(b_["poly"], float) - [lx0, ly0]) / LANDUSE_RES
                        if len(F_) >= 3:
                            dr_.polygon([tuple(q_) for q_ in F_], fill=255)
                    k_ = 2 * int(round(18.0 / LANDUSE_RES)) + 1
                    near_b = np.asarray(im_.filter(_Fl.MaxFilter(k_))) > 0
                    open_ = np.isin(lu["cls"], [landuse.UNMAPPED, landuse.FIELD, landuse.MEADOW])
                    lu["cls"][near_b & open_] = landuse.VILLAGE
                    lu["fid"][near_b & open_] = -1
                    log("land use: %.1f ha around houses turned into village gardens" % (
                        (near_b & open_).sum() * LANDUSE_RES ** 2 / 1e4))
                except Exception as e:  # noqa
                    log("village gardens step skipped:", e)
            if TC.T.get("bare_spread_m"):
                # tailings dams: the white cover reaches down the outer face of the dam, beyond the mapped outline
                try:
                    from PIL import Image as _Im, ImageFilter as _Fl
                    k_ = 2 * int(round(TC.T["bare_spread_m"] / LANDUSE_RES)) + 1
                    bm_ = np.asarray(_Im.fromarray(((lu["cls"] == landuse.BARE) * 255).astype(np.uint8)).filter(_Fl.MaxFilter(k_))) > 0
                    grow_ = bm_ & np.isin(lu["cls"], [landuse.UNMAPPED, landuse.MEADOW, landuse.SCRUB])
                    lu["cls"][grow_] = landuse.BARE
                    lu["fid"][grow_] = -1
                    log("land use: bare ground spread %.0f m around tailings (%.1f ha)" % (
                        TC.T["bare_spread_m"], grow_.sum() * LANDUSE_RES ** 2 / 1e4))
                except Exception as e:  # noqa
                    log("bare spread skipped:", e)
            cop_ok = False
            if COPERNICUS:
                try:
                    import copernicus_trees
                    cop = copernicus_trees.fetch(lx0 + ox, ly0 + oy, lx1 + ox, ly1 + oy, log=log)
                    # 3x3 mean on the 10 m grid (single pixels are noisy), 255 = no data -> 0
                    t10 = cop["tcd"].astype(np.float32)
                    t10[t10 > 100] = 0
                    cs = np.pad(t10, 1, mode="edge").cumsum(0).cumsum(1)
                    cs = np.pad(cs, ((1, 0), (1, 0)))
                    t10s = (cs[3:, 3:] - cs[:-3, 3:] - cs[3:, :-3] + cs[:-3, :-3]) / 9.0
                    d10 = cop["dlt"]
                    Hh, Ww = lu["cls"].shape
                    tcd_lu = np.zeros((Hh, Ww), np.uint8)
                    dlt_lu = np.zeros((Hh, Ww), np.uint8)
                    cx_ = np.clip((((np.arange(Ww) + 0.5) * LANDUSE_RES + lx0 + ox - cop["X0"]) / 10.0).astype(np.int64),
                                  0, t10s.shape[1] - 1)
                    for r0 in range(0, Hh, 512):
                        rr = np.arange(r0, min(Hh, r0 + 512))
                        cy_ = np.clip((((rr + 0.5) * LANDUSE_RES + ly0 + oy - cop["Y0"]) / 10.0).astype(np.int64),
                                      0, t10s.shape[0] - 1)
                        tcd_lu[rr] = np.clip(t10s[cy_][:, cx_], 0, 100).astype(np.uint8)
                        dd_ = d10[cy_][:, cx_]
                        dlt_lu[rr] = np.where(dd_ > 2, 0, dd_)
                    c_ = lu["cls"]
                    clear_ = (c_ == landuse.FOREST) & (tcd_lu < 12)
                    wood_ = np.isin(c_, [landuse.MEADOW, landuse.UNMAPPED, landuse.SCRUB]) & (tcd_lu >= 60)
                    nf = max(1, int((c_ == landuse.FOREST).sum()))
                    c_[clear_] = landuse.MEADOW
                    c_[wood_] = landuse.FOREST
                    lu["tcd"], lu["dlt"] = tcd_lu, dlt_lu
                    cop_ok = True
                    log("copernicus: %.1f %% of the OSM forest is open (clearings -> meadow), %.1f %% more forest "
                        "where OSM has meadow / nothing" % (100.0 * clear_.sum() / nf, 100.0 * wood_.sum() / nf))
                except Exception as e:  # noqa
                    import traceback
                    log("Copernicus tree cover step skipped:", e)
                    traceback.print_exc()
            if WORLDCOVER and not cop_ok:
                try:
                    import worldcover
                    wcg, wcw, wcn, wcs = worldcover.fetch(float(min(llo)), float(min(lla)), float(max(llo)),
                                                          float(max(lla)), log=log)
                    wc_at = worldcover.sampler(wcg, wcw, wcn, wcs)
                    # raster pixel centres -> lon/lat with an affine fit (UTM is near-affine over 25 km)
                    Hh, Ww = lu["cls"].shape
                    cx_ = np.array([0, Ww, 0, Ww], float) * LANDUSE_RES + lx0 + ox
                    cy_ = np.array([0, 0, Hh, Hh], float) * LANDUSE_RES + ly0 + oy
                    clo, cla = to_ll.transform(cx_, cy_)
                    A_ = np.c_[cx_, cy_, np.ones(4)]
                    flo = np.linalg.lstsq(A_, np.asarray(clo), rcond=None)[0]
                    fla = np.linalg.lstsq(A_, np.asarray(cla), rcond=None)[0]
                    fy, fx = np.nonzero(lu["cls"] == landuse.FOREST)
                    mx_ = (fx + 0.5) * LANDUSE_RES + lx0 + ox
                    my_ = (fy + 0.5) * LANDUSE_RES + ly0 + oy
                    wv = wc_at(flo[0] * mx_ + flo[1] * my_ + flo[2], fla[0] * mx_ + fla[1] * my_ + fla[2])
                    open_ = np.isin(wv, [worldcover.GRASS, worldcover.CROP, worldcover.BARE])
                    lu["cls"][fy[open_], fx[open_]] = landuse.MEADOW
                    log("worldcover: %.1f %% of the OSM forest is open land on the 2021 satellite map -> meadow" % (
                        100.0 * open_.mean() if len(open_) else 0.0))
                except Exception as e:  # noqa
                    log("WorldCover step skipped:", e)
            log("land use: %d OSM areas, %d fields (%s)" % (
                len(lu["polys"]), len(lu["fields"]),
                ", ".join("%s %d" % (k, sum(f["crop"] == k for f in lu["fields"])) for k, _ in landuse.CROPS)))
        except Exception as e:  # noqa
            import traceback
            log("LAND USE step failed (falling back to grass / forest):", e)
            traceback.print_exc()
            lu = None

    stage("terrain and street network")
    # ---- 5. terrain points
    ring = []
    sub = max(1, int(round(RING_STEP / step)))
    for off in RING_OFFSETS:
        for side in (1.0, -1.0):
            idx = np.arange(0, N, sub)
            d = hw + off
            ring.append(np.c_[x[idx] + side * nx[idx] * d, y[idx] + side * ny[idx] * d,
                              np.full(len(idx), d)])
    ring = np.vstack(ring)
    rp = ring[:, :2]
    _, dn = nearest_many(kd, rp)
    ring = ring[dn >= 0.9 * ring[:, 2]]               # drop points that landed on another road arm
    key = np.floor(ring[:, :2] / 3.0).astype(np.int64)  # thin out crowded points (inside of bends)
    _, ui = np.unique(key, axis=0, return_index=True)
    ring = ring[np.sort(ui)][:, :2]
    if lu is not None:
        # a row of points exactly on the verge line, so the verge / field border is straight (not wedges)
        vidx_ = np.arange(0, N, max(1, int(round(4.0 / step))))
        vr = []
        for side in (1.0, -1.0):
            d = hw + VERGE_M
            vr.append(np.c_[x[vidx_] + side * nx[vidx_] * d, y[vidx_] + side * ny[vidx_] * d])
        vr = np.vstack(vr)
        _, dn = nearest_many(kd, vr)
        ring = np.vstack([ring, vr[dn >= 0.95 * (hw + VERGE_M)]])

    if SHOULDER:
        # a row of terrain points exactly on the outer edge of the gravel shoulder, at every road sample: the ground
        # under the strip is then one flat band and no coarse verge triangle pokes through it (white "teeth")
        sr = []
        for side in (1.0, -1.0):
            d = hwv + SHOULDER_W + 0.03
            sr.append(np.c_[x + side * nx * d, y + side * ny * d])
        sr = np.vstack(sr)
        _, dn = nearest_many(kd, sr)
        sh_row = sr[dn >= 0.95 * (np.r_[hwv, hwv] + SHOULDER_W)]   # added after the ditch filter below
        if not TC.T.get("shoulder", True):
            sh_row = np.zeros((0, 2))                       # (no gravel strip on this map: grass to the asphalt)
        if SIDEWALKS and lu is not None:
            sw_rows = []
            for side in (1.0, -1.0):
                pm = np.c_[x + side * nx * (hw + SIDEWALK_FROM + 0.7), y + side * ny * (hw + SIDEWALK_FROM + 0.7)]
                vil = landuse_build.sample(lu, pm[:, 0], pm[:, 1])[0] == landuse.VILLAGE
                if ditch is not None:
                    vil &= ~ditch[:, 1 if side > 0 else 0]          # a mapped village ditch takes that place
                if det_prep is not None and det_prep.get("town") is not None:
                    vil &= ~det_prep["town"]                         # town: kerbed sidewalk at the road edge
                for d in (hw + SIDEWALK_FROM - 0.03, hw + SIDEWALK_FROM + SIDEWALK_W + 0.03):
                    sw_rows.append(np.c_[x + side * nx * d, y + side * ny * d][vil])
            if det_prep is not None and det_prep.get("town") is not None:
                tw = det_prep["town"]
                for side in (1.0, -1.0):
                    for d in (hwv + 0.10, hwv + 2.36):
                        sw_rows.append(np.c_[x + side * nx * d, y + side * ny * d][tw])
            sw_rows = np.vstack(sw_rows)
            _, dn_ = nearest_many(kd, sw_rows)
            sh_row = np.vstack([sh_row, sw_rows[dn_ >= 0.95 * (hw + SIDEWALK_FROM)]])
    else:
        sh_row = np.zeros((0, 2))

    excl = hw + max(RING_OFFSETS) + RING_STEP
    gx = np.arange(tb_x0, tb_x1 + TERRAIN_GRID, TERRAIN_GRID)
    gy = np.arange(tb_y0, tb_y1 + TERRAIN_GRID, TERRAIN_GRID)
    GX, GY = np.meshgrid(gx, gy)
    rng = np.random.default_rng(1)
    jit = TERRAIN_GRID * 0.25
    grid = np.c_[GX.ravel() + rng.uniform(-jit, jit, GX.size), GY.ravel() + rng.uniform(-jit, jit, GX.size)]
    # cheap pre-filter on a coarse bbox of the loop before the KD queries
    log("terrain: %d grid candidates, %d ring points" % (len(grid), len(ring)))
    gi, gd = nearest_many(kd, grid)
    keepg = (gd >= excl) & ((gd <= TERRAIN_RADIUS) | in_region(grid))
    grid = grid[keepg]
    if lu is not None:
        # points along the land-use borders, so field / meadow / forest edges are not 25 m zig-zags
        bpts = landuse_build.boundary_points(lu, spacing=7.0)
        _, bd = nearest_many(kd, bpts)
        bpts = bpts[(bd >= hw + VERGE_M + 2.0) & ((bd <= TERRAIN_RADIUS) | in_region(bpts))]
        grid = np.vstack([grid, bpts])
        log("land use: %d border points added to the terrain" % len(bpts))

    # ditch profile points: top edge, bottom, outer edge, every 3 m where the plan says so
    dpts, ddz = [], []
    if ditch is not None:
        dsub = max(1, int(round(3.0 / step)))
        for c, side in ((0, -1.0), (1, 1.0)):
            idx = np.arange(0, N, dsub)
            idx = idx[ditch[idx, c]]
            for off, dz in ((DITCH_FROM, 0.0), (DITCH_FROM + DITCH_WIDTH * 0.5, -DITCH_DEPTH),
                            (DITCH_FROM + DITCH_WIDTH, 0.0)):
                d = hw + off
                dpts.append(np.c_[x[idx] + side * nx[idx] * d, y[idx] + side * ny[idx] * d])
                ddz.append(np.full(len(idx), dz))
        if dpts:
            dpts, ddz = np.vstack(dpts), np.concatenate(ddz)
            _, dn_ = nearest_many(kd, dpts)
            ok_ = dn_ >= hw + DITCH_FROM - 0.3                      # not on another road arm
            dpts, ddz = dpts[ok_], ddz[ok_]
            # ring points that would fall inside a ditch cross-section are replaced by the ditch points
            if len(ring) and len(dpts):
                kdd = kdtree.KDTree(len(dpts))
                for k_, (a_, b_) in enumerate(dpts):
                    kdd.insert((a_, b_, 0.0), k_)
                kdd.balance()
                far_ = np.array([kdd.find((a_, b_, 0.0))[2] > 2.0 for a_, b_ in ring])
                ring = ring[far_]
            log("ditches: %d profile points" % len(dpts))
        else:
            dpts, ddz = np.zeros((0, 2)), np.zeros(0)
    else:
        dpts, ddz = np.zeros((0, 2)), np.zeros(0)

    # roundabouts as one piece (roundabouts.py): every ring of the open-world streets and of the loop road, with a
    # levelled plane; where the loop runs round one, its profile is the plane there (blended out over 25 m)
    S_rb = det_prep.get("streets") if det_prep is not None else None
    if S_rb is not None and loop_xs:
        S_rb["loop_decks"] = [dict(span=xs_["span"], low=xs_["low"], at=xs_["at"],
                                   edge=SHOULDER_W if SHOULDER and TC.T.get("shoulder", True) else 0.0)
                              for xs_ in loop_xs]                                     # (bridges_auto.loop_decks)
        S_rb["over_loop"] = [(*xs_["at"], 85.0) for xs_ in loop_xs]                 # (streets.own_level)
    if S_rb and S_rb.get("ways") and TC.T.get("open_streets"):
        try:
            import roundabouts as _RB
            els_ = {(e_["type"], e_["id"]): e_ for e_ in det_prep["elements"]}
            for e_ in (load_json(os.path.join(CACHE_DIR, "osm_area.json")) or {}).get("elements", []):
                els_.setdefault((e_["type"], e_["id"]), e_)
            _RB.registry(S_rb, list(els_.values()), det_prep["to_local"],
                         dict(x=x, y=y, nx=nx, ny=ny, hw=hwv, rings=loop_rings), log=log)
            for rb_ in S_rb["rbs"]:
                if rb_["on_loop"]:
                    rb_["plane"] = _RB.plane_fit(rb_["c"], rb_["r_out"] + 18.0, x, y, zr)
                    d_ = np.hypot(x - rb_["c"][0], y - rb_["c"][1])
                    t_ = np.clip((rb_["r_out"] + 25.0 - d_) / 23.0, 0.0, 1.0)
                    w_ = t_ * t_ * (3 - 2 * t_)
                    zr = w_ * _RB.plane_z(rb_, np.c_[x, y]) + (1 - w_) * zr
        except Exception as e:  # noqa
            import traceback
            log("roundabouts failed:", e)
            traceback.print_exc()
            S_rb["rbs"] = []
    # the open-world streets, their junctions, their mouths on the loop road and the roundabouts as ONE surface
    # (roadnet.py): the outline and the 2D mesh now (the terrain follows the outline), the heights in the detail pass
    if S_rb and S_rb.get("ways") and TC.T.get("open_streets") and TC.T.get("road_network", True):
        try:
            import roadnet as _NET
            elsn_ = {(e_["type"], e_["id"]): e_ for e_ in det_prep["elements"]}
            for e_ in (load_json(os.path.join(CACHE_DIR, "osm_area.json")) or {}).get("elements", []):
                elsn_.setdefault((e_["type"], e_["id"]), e_)
            _NET.find_lots(S_rb, list(elsn_.values()), det_prep["to_local"], dict(x=x, y=y, hw=hwv), log=log)
            if det_prep.get("railway") and det_prep["railway"]["tracks"]:
                import railway as _RWn
                S_rb["rail_lines"] = _RWn.lines(det_prep["railway"])     # level crossings in the street mesh
            _NET.prepare(S_rb, dict(x=x, y=y, nx=nx, ny=ny, hw=hwv,
                                    near=lambda P_: nearest_many(kd, np.asarray(P_, float))), log=log)
        except Exception as e:  # noqa
            import traceback
            log("road network failed (the old street ribbons are used):", e)
            traceback.print_exc()
            S_rb.pop("net", None)
    ring = np.vstack([ring, sh_row])
    pts = np.vstack([ring, dpts, grid])
    extra_dz = np.r_[np.zeros(len(ring)), ddz, np.zeros(len(grid))]
    pi, pd = nearest_many(kd, pts)
    pi_all_ = pi
    pi, pd = near_ground_(pts, pi, pd)
    z_dem = dem_at(pts[:, 0], pts[:, 1])
    w = 1.0 - smoothstep((pd - hw) / BLEND_DIST)
    zp = z_dem * (1 - w) + zr[pi] * w + extra_dz
    if loop_deck.any():
        # v101: under a loop deck span the ground is the road's below; never up into the deck
        und_ = np.nonzero(loop_deck[pi_all_])[0]
        uq_, ud_ = nearest_many(kd_fl, pts[und_])
        uq_ = fl_idx[uq_]
        wu_ = 1.0 - smoothstep((ud_ - hw) / BLEND_DIST)
        zu_ = z_dem[und_] * (1 - wu_) + zr[uq_] * wu_ + extra_dz[und_]
        zp[und_] = np.minimum(zu_, zr[pi_all_[und_]] - 1.15 - 0.4)
        bi_ = np.r_[np.nonzero(loop_deck)[0], N + np.nonzero(loop_deck)[0]]
        bq_, bd_ = nearest_many(kd_fl, bnd[bi_])
        bq_ = fl_idx[bq_]
        wb_ = 1.0 - smoothstep((bd_ - hw) / BLEND_DIST)
        zb_new_ = dem_at(bnd[bi_, 0], bnd[bi_, 1]) * (1 - wb_) + zr[bq_] * wb_
        zb_deck_ = (bi_, np.minimum(zb_new_, zr[bi_ % N] - 1.15 - 0.4))       # (set on zb before the triangulation)
        log("loop deck spans: %d road-edge points and %d ground points under them brought down to the ground below" % (
            len(bi_), len(und_)))

    S_st = det_prep.get("streets") if det_prep is not None else None
    st_row = np.zeros(len(pts), bool)          # terrain points that keep the ground under the street meshes
    st_idx = None
    if S_st and S_st["ways"]:
        import streets as _ST

        def zfun_st(P_):
            i_, d_ = nearest_many(kd, P_)
            w_ = 1.0 - smoothstep((d_ - hw) / BLEND_DIST)
            return dem_at(P_[:, 0], P_[:, 1]) * (1 - w_) + zr[i_] * w_
        planes_ = []
        if S_st.get("rb_all"):
            import town_extras as _TE
            for c_, R_ in S_st["rb_all"]:
                if not any(math.hypot(c_[0] - rb_["c"][0], c_[1] - rb_["c"][1]) < 3.0 for rb_ in S_st.get("rbs", ())):
                    planes_.append((c_, R_) + _TE._plane(c_, R_, x, y, zr))
        if S_st.get("rbs"):
            import roundabouts as _RB
            planes_ += _RB.planes(S_st)
        obs_ = None
        if TC.T.get("mly_altitude") and det_prep is not None:
            # measured street heights: Mapillary photo GPS altitudes (the 30 m elevation data misses town hills)
            try:
                import mly_alt as _MA
                ims_ = _MA.fetch(None, log=log)                      # cached by prep (mly_alt.fetch(bbox))
                obs_ = _MA.calibrated(ims_, det_prep["to_local"], lambda P_: dem_at(P_[:, 0], P_[:, 1]),
                                      lambda P_: (lambda r_: (zr[r_[0]], r_[1]))(nearest_many(kd, np.asarray(P_, float))),
                                      log=log)
            except Exception as e:  # noqa
                log("mapillary altitudes skipped:", e)
        if obs_ is not None and FLAT_ and len(obs_[0]):
            # the flat zones keep their plane: no photo altitudes there (phone GPS heights scatter by metres)
            Po_ = np.asarray(obs_[0], float)
            ko_ = np.ones(len(Po_), bool)
            for fz_ in FLAT_:
                ko_ &= np.hypot(Po_[:, 0] - fz_[0], Po_[:, 1] - fz_[1]) > fz_[2] + 0.5 * fz_[3]
            obs_ = (Po_[ko_], np.asarray(obs_[1], float)[ko_]) + tuple(obs_[2:])
            log("flat zones: %d photo altitudes inside left out" % int((~ko_).sum()))
        _ST.solve_heights(S_st, zfun_st, lambda P_: nearest_many(kd, np.asarray(P_, float)), hw,
                          lam=float(TC.T.get("street_lambda", 400.0)), log=log, planes=planes_, obs=obs_, w_obs=5.0)
        if S_st.get("rbs") and _RB.fit_street_planes(S_st, log=log):
            # second pass: the town roundabouts levelled on their own ring heights, every arm pinned to that plane
            planes_ = [p_ for p_ in planes_ if not any(math.hypot(p_[0][0] - rb_["c"][0], p_[0][1] - rb_["c"][1]) < 3.0
                                                        for rb_ in S_st["rbs"])] + _RB.planes(S_st)
            _ST.solve_heights(S_st, zfun_st, lambda P_: nearest_many(kd, np.asarray(P_, float)), hw,
                              lam=float(TC.T.get("street_lambda", 400.0)), log=log, planes=planes_, obs=obs_, w_obs=5.0)
        if S_st.get("net") is not None and (S_st.get("lots") or S_st.get("decks")):
            # car parks: one smooth sheet each, the aisles on them pinned to it, the streets around solved again
            import roadnet as _NET
            pins_ = _NET.fit_lots(S_st, dict(x=x, y=y, hw=hwv), zr, zfun_st, log=log)
            import touge as _TG
            tp0_, tp1_ = _TG.grade_pins(S_st, log=log)
            try:
                tp0_, tp1_ = _TG.level_zones(S_st, tp0_, tp1_, log=log)
            except Exception as e:  # noqa
                import traceback
                log("level zones skipped:", e)
                traceback.print_exc()
            try:
                tp0_, tp1_ = _ST.underpass_pins(S_st, tp0_, tp1_, log=log)
            except Exception as e:  # noqa
                log("underpasses skipped:", e)
            try:
                import bridges_auto as _BA
                import dual as _DU
                tp0_, tp1_ = _DU.pins(S_st, tp0_, tp1_, log=log)      # (dual carriageways: both sides at one height)
                import mainroads as _MR
                mr_m_ = None
                if _MR.on():                                          # v102: whole main roads on one engineered line
                    mr_m_, mr_z_ = _MR.heights(S_st, tp0_ | pins_[0], np.where(tp0_, tp1_, pins_[1]), zfun_st,
                                               lambda P_: nearest_many(kd, np.asarray(P_, float)), hw, planes=planes_, rail=det_prep.get("railway"), log=log, blend=BLEND_DIST)
                    a_ = 0
                    for w_ in S_st["ways"]:                           # (the bridges' ramps start from it, and may leave it)
                        b_ = a_ + len(w_["P"])
                        w_["z"] = np.where(mr_m_[a_:b_], mr_z_[a_:b_], np.asarray(w_["z"], float))
                        a_ = b_
                tp0_, tp1_ = _BA.pins(S_st, tp0_ | pins_[0], np.where(tp0_, tp1_, pins_[1]), rail=det_prep.get("railway"),
                                      near_loop=lambda P_: nearest_many(kd, np.asarray(P_, float)), hw=hw, log=log,
                                      loop=(np.c_[x, y], np.asarray(zr, float)))
                if mr_m_ is not None:
                    tp1_ = np.where(tp0_, tp1_, mr_z_)
                    tp0_ = tp0_ | mr_m_
            except Exception as e:  # noqa
                import traceback
                log("bridges failed:", e)
                traceback.print_exc()
            pins_ = (pins_[0] | tp0_, np.where(tp0_, tp1_, pins_[1]))
            if pins_[0].any():
                _ST.solve_heights(S_st, zfun_st, lambda P_: nearest_many(kd, np.asarray(P_, float)), hw,
                                  lam=float(TC.T.get("street_lambda", 400.0)), log=log, planes=planes_, obs=obs_,
                                  w_obs=5.0, pins=pins_)
                try:
                    import mainroads as _MR2
                    ps_ = _MR2.slips(S_st, pins_, log=log)            # (v103: slip lanes beside a roundabout at its height)
                    if ps_ is not None:
                        pins_ = ps_
                        _ST.solve_heights(S_st, zfun_st, lambda P_: nearest_many(kd, np.asarray(P_, float)), hw,
                                          lam=float(TC.T.get("street_lambda", 400.0)), log=log, planes=planes_, obs=obs_,
                                          w_obs=5.0, pins=pins_)
                except Exception as e:  # noqa
                    log("slip lanes beside roundabouts skipped:", e)
        _ST.level_paths(S_st, lambda P_: nearest_many(kd, np.asarray(P_, float)), zr, hw, log=log)
        import touge as _TG
        _TG.bank(S_st, log=log)
        st_idx = _ST.Index(S_st)

        def loop_z_(P_):
            i_, d_ = nearest_many(kd, np.asarray(P_, float))
            return zr[i_], d_ - hwv[i_]
        NET_ = None
        if S_st.get("net") is not None:
            import roadnet as NET_
            NET_.settle(S_st, loop_z_, zr, log=log)
            # the one-piece network: its own ground (outline 0.3 m out at the surface, 2.5 m out, a lattice under it)
            srow_p, srow_z = NET_.terrain_points(S_st, loop_z=loop_z_)
        else:
            srow_p, srow_z = _ST.terrain_rows(S_st, lambda P_: nearest_many(kd, np.asarray(P_, float)), hw,
                                              loop_z=loop_z_)
            log("open streets: %d junction aprons" % len(S_st.get("pads") or ()))

        def on_streets_(P_, lim_):
            """terrain points within lim_ m of a street's kerb (the network's, rounded corners included - but not
            the loop road's own verge: its field there is the loop's)"""
            ed2_ = np.array([st_idx.edge_dist(float(a_), float(b_)) for a_, b_ in P_])
            if NET_ is None:
                return ed2_ <= lim_, ed2_
            fn_ = NET_.field_at(S_st, P_)
            i2_, d2_ = nearest_many(kd, np.asarray(P_, float))
            return (ed2_ <= lim_) | ((fn_ <= lim_) & (fn_ < d2_ - hwv[i2_] + NET_.LOOP_SHRINK - 0.15)), \
                np.minimum(ed2_, np.maximum(fn_, -0.0))
        # other terrain points inside a street corridor would fold the flat street ground: drop them
        on28_, ed_ = on_streets_(pts, 2.8)
        clear_ = ~on28_ & (~_ST.in_pads(S_st, pts) if NET_ is None else True)
        # the loop road's own rows (verge, kerb, shoulder) stay - except on a street that joins the loop: the street
        # runs on to the loop's edge now, flush with it, and its own rows (3 cm under it) carry the ground there
        is_ring_ = np.arange(len(pts)) < len(ring)
        keep_ring_ = ed_[:len(ring)] > 0.3
        if NET_ is not None:
            keep_ring_ &= NET_.field_at(S_st, pts[:len(ring)]) > 0.3
        clear_ |= is_ring_ & np.r_[keep_ring_, np.zeros(len(pts) - len(ring), bool)]
        n_cl_ = int((~clear_).sum())
        log("open streets: %d of the loop road's verge points lie on joining streets (dropped)" % int((~keep_ring_).sum()))
        pts, zp = pts[clear_], zp[clear_]
        ring = ring[keep_ring_]
        # the town ground between the streets: the 30 m radar elevation data counts the blocks of flats and the
        # tree crowns as ground, which left streets measured by the photos in 5-7 m trenches with rock slopes
        # (Sport utca). Inside the open-world area the ground follows the street heights (inverse-distance from
        # the street samples within 70 m) and may differ from them only a little near the streets, more further out.
        if in_region is not None and TC.T.get("town_ground_from_streets", True):
            from mathutils import kdtree as _kdt
            kds_ = _kdt.KDTree(len(S_st["sx"]))
            for k_, (a_, b_) in enumerate(zip(S_st["sx"], S_st["sy"])):
                kds_.insert((float(a_), float(b_), 0.0), k_)
            kds_.balance()
            _, pd_ = nearest_many(kd, pts)
            wl_ = 1.0 - smoothstep((pd_ - hw) / BLEND_DIST)      # the loop road's own blend stays
            cand_ = np.nonzero((np.arange(len(pts)) >= len(ring)) & (wl_ < 0.999) &
                               np.asarray(in_region(pts), bool))[0]
            n_tg_ = 0
            for j_ in cand_:
                nb_ = kds_.find_n((float(pts[j_, 0]), float(pts[j_, 1]), 0.0), 8)
                if not nb_ or nb_[0][2] > 90.0:
                    continue
                ks_ = np.array([v_[1] for v_ in nb_])
                ds_ = np.maximum(np.array([v_[2] for v_ in nb_]), 1.0)
                wi_ = 1.0 / ds_ ** 2
                zi_ = float((S_st["sz"][ks_] * wi_).sum() / wi_.sum())
                de_ = float(ds_[0] - S_st["shw"][ks_[0]])                  # metres beyond the nearest street edge
                up_, dn_ = 0.8 + 0.04 * max(de_, 0.0), 1.5 + 0.04 * max(de_, 0.0)
                zt_ = zi_ + float(np.clip(zp[j_] - zi_, -dn_, up_))
                f_ = 1.0 - float(smoothstep(np.array([(de_ - 30.0) / 60.0]))[0])   # full within 30 m, none past 90 m
                znew_ = zp[j_] * (1 - f_) + zt_ * f_
                znew_ = zp[j_] * wl_[j_] + znew_ * (1 - wl_[j_])
                if abs(znew_ - zp[j_]) > 0.05:
                    n_tg_ += 1
                zp[j_] = znew_
            log("town ground: %d of %d terrain points pulled towards the street heights" % (n_tg_, len(cand_)))
        pts, zp = np.vstack([pts, srow_p]), np.r_[zp, srow_z]
        st_row = np.r_[np.zeros(len(pts) - len(srow_p), bool), np.ones(len(srow_p), bool)]
        ring_n_ = len(ring)
        log("open streets: %d terrain points along the streets (surface-following), %d points cleared" % (
            len(srow_p), n_cl_))

    if HOUSE_PADS and det_prep is not None:
        # level building plots: every house stands on a flat pad (as in the villages), instead of on a 1-2 m
        # concrete pedestal where the ground next to the road is pulled down to road height (looked "floating")
        try:
            import detail_build as _DB
            col_ = _DB.collect(det_prep["elements"], det_prep["to_local"])
            blds = [b_ for b_ in col_["buildings"] if b_["tags"].get("building") not in ("roof", "bridge")
                    and not str(b_["tags"].get("layer", "0")).lstrip("-").replace(".", "").strip("0")]          # (parking lots drape the ground: levelling them on hillsides made terraces)

            def zfun(P_):
                i_, d_ = nearest_many(kd, P_)
                w_ = 1.0 - smoothstep((d_ - hw) / BLEND_DIST)
                return dem_at(P_[:, 0], P_[:, 1]) * (1 - w_) + zr[i_] * w_
            pad_p, pad_z = [], []
            for b_ in blds:
                F_ = np.asarray(b_["poly"], float)
                if len(F_) < 3:
                    continue
                _, dmin_ = nearest_many(kd, F_)
                is_lot = b_.get("tags", {}).get("amenity") in ("parking", "fuel", "bus_station") and "building" not in b_.get("tags", {})
                if dmin_.min() < hw + 2.0 and not is_lot:
                    continue
                if dmin_.min() > 150.0 and (st_idx is None or
                                            st_idx.query(float(F_[0, 0]), float(F_[0, 1]), 2)[1] > 60.0):
                    continue
                c_ = F_.mean(0)
                zf = float(np.median(zfun(np.vstack([F_, c_[None]]))))
                # village plots are graded to the street: near the road the pad follows the road height within
                # +-0.6 m (the smoothed road profile sits metres off the raw elevation data in places, which
                # put houses on mounds); further back the plot may follow the hillside more
                ic_, dc_ = nearest_many(kd, c_[None])
                zr_c = float(zr[ic_[0]])
                lim_ = 0.6 + 0.05 * max(0.0, float(dc_[0]) - hw - 8.0)
                if st_idx is not None:
                    ks_, ds_ = st_idx.query(float(c_[0]), float(c_[1]), 2)
                    if ks_ is not None and ds_ - S_st["shw"][ks_] < float(dc_[0]) - hw:
                        # the house faces a side street: graded to that street, not to the loop road
                        zr_c = float(S_st["sz"][ks_])
                        lim_ = 0.6 + 0.05 * max(0.0, ds_ - S_st["shw"][ks_] - 8.0)
                zf = zr_c + float(np.clip(zf - zr_c, -lim_, lim_))
                ring_ = []
                for grow in (0.0, 1.2, 3.0):                       # footprint, and two rings around it
                    v_ = F_ - c_
                    n_ = np.linalg.norm(v_, axis=1, keepdims=True)
                    ring_.append(c_ + v_ * (1.0 + grow / np.maximum(n_, 0.5)))
                Q_ = np.vstack(ring_ + [c_[None]])
                _, dq_ = nearest_many(kd, Q_)
                Q_ = Q_[dq_ > hw + 1.6]                            # never on the road or the shoulder
                if st_idx is not None and len(Q_):
                    Q_ = Q_[np.array([st_idx.edge_dist(float(a_), float(b_)) > 2.8 for a_, b_ in Q_], bool)]
                pad_p.append(Q_)
                pad_z.append(np.full(len(Q_), zf))
            # parking lots / lay-bys: flat at the height of the road beside them, outline + interior points only
            # (no rings around them: on a hillside those made terraces)
            n_lot_ = 0
            lot_polys_ = []
            for b_ in col_["lots"]:
                F_ = np.asarray(b_["poly"], float)
                if len(F_) < 3:
                    continue
                if any(abs(lt_["P"].mean(0) - F_.mean(0)).max() < 3.0 for lt_ in (S_st or {}).get("lots") or ()):
                    continue                                      # part of the one-piece network (its own ground)
                _, dmin_ = nearest_many(kd, F_)
                c_ = F_.mean(0)
                if dmin_.min() > 60.0 and (st_idx is None or st_idx.query(float(c_[0]), float(c_[1]), 3)[1] > 60.0):
                    continue
                x0_, y0_ = F_.min(0)
                x1_, y1_ = F_.max(0)
                # densify the outline and fill the inside every 3 m
                ol_ = []
                for k_ in range(len(F_)):
                    a_, b_ = F_[k_], F_[(k_ + 1) % len(F_)]
                    m_ = max(1, int(np.hypot(*(b_ - a_)) / 3.0))
                    ol_ += [a_ + (b_ - a_) * t_ / m_ for t_ in range(m_)]
                gx_, gy_ = np.meshgrid(np.arange(x0_ + 1.5, x1_, 3.0), np.arange(y0_ + 1.5, y1_, 3.0))
                G_ = np.c_[gx_.ravel(), gy_.ravel()]
                if len(G_):
                    G_ = G_[_DB.points_in_poly(G_[:, 0], G_[:, 1], F_)]
                Q_ = np.vstack([np.array(ol_), G_]) if len(G_) else np.array(ol_)
                qi_, dq_ = nearest_many(kd, Q_)
                zt_ = zr[qi_]
                if st_idx is not None:
                    # a lot beside a side street (or with its own parking aisles) is level with that street, not
                    # with the loop road: the aisles are open-world streets at the solved street height
                    qs_ = [st_idx.query(float(a_), float(b2_), 3) for a_, b2_ in Q_]
                    ks_ = np.array([k_ if k_ is not None else -1 for k_, _ in qs_])
                    ds_ = np.array([d_ for _, d_ in qs_])
                    use_ = (ks_ >= 0) & (ds_ - S_st["shw"][np.maximum(ks_, 0)] < dq_ - hw)
                    zt_ = np.where(use_, S_st["sz"][np.maximum(ks_, 0)], zt_)
                if np.median(np.abs(zfun(Q_) - zt_)) > 4.0:
                    continue                                      # a lot up on a hill, not beside the road
                ok_ = dq_ > hw + 0.8
                pad_p.append(Q_[ok_])
                pad_z.append(zt_[ok_] - 0.03)
                lot_polys_.append(F_)
                n_lot_ += 1
            if n_lot_:
                log("parking lots / lay-bys levelled to the road: %d" % n_lot_)
            if TC.T.get("town_extras"):
                import town_extras as _TE
                rp_, rz_, rpoly_ = _TE.roundabout_pads(det_prep["elements"], det_prep["to_local"],
                                                       lambda a_, b2_: kd.find((a_, b2_, 0.0))[1:], x, y, zr, hw)
                if len(rp_):
                    pad_p.append(rp_)
                    pad_z.append(rz_)
                    lot_polys_ += rpoly_
                    log("roundabouts: %d levelled (%d terrain points)" % (len(rpoly_), len(rp_)))
            if pad_p:
                pad_p, pad_z = np.vstack(pad_p), np.concatenate(pad_z)
                # pad points replace any terrain point closer than 1.5 m (no slivers / folds)
                kdp_ = kdtree.KDTree(len(pad_p))
                for k_, (a_, b2_) in enumerate(pad_p):
                    kdp_.insert((float(a_), float(b2_), 0.0), k_)
                kdp_.balance()
                dd_ = np.array([kdp_.find((float(a_), float(b2_), 0.0))[2] for a_, b2_ in pts])
                is_ring = np.arange(len(pts)) < len(ring)            # road-side rows (shoulder, verge) stay
                # (the street rows stay too: a lot levelled beside a street wiped them out, and big terrain
                # triangles then spanned the junction with grass 0.3 m over the asphalt)
                far_ = (dd_ > 1.5) | (is_ring & (dd_ > 0.5)) | st_row
                for F_ in lot_polys_:                                # no original ground point inside a lot
                    far_ &= ~_DB.points_in_poly(pts[:, 0], pts[:, 1], F_) | is_ring | st_row
                pts, zp = np.vstack([pts[far_], pad_p]), np.r_[zp[far_], pad_z]
                st_row = np.r_[st_row[far_], np.zeros(len(pad_p), bool)]
                log("house pads: %d buildings on levelled plots (%d terrain points)" % (len(blds), len(pad_p)))
        except Exception as e:  # noqa
            log("house pads skipped:", e)

    rail = det_prep.get("railway") if det_prep is not None else None
    if rail and rail["tracks"]:
        import railway as _RW
        if S_st is not None and S_st.get("net") is not None:
            import roadnet as _NR
            _RW.pin_streets(rail, lambda P_: _NR.field_at(S_st, P_), lambda P_: _NR.surface(S_st, P_) + _NR.LIFT, log=log,
                            S=S_st)
        rp_, rz_ = _RW.terrain_points(rail, lambda P_: nearest_many(kd, P_), hw)
        if len(rp_):
            kdr_ = kdtree.KDTree(len(rp_))
            for k_, (a_, b_) in enumerate(rp_):
                kdr_.insert((float(a_), float(b_), 0.0), k_)
            kdr_.balance()
            far_ = np.array([kdr_.find((float(a_), float(b_), 0.0))[2] > 2.0 for a_, b_ in pts]) | st_row
            pts, zp = np.vstack([pts[far_], rp_]), np.r_[zp[far_], rz_]
            st_row = np.r_[st_row[far_], np.zeros(len(rp_), bool)]
            log("railway: %d terrain points along the bed" % len(rp_))
    if st_idx is not None:
        # last pass: nothing but the streets' own rows (and the loop road's) inside a street corridor - lot, pad
        # and railway points there poked through the asphalt
        keep_set_ = {(round(float(a_), 3), round(float(b_), 3)) for a_, b_ in np.vstack([srow_p, ring])}
        row_set_ = {(round(float(a_), 3), round(float(b_), 3)) for a_, b_ in srow_p}
        on28_, ed_ = on_streets_(pts, 2.8)
        is_row_ = np.array([(round(float(a_), 3), round(float(b_), 3)) in row_set_ for a_, b_ in pts], bool)
        is_keep_ = np.array([(round(float(a_), 3), round(float(b_), 3)) in keep_set_ for a_, b_ in pts], bool)
        bad_ = on28_ & ~is_keep_
        if NET_ is None:
            bad_ |= _ST.in_pads(S_st, pts) & ~is_row_
        # the loop road's verge rows where a side street crosses its verge: they sat at the verge's height, up
        # to half a metre over the street (Csingeri ut); the street's own rows take over there
        il_, pdl_ = nearest_many(kd, pts)
        bad_ |= is_keep_ & ~is_row_ & (ed_ < 0.3) & (pdl_ - hwv[il_] > 1.0)
        if NET_ is None:
            for c_, R_ in S_st.get("rb_all", ()):                  # levelled roundabouts keep their pads
                bad_ &= np.hypot(pts[:, 0] - c_[0], pts[:, 1] - c_[1]) > R_ + 12.0
        pts, zp = pts[~bad_], zp[~bad_]
        log("open streets: %d more terrain points cleared from the street corridors" % int(bad_.sum()))
    if S_st is not None and S_st.get("rbs") and S_st.get("net") is None:
        # under every roundabout only its own ground: outline at the surface, a grid 8 cm under it (the loop's
        # verge rows, street rows, lot and pad points inside made grass poke through and left gaps)
        import roundabouts as _RB
        inside_ = _RB.in_outline(S_st, pts, margin=0.6)
        rp_, rz_ = _RB.terrain_points(S_st, loop_z_ if "loop_z_" in dir() else None)
        pts, zp = np.vstack([pts[~inside_], rp_]), np.r_[zp[~inside_], rz_]
        log("roundabouts: %d terrain points replaced by %d under the rings" % (int(inside_.sum()), len(rp_)))
    if st_idx is not None:
        # guard: no ground point on a street may stand above its surface (a stray verge / lot point 0.3 m over the
        # asphalt poked through it beside a roundabout's splitter island)
        if NET_ is not None:
            on_ = np.nonzero(NET_.field_at(S_st, pts) < 0.2)[0]
        else:
            ed_ = np.array([st_idx.edge_dist(float(a_), float(b_)) for a_, b_ in pts])
            on_ = np.nonzero(ed_ < 0.3)[0]
        if len(on_):
            # NaN where no street surface reaches: left
            cap_ = NET_.surface(S_st, pts[on_]) if NET_ is not None else _ST.surface_z(S_st, pts[on_])
            if "loop_z_" in dir():
                zl_, de_ = loop_z_(pts[on_])
                wb_ = _ST.own_level(S_st, pts[on_], cap_, zl_, de_, _ST.loop_w(de_))
                cap_ = cap_ * (1 - wb_) + (np.asarray(zl_) - 0.03) * wb_
            ok_ = np.isfinite(cap_)
            cap_ = cap_ + np.where(NET_.field_at(S_st, pts[on_]) > 0.1, NET_.EDGE_LOW, 0.0) if NET_ is not None else cap_
            hi_ = ok_ & (zp[on_] > cap_ + 0.005)
            mx_ = float((zp[on_] - cap_)[hi_].max()) if hi_.any() else 0.0
            zp[on_[hi_]] = cap_[hi_]
            log("terrain: %d ground points on streets lowered under the asphalt (up to %.2f m)" % (int(hi_.sum()), mx_))
    if st_idx is not None and NET_ is not None:
        # beside a kerb the ground rises / falls gently (a verge, lot or house-plot point 0.7 m over the street right
        # beside it stood over the asphalt's edge)
        b3_, _ = on_streets_(pts, 3.0)
        fb_ = NET_.field_at(S_st, pts)
        k_b = np.nonzero(b3_ & (fb_ > 0.31) & (fb_ < 3.0))[0]
        if len(k_b):
            capb_ = NET_.surface(S_st, pts[k_b])
            zl_, de_ = loop_z_(pts[k_b])
            wb_ = _ST.own_level(S_st, pts[k_b], capb_, zl_, de_, _ST.loop_w(de_))
            capb_ = capb_ * (1 - wb_) + (np.asarray(zl_) - 0.03) * wb_
            z_old_ = zp[k_b].copy()
            z_new_ = np.clip(z_old_, capb_ - 0.05 - 0.6 * fb_[k_b], capb_ + 0.02 + 0.35 * fb_[k_b])
            z_new_ = np.where(np.isfinite(z_new_), z_new_, z_old_)
            zp[k_b] = z_new_
            log("terrain: %d ground points beside the kerbs eased (up to %.2f m)" % (
                int((np.abs(z_new_ - z_old_) > 0.01).sum()), float(np.abs(z_new_ - z_old_).max())))
        # the loop's own edge inside a roundabout (the network's surface lies there): under the asphalt
        in_rb_b_ = np.zeros(N, bool)
        for rb_ in S_rb.get("rbs") or ():
            if rb_.get("loop_run") is not None:
                in_rb_b_[rb_["loop_run"]] = True
        edge_b_ = ~in_rb_b_ & (np.roll(in_rb_b_, 1) | np.roll(in_rb_b_, -1))
        dz_b_ = np.where(in_rb_b_, 0.12, np.where(edge_b_, 0.02, 0.0))
        zb = np.r_[zr - dz_b_, zr - dz_b_]
        if S_rb.get("rbs"):
            pts, zp = _RB.island_ground(S_rb, pts, zp, log=log)
    WAT = None
    if TC.T.get("water") and det_prep is not None:
        # lakes and streams (water.py): their beds in the ground, before it is triangulated
        try:
            import water as _WT
            elw_ = {}
            for fn_ in ("loop_osm.json", "osm_area.json"):
                for e_ in (load_json(os.path.join(CACHE_DIR, fn_)) or {}).get("elements", []):
                    elw_.setdefault((e_["type"], e_["id"]), e_)
            Pw_, Zw_ = np.vstack([bnd, pts]), np.r_[zb, zp]
            kdw_ = kdtree.KDTree(len(Pw_))
            for k_, (a_, b_) in enumerate(Pw_):
                kdw_.insert((float(a_), float(b_), 0.0), k_)
            kdw_.balance()

            def zg_(P_):
                out_ = np.empty(len(P_))
                for k_, (a_, b_) in enumerate(np.asarray(P_, float)):
                    nb_ = kdw_.find_n((float(a_), float(b_), 0.0), 4)
                    w_ = np.array([1.0 / max(q_[2], 0.3) ** 2 for q_ in nb_])
                    out_[k_] = float((Zw_[[q_[1] for q_ in nb_]] * w_).sum() / w_.sum())
                return out_
            railP_ = np.vstack([t_["P"] for t_ in rail["tracks"]]) if rail and rail["tracks"] else np.zeros((0, 2))
            kdrl_ = kdtree.KDTree(max(1, len(railP_)))
            for k_, p_ in enumerate(railP_):
                kdrl_.insert((float(p_[0]), float(p_[1]), 0.0), k_)
            kdrl_.balance()

            def E_w(P_):
                P_ = np.asarray(P_, float).reshape(-1, 2)
                il_, dl_ = nearest_many(kd, P_)
                e_ = dl_ - hwv[il_] - 0.9
                if S_st is not None and S_st.get("net") is not None:
                    import roadnet as _NW
                    e_ = np.minimum(e_, _NW.field_at(S_st, P_))
                if len(railP_):
                    e_ = np.minimum(e_, np.array([kdrl_.find((float(a_), float(b_), 0.0))[2] for a_, b_ in P_]) - 3.2)
                return e_
            kdst_ = None
            if S_st and S_st["ways"]:
                kdst_ = kdtree.KDTree(len(S_st["sx"]))
                for k_, (a_, b_) in enumerate(zip(S_st["sx"], S_st["sy"])):
                    kdst_.insert((float(a_), float(b_), 0.0), k_)
                kdst_.balance()

            def rd_w(P_):
                P_ = np.asarray(P_, float).reshape(-1, 2)
                d_ = nearest_many(kd, P_)[1]
                if kdst_ is not None:
                    d_ = np.minimum(d_, np.array([kdst_.find((float(a_), float(b_), 0.0))[2] for a_, b_ in P_]))
                return d_

            def inside_w(P_):
                P_ = np.asarray(P_, float).reshape(-1, 2)
                return (nearest_many(kd, P_)[1] < TERRAIN_RADIUS - 35.0) | np.asarray(in_region(P_), bool)
            WAT = _WT.prepare(list(elw_.values()), det_prep["to_local"], inside_w, zg_, E_w, rd_w, log=log)
            wp_, wz_, wk_ = _WT.terrain(WAT, pts, log=log)
            pts, zp = np.vstack([pts[wk_], wp_]), np.r_[zp[wk_], wz_]
        except Exception as e:  # noqa
            import traceback
            log("water skipped:", e)
            traceback.print_exc()
            WAT = None
    if TC.T.get("big_lake") and TC.T.get("water") and det_prep is not None:      # the Balaton's shore line in the ground (bal_lake.py)
        try:
            import bal_lake as _BL
            pts, zp = _BL.terrain(pts, zp, E_w, inside_w, WAT, log=log)
        except Exception as e:  # noqa
            import traceback
            log("Balaton shore skipped:", e)
            traceback.print_exc()
    if S_st and S_st.get("decks"):
        import bridges_auto as _BA
        pts, zp = _BA.clamp_terrain(S_st, pts, zp, log=log)
    if det_prep is not None and (det_prep.get("railway") or {}).get("tracks"):
        try:
            import railway as _RW

            def rail_free_(P_):                                      # (level crossings keep the street's ground, the loop its own)
                f_ = nearest_many(kd, P_)[1] < hw + 3.0
                if S_st is not None and S_st.get("net") is not None:
                    import roadnet as _NR2
                    f_ = f_ | (_NR2.field_at(S_st, P_) < 2.8)
                return f_
            zp = _RW.clear_bed(det_prep["railway"], pts, zp, rail_free_, log=log)
        except Exception as e:  # noqa
            import traceback
            log("railway bed skipped:", e)
            traceback.print_exc()
    for att_ in range(4):
        allp = np.vstack([bnd, pts])
        if loop_deck.any():
            zb[zb_deck_[0]] = zb_deck_[1]                 # (v101: a loop deck span's edges: the ground under it)
            # ... and points added since (the street network's rows follow the loop's height: green cones up to the
            # deck, Burger King's bridge): no ground beside or under a span higher than the land there
            gi_, gd_ = nearest_many(kd, pts)
            gk_ = np.nonzero(loop_deck[gi_] & (gd_ < hw + 25.0))[0]
            if len(gk_):
                gq_, ge_ = nearest_many(kd_fl, pts[gk_])
                gw_ = 1.0 - smoothstep((ge_ - hw) / BLEND_DIST)
                gz_ = dem_at(pts[gk_, 0], pts[gk_, 1]) * (1 - gw_) + zr[fl_idx[gq_]] * gw_
                gz_ = np.minimum(gz_, zr[gi_[gk_]] - 1.15 - 0.4)
                gh_ = zp[gk_] > gz_ + 0.4
                zp[gk_[gh_]] = gz_[gh_]
                log("loop deck spans: %d later ground points beside and under them brought down too" % int(gh_.sum()))
        allz = np.r_[zb, zp]
        log("triangulating %d points ..." % len(allp))
        t0 = time.time()
        # (v101: no road edge in the ground under a loop deck span: it cut the road below and left holes at its edge)
        edges = [(o_ + i, o_ + (i + 1) % N) for o_ in (0, N) for i in range(N) if not (loop_deck[i] and loop_deck[(i + 1) % N])]
        verts2d = [Vector(p) for p in allp.tolist()]
        ov, oe, of, orig_v, _, _ = delaunay_2d_cdt(verts2d, edges, [], 0, 1e-4)
        log("  CDT done in %.1f s: %d verts, %d faces" % (time.time() - t0, len(ov), len(of)))

        ov = np.array([(v[0], v[1]) for v in ov], dtype=np.float64)
        first = np.array([o[0] if len(o) else -1 for o in orig_v], dtype=np.int64)
        tri = np.array(of, dtype=np.int64)
        if tri.ndim != 2 or tri.shape[1] != 3:
            raise RuntimeError("unexpected CDT output")
        vz = np.where(first >= 0, allz[np.maximum(first, 0)], 0.0)
        new_v = np.nonzero(first < 0)[0]
        if len(new_v):
            # vertices the triangulation made itself (where constraint edges cross): the height of the nearest input
            # point, never 0 (a vertex at 0 m was a 226 m deep spike and dragged the scene base to 0)
            kdv_ = kdtree.KDTree(len(allp))
            for k_, (a_, b_) in enumerate(allp):
                kdv_.insert((float(a_), float(b_), 0.0), k_)
            kdv_.balance()
            for v_ in new_v:
                vz[v_] = allz[kdv_.find((float(ov[v_][0]), float(ov[v_][1]), 0.0))[1]]
            log("terrain: %d vertices made by the triangulation, heights from their nearest points" % len(new_v))
        if st_idx is None or NET_ is None or att_ == 3:
            break
        # does any ground stand over the streets' asphalt? (sampled at every vertex and triangle of the network)
        from mathutils.bvhtree import BVHTree as _BVH
        V2_, F2_ = S_st["net"]["V2"], S_st["net"]["F"]
        Qc_ = np.vstack([V2_, V2_[F2_].mean(1), NET_.rim_points(S_st, -0.16, 0.6), NET_.rim_points(S_st, -0.05, 0.35)])
        fc_ = NET_.field_at(S_st, Qc_)
        Qc_ = Qc_[fc_ < -0.03]
        e_t = np.maximum.reduce([np.hypot(*(ov[tri[:, a_]] - ov[tri[:, b_]]).T) for a_, b_ in ((0, 1), (1, 2), (2, 0))])
        near_t_ = NET_.field_at(S_st, ov[tri].mean(1)) < 8.0
        t_ok_ = near_t_ & (e_t < 4.0 * TERRAIN_GRID)
        bvh_t_ = _BVH.FromPolygons(np.c_[ov, vz].tolist(), tri[t_ok_].tolist())
        za_ = NET_.surface(S_st, Qc_) + NET_.LIFT
        zl_, de_ = loop_z_(Qc_)
        wb_ = _ST.own_level(S_st, Qc_, za_, zl_, de_, _ST.loop_w(de_))
        za_ = za_ * (1 - wb_) + np.asarray(zl_) * wb_
        zt_ = np.full(len(Qc_), -1e9)
        for q_ in range(len(Qc_)):
            h_ = bvh_t_.ray_cast((float(Qc_[q_, 0]), float(Qc_[q_, 1]), 5000.0), (0.0, 0.0, -1.0))
            if h_[0] is not None:
                zt_[q_] = h_[0].z
        over_ = np.nonzero(zt_ > za_ - 0.02)[0]
        if not len(over_):
            log("terrain: no ground over the streets' asphalt (checked at %d points)" % len(Qc_))
            break
        _, fi_ = np.unique(np.floor(Qc_[over_] / 0.45).astype(np.int64), axis=0, return_index=True)
        add_ = over_[fi_]
        log("terrain: ground over the streets' asphalt at %d of %d points (up to %.2f m): %d points added under it" % (
            len(over_), len(Qc_), float((zt_ - za_)[over_].max()), len(add_)))
        pts = np.vstack([pts, Qc_[add_]])
        zp = np.r_[zp, za_[add_] - 0.17]

    P = ov[tri]                       # (K,3,2)
    cen = P.mean(axis=1)
    ci_all, cd = nearest_many(kd, cen)
    ci_all, cd = near_ground_(cen, ci_all, cd)          # (v101: the ground under a loop deck span is kept)
    all_b = (first[tri] < nB).all(axis=1) & (first[tri] >= 0).all(axis=1)
    if loop_deck.any():
        all_b &= ~(loop_deck[first[tri] % N] & (first[tri] >= 0) & (first[tri] < nB)).any(axis=1)
    inside_road = all_b & (cd < hw + 0.2)
    # nor any other ground triangle on the loop road's carriageway where the loop mesh lies (a roundabout's cut-row
    # points made a few lie flat in its surface: a line of grass flickered across the road at every loop roundabout)
    in_rb_t_ = np.zeros(N, bool)
    for rb_ in (((S_rb or {}).get("rbs") or ()) if "S_rb" in dir() else ()):
        if rb_.get("loop_run") is not None:
            in_rb_t_[rb_["loop_run"]] = True
    on_loop_t_ = (cd < hwv[ci_all] - 0.02) & ~in_rb_t_[ci_all]
    log("terrain: %d ground triangles on the loop road's carriageway dropped" % int((on_loop_t_ & ~inside_road).sum()))
    inside_road |= on_loop_t_
    far = (cd > TERRAIN_RADIUS) & ~in_region(cen)
    e1 =np.hypot(*(P[:, 1] - P[:, 0]).T)
    e2 = np.hypot(*(P[:, 2] - P[:, 1]).T)
    e3 = np.hypot(*(P[:, 0] - P[:, 2]).T)
    longe = np.maximum(np.maximum(e1, e2), e3) > 4.0 * TERRAIN_GRID
    keep = ~(inside_road | far | longe)
    if st_idx is not None and NET_ is not None:
        # no ground under the streets' asphalt (hidden, and solid twice over), except a rim under its edge
        fv_ = NET_.field_at(S_st, ov)
        under_ = (fv_[tri] < -0.20).all(axis=1)
        # ... and asphalt over every part of it: a triangle across a narrow wedge of grass has its corners under the
        # asphalt on both sides (dropping it left holes in the ground at the tips of splitter islands)
        ku_ = np.nonzero(under_)[0]
        bc_ = np.array([(a_, b_, 10 - a_ - b_) for a_ in range(0, 11) for b_ in range(0, 11 - a_)], float) / 10.0
        for c0_ in range(0, len(ku_), 20000):
            kk_ = ku_[c0_:c0_ + 20000]
            Qs_ = np.einsum("ij,kjl->kil", bc_, ov[tri[kk_]])
            fm_ = NET_.field_at(S_st, Qs_.reshape(-1, 2)).reshape(len(kk_), -1).max(1)
            under_[kk_[fm_ > -0.06]] = False
        log("terrain: %d triangles hidden under the streets' asphalt dropped" % int((under_ & keep).sum()))
        keep &= ~under_
    tri = tri[keep]
    P = P[keep]
    cdk = cd[keep]
    cik = ci_all[keep]
    area2 = ((P[:, 1, 0] - P[:, 0, 0]) * (P[:, 2, 1] - P[:, 0, 1]) -
             (P[:, 2, 0] - P[:, 0, 0]) * (P[:, 1, 1] - P[:, 0, 1]))
    flip = area2 < 0
    tri[flip] = tri[flip][:, [0, 2, 1]]
    okt = np.abs(area2) > 1e-6
    tri = tri[okt]
    cdk = cdk[okt]
    cik = cik[okt]
    log("terrain triangles kept: %d" % len(tri))

    stage("terrain classes")
    # ---- terrain surface classes: 0 grass, 1 forest, 2 rock
    V3 = np.c_[ov, vz][tri]                                   # (K,3,3), real elevations
    cen = V3.mean(axis=1)
    e_a, e_b = V3[:, 1] - V3[:, 0], V3[:, 2] - V3[:, 0]
    crs = np.cross(e_a, e_b)
    slope = np.degrees(np.arccos(np.clip(np.abs(crs[:, 2]) / (np.linalg.norm(crs, axis=1) + 1e-12), 0, 1)))
    slope = slope + 2.5 * np.sin(cen[:, 0] * 0.011) * np.sin(cen[:, 1] * 0.013)   # break up the contour line
    if st_idx is not None and NET_ is not None:
        # beside a street the ground is grass however steep a short bank is (specks of rock behind the kerbs)
        slope = np.where(NET_.field_at(S_st, cen[:, :2]) < 4.0, np.minimum(slope, 12.0), slope)
    if WAT is not None:
        import water as _WT
        slope = np.where(_WT.bank(WAT, cen[:, :2]), np.minimum(slope, 12.0), slope)     # shores and banks are green
    tcls = np.zeros(len(tri), np.int8)
    forest_frac = 0.0
    if lu is not None:
        tcls = np.zeros(len(tri), np.int64)
        lcls, lforest = landuse_build.classify(lu, cen[:, :2], cdk, hw, VERGE_M)
        tcls[:] = lcls
        # mown verge in front of the forest: 3-12 m and changing along the road and per side (Street View 2024:
        # 2-3 m in the deep forest at km 3.3 / 8.1, 6-10 m at km 5.3, wide meadow strips at km 2.7 / 6.7)
        side_ = np.sign((cen[:, 0] - x[cik]) * nx[cik] + (cen[:, 1] - y[cik]) * ny[cik])
        sb_s = s_arc[cik] + 5000.0 * (side_ > 0)
        nz = 0.5 + 0.5 * (0.55 * np.sin(2 * np.pi * sb_s / 430.0 + 1.1) + 0.45 * np.sin(2 * np.pi * sb_s / 1170.0 + 2.3))
        setback = FOREST_SETBACK - 1.0 + 9.0 * np.clip(nz, 0, 1) ** 2.2
        setback = np.where(twisty[cik], 1.6, setback)          # winding forest road: trees right at the verge
        inforest = lforest & (cdk > hw + setback)
        tcls[inforest] = 1
        far_edge = hw + max(b[1] for b in TREE_BANDS) + 10.0
        tcls[inforest & (cdk > far_edge)] = 3
        if S_st is not None and S_st.get("net") is not None and "tcd" in lu:
            # the touge: real woods with trees along it (elsewhere beyond the tree bands forest is a canopy texture)
            import touge as _TG
            tcd_f_ = lambda Q_: landuse_build.sample_raster(lu, lu["tcd"], Q_[:, 0], Q_[:, 1])          # noqa: E731
            tw_f_ = _TG.wood(S_st, cen[:, :2], tcd_f_, fmin=2.1)        # (grass up to the 2.5 m row of points)
            tcls[tw_f_] = 1
            cl_ = _TG.in_clearing(cen[:, :2])
            tcls[cl_] = landuse_build.IDX["terrain_meadow"]           # a clearing in the woods: meadow
            for x_, y_, r_ in _TG.clearings():                        # ... round a gravel yard
                tcls[np.hypot(cen[:, 0] - x_, cen[:, 1] - y_) < 0.62 * r_] = 2
            log("touge: %d terrain triangles are woodland floor along it" % int(tw_f_.sum()))
        if TC.T.get("wood_zones") and "tcd" in lu:
            # woods with real trees off the loop (trackcfg wood_zones: lat, lon, radius m - the spoil heap), where
            # the 10 m tree cover says wood; elsewhere that far out the forest is only the canopy texture
            n_wz_ = 0
            for la_, lo_, r_ in TC.T["wood_zones"]:
                zx_, zy_ = to_m.transform(lo_, la_)
                inz_ = np.nonzero(np.hypot(cen[:, 0] - (zx_ - ox), cen[:, 1] - (zy_ - oy)) < r_)[0]
                if not len(inz_):
                    continue
                cov_ = landuse_build.sample_raster(lu, lu["tcd"], cen[inz_, 0], cen[inz_, 1]).astype(float)
                w_ = cov_ >= 30.0
                if st_idx is not None and NET_ is not None:
                    w_ &= NET_.field_at(S_st, cen[inz_, :2]) > 2.1          # (grass beside the tracks)
                tcls[inz_[w_]] = 1
                n_wz_ += int(w_.sum())
            log("wood zones: %d terrain triangles are woodland floor with trees" % n_wz_)
        if TC.T.get("wood_corridors") and "tcd" in lu:
            # the same along the line corridors' roads (east_corridor.json: 7308, 73115, road 8 to Herend ...):
            # real trees within `band` m of the roads where the tree cover says wood, not in the villages
            from PIL import Image as _ImW, ImageDraw as _DrW
            wc_ = TC.T["wood_corridors"]
            band_, cl_ = float(wc_.get("band", 200.0)), 10.0
            bx0_, by0_ = float(cen[:, 0].min()) - 10, float(cen[:, 1].min()) - 10
            Wb_, Hb_ = int((float(cen[:, 0].max()) - bx0_) / cl_) + 2, int((float(cen[:, 1].max()) - by0_) / cl_) + 2
            imw_ = _ImW.new("L", (Wb_, Hb_), 0)
            drw_ = _DrW.Draw(imw_)
            circ_w_ = []
            for fn_ in wc_.get("files", ()):
                d_ = load_json(os.path.join(CACHE_DIR, fn_)) or {}
                for l_ in d_.get("lines") or ():
                    l_ = np.asarray(l_, float)
                    a_, b_ = to_m.transform(l_[:, 0], l_[:, 1])
                    drw_.line([((xa_ - ox - bx0_) / cl_, (ya_ - oy - by0_) / cl_) for xa_, ya_ in zip(a_, b_)], fill=255,
                              width=int(2 * band_ / cl_))
                for lo_, la_, r_ in d_.get("circles") or ():
                    a_, b_ = to_m.transform(lo_, la_)
                    circ_w_.append((a_ - ox, b_ - oy, r_))
            if wc_.get("rural_streets") and S_st is not None:
                # every country road of the open world (rural_ways, the corridors' roads between the villages): the
                # Tosok - Padrag road, 7309 above Padrag had one row of trees each side where one side is a wood
                # and the other a wheat field (the driver, v79)
                n_rs_ = 0
                for w_ in S_st["ways"]:
                    if not w_.get("rural") or len(w_["P"]) < 2:
                        continue
                    P_ = np.asarray(w_["P"], float)
                    drw_.line([((xa_ - bx0_) / cl_, (ya_ - by0_) / cl_) for xa_, ya_ in P_], fill=255,
                              width=int(2 * band_ / cl_))
                    n_rs_ += 1
                log("wood corridors: %d country road pieces get the woods of the tree cover beside them" % n_rs_)
            mw_ = np.asarray(imw_) > 0
            ci_ = np.clip(((cen[:, 0] - bx0_) / cl_).astype(np.int64), 0, Wb_ - 1)
            ri_ = np.clip(((cen[:, 1] - by0_) / cl_).astype(np.int64), 0, Hb_ - 1)
            inw_ = mw_[ri_, ci_]
            for cx_, cy_, r_ in circ_w_:
                inw_ &= np.hypot(cen[:, 0] - cx_, cen[:, 1] - cy_) > r_
            k_w_ = np.nonzero(inw_ & (tcls != 1))[0]
            if len(k_w_):
                cov_ = landuse_build.sample_raster(lu, lu["tcd"], cen[k_w_, 0], cen[k_w_, 1]).astype(float)
                w_ = cov_ >= 30.0
                if st_idx is not None and NET_ is not None:
                    w_ &= NET_.field_at(S_st, cen[k_w_, :2]) > 2.1
                tcls[k_w_[w_]] = 1
                log("wood corridors: %d terrain triangles along the corridor roads are woodland floor with trees" %
                    int(w_.sum()))
        forest_frac = float(inforest.mean())
        log("land use within 300 m of the road: %s" % ", ".join(
            "%s %.1f%%" % kv for kv in landuse_build.stats(lu, cen[:, :2], cdk, 300.0).items()))
    elif forest_provider is not None:
        try:
            rings = forest_provider(min(lon_c), min(lat_c), max(lon_c), max(lat_c))
            fx0, fy0 = float(cen[:, 0].min()) - 50, float(cen[:, 1].min()) - 50
            fx1, fy1 = float(cen[:, 0].max()) + 50, float(cen[:, 1].max()) + 50
            fmask = rasterize_forest(rings, to_m, ox, oy, fx0, fy0, fx1, fy1, FOREST_RES)
            ix = np.clip(((cen[:, 0] - fx0) / FOREST_RES).astype(int), 0, fmask.shape[1] - 1)
            iy = np.clip(((cen[:, 1] - fy0) / FOREST_RES).astype(int), 0, fmask.shape[0] - 1)
            inforest = fmask[iy, ix] & (cdk > hw + FOREST_SETBACK)
            tcls[inforest] = 1
            far_edge = hw + max(b[1] for b in TREE_BANDS) + 10.0          # beyond the last tree band
            tcls[inforest & (cdk > far_edge)] = 3                        # distant forest: canopy texture
            forest_frac = float(inforest.mean())
        except Exception as e:  # noqa
            log("WARNING: forest data unavailable (%s) - terrain will be grass/rock only" % e)
    if rail and rail["tracks"]:
        A_ = np.vstack([t_["P"] for t_ in rail["tracks"]])
        bb_ = (cen[:, 0] > A_[:, 0].min() - 10) & (cen[:, 0] < A_[:, 0].max() + 10) & \
              (cen[:, 1] > A_[:, 1].min() - 10) & (cen[:, 1] < A_[:, 1].max() + 10)
        cand_ = np.nonzero(bb_ & np.isin(tcls, [1, 3]))[0]
        if len(cand_):
            import railway as _RW
            m_ = _RW.near_rail_mask(rail, cen[cand_, 0], cen[cand_, 1], 7.0)
            tcls[cand_[m_]] = 0                                   # the line is kept clear of trees
    log("terrain slope percentiles (deg): p50 %.1f  p90 %.1f  p97 %.1f  p99 %.1f" %
        tuple(np.percentile(slope, [50, 90, 97, 99])))
    rock_from = hw + (DITCH_FROM + DITCH_WIDTH + 0.7 if ditch is not None else 1.0)   # ditch banks stay grass
    steep = (slope > ROCK_SLOPE) & (cdk > rock_from)
    if lu is not None:
        # with the real land use known: bare rock only where OSM maps it (quarries, rock) or on true cliffs
        # away from the road; the steep banks next to the road (cuts / fills of the road profile) stay green
        raw_c, _ = landuse_build.sample(lu, cen[:, 0], cen[:, 1])
        if S_st is not None and S_st.get("ways"):
            # the elevation data's 30 m steps in the gardens of the towns and villages are no cliffs: grass there
            g_ = [np.floor(w_["P"] / 20.0).astype(np.int64) for w_ in S_st["ways"] if w_.get("town")]
            if g_:
                c_ = np.unique(np.vstack(g_), axis=0)
                d_ = np.array([(a_, b_) for a_ in range(-3, 4) for b_ in range(-3, 4)], np.int64)
                k_ = (c_[:, None] + d_[None]).reshape(-1, 2) + 2 ** 20
                k_ = np.unique(k_[:, 0] * 2 ** 21 + k_[:, 1])
                q_ = np.floor(cen[:, :2] / 20.0).astype(np.int64) + 2 ** 20
                steep &= ~(np.isin(q_[:, 0] * 2 ** 21 + q_[:, 1], k_) & (raw_c != landuse.BARE))
        cliff = steep & ((raw_c == landuse.BARE) | ((slope > 30.0) & (cdk > hw + BLEND_DIST + 5.0)))
        bank = steep & ~cliff
        tcls[bank & (tcls >= 4)] = landuse_build.IDX["terrain_meadow"]   # no crops on a 25 degree bank
        tcls[cliff] = 2
        if loop_deck.any():                                          # v101: grass under the loop's own bridge, no crops
            di_ = np.nonzero(loop_deck)[0]
            dk_ = np.nonzero((tcls >= 4) & (cen[:, 0] > x[di_].min() - 20) & (cen[:, 0] < x[di_].max() + 20) &
                             (cen[:, 1] > y[di_].min() - 20) & (cen[:, 1] < y[di_].max() + 20))[0]
            if len(dk_):
                dd_ = np.hypot(cen[dk_, 0][:, None] - x[di_][None], cen[dk_, 1][:, None] - y[di_][None]).min(1)
                tcls[dk_[dd_ < hw + 9.0]] = 0
        for dx_, dy_, dr_ in (S_st or {}).get("over_loop") or ():    # v101: the banks of a bridge over the loop are grass
            tcls[(slope > 9.0) & ((tcls >= 4) | (tcls == 2)) &
                 (np.hypot(cen[:, 0] - dx_, cen[:, 1] - dy_) < dr_ + 45.0)] = 0
        for d_ in (S_st or {}).get("decks") or ():                   # ... and every other bridge's: no bare rock on its banks
            Pd_ = np.asarray(d_["P"], float)
            dr_ = 0.5 * float(np.hypot(*(Pd_[-1] - Pd_[0]))) + 60.0
            tcls[(tcls == 2) & (raw_c != landuse.BARE) &
                 (np.hypot(cen[:, 0] - Pd_[:, 0].mean(), cen[:, 1] - Pd_[:, 1].mean()) < dr_)] = 0
    else:
        tcls[steep] = 2
    if WAT is not None and lu is not None:
        bed_ = _WT.bed(WAT, cen[:, :2])
        tcls[_WT.in_water(WAT, cen[:, :2], 0.3) & np.isin(tcls, [1, 3])] = landuse_build.IDX["terrain_meadow"]
        tcls[bed_] = 1                                                # mud under the water (no 3D grass through it)
        log("water: %d ground triangles are lake and stream beds" % int(bed_.sum()))
    if lu is not None and TC.T.get("big_lake"):                       # mud under the lake
        import bal_lake as _BL
        tcls = _BL.classes(tcls, cen)
    PAVE_IDX = (landuse_build.BASE + len(landuse_build.MATS)) if lu is not None else None
    if PAVE_IDX is not None and det_prep is not None and TC.T.get("city_centres"):
        # town centre (Ajka Belvaros): the ground within 8 m of the buildings is paved (forecourts, pavements,
        # courtyards, the square) instead of lawn
        try:
            import detail_build as _DB2
            from PIL import Image as _Im, ImageDraw as _Dr, ImageFilter as _Fl
            blds_ = _DB2.collect(det_prep["elements"], det_prep["to_local"])["buildings"]
            n_pave_ = 0
            for la_, lo_, r_ in TC.T["city_centres"]:
                ccx_, ccy_ = det_prep["to_local"](np.array([lo_]), np.array([la_]))
                ccx_, ccy_ = float(ccx_[0]), float(ccy_[0])
                res_ = 2.0
                x0_, y0_ = ccx_ - r_, ccy_ - r_
                n_ = int(2 * r_ / res_) + 1
                im_ = _Im.new("L", (n_, n_), 0)
                dr_ = _Dr.Draw(im_)
                for b_ in blds_:
                    F_ = (np.asarray(b_["poly"], float) - [x0_, y0_]) / res_
                    if len(F_) >= 3 and F_.min() > -50 and F_.max() < n_ + 50:
                        dr_.polygon([tuple(q_) for q_ in F_], fill=255)
                m_ = np.asarray(im_.filter(_Fl.MaxFilter(9))) > 0
                ix_ = ((cen[:, 0] - x0_) / res_).astype(np.int64)
                iy_ = ((cen[:, 1] - y0_) / res_).astype(np.int64)
                sel_ = (ix_ >= 0) & (ix_ < n_) & (iy_ >= 0) & (iy_ < n_) & (tcls == 0) & \
                    (np.hypot(cen[:, 0] - ccx_, cen[:, 1] - ccy_) < r_)
                sel_[sel_] = m_[iy_[sel_], ix_[sel_]]
                tcls[sel_] = PAVE_IDX
                n_pave_ += int(sel_.sum())
            log("town centre paving: %d terrain triangles" % n_pave_)
        except Exception as e:  # noqa
            log("town centre paving skipped:", e)
    log("terrain surfaces: grass %.0f %%, forest floor %.0f %%, distant canopy %.0f %%, rock %.1f %%, "
        "meadow / crops %.0f %% (of triangles)" %
        (100 * (tcls == 0).mean(), 100 * (tcls == 1).mean(), 100 * (tcls == 3).mean(), 100 * (tcls == 2).mean(),
         100 * (tcls >= 4).mean()))

    base = math.floor(min(float(vz[np.unique(tri)].min()), float(zr.min())))
    if TC.T.get("world_base") is not None:
        # merged map: every region drops the same height from Z (Ajka v85 / Bakony v29: 145 m), so they meet
        base = int(TC.T["world_base"])
    log("elevation base removed from Z: %d m" % base)

    stage("Blender scene")
    # ---- 6. Blender scene
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    def material(name, rgba, rough=0.9):
        mt = bpy.data.materials.new(name)
        mt.diffuse_color = rgba
        try:
            mt.use_nodes = True
            bsdf = mt.node_tree.nodes.get("Principled BSDF")
            if bsdf:
                bsdf.inputs["Base Color"].default_value = rgba
                bsdf.inputs["Roughness"].default_value = rough
        except Exception:
            pass
        return mt

    # road material: albedo + normal map (real image files so they carry over to KS Editor)
    sys.path.insert(0, HERE)
    import road_textures
    diff_p = os.path.join(TEX_DIR, "road_diff.png")
    nrm_p = os.path.join(TEX_DIR, "road_nrm.png")
    import photo_tex
    have_photos = os.path.isdir(os.path.join(photo_tex.PH, "asphalt_track"))     # run fetch_assets.py first
    if REGEN_TEXTURES or not (os.path.exists(diff_p) and os.path.exists(nrm_p)):
        if have_photos:
            log("building road texture from the photo scan ...")
            photo_tex.make_road(TEX_DIR, ROAD_WIDTH, TEX_ROAD_LEN, markings=ROAD_MARKINGS)
        else:
            log("generating procedural road textures (no photo assets found) ...")
            road_textures.make_road_textures(TEX_DIR, ROAD_WIDTH, TEX_ROAD_LEN, markings=ROAD_MARKINGS)
    mat_road = material("road_asphalt", (0.12, 0.12, 0.12, 1), rough=0.82)
    nt = mat_road.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    img_d = bpy.data.images.load(diff_p, check_existing=True)
    img_n = bpy.data.images.load(nrm_p, check_existing=True)
    img_n.colorspace_settings.name = "Non-Color"
    tex_d = nt.nodes.new("ShaderNodeTexImage")
    tex_d.image = img_d
    tex_d.location = (-600, 200)
    tex_n = nt.nodes.new("ShaderNodeTexImage")
    tex_n.image = img_n
    tex_n.location = (-600, -150)
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 1.0
    nmap.location = (-250, -150)
    nt.links.new(tex_d.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    rough_p = os.path.join(TEX_DIR, "road_rough.png")
    if os.path.exists(rough_p):
        img_r = bpy.data.images.load(rough_p, check_existing=True)
        img_r.colorspace_settings.name = "Non-Color"
        tex_r = nt.nodes.new("ShaderNodeTexImage")
        tex_r.image = img_r
        tex_r.location = (-600, -500)
        nt.links.new(tex_r.outputs["Color"], bsdf.inputs["Roughness"])
    for nm_, val in (("Specular IOR Level", 0.25), ("Specular", 0.25)):
        if nm_ in bsdf.inputs:
            bsdf.inputs[nm_].default_value = val
            break
    mat_road.diffuse_color = (0.12, 0.12, 0.12, 1)

    # terrain materials: grass / forest floor / rock, each with albedo + normal map
    import terrain_textures
    tdir = TEX_DIR
    need = [os.path.join(tdir, "%s_%s.png" % (n, k)) for n in ("grass", "forest", "rock", "canopy") for k in ("diff", "nrm")]
    if REGEN_TEXTURES or not all(os.path.exists(p) for p in need):
        if have_photos:
            log("building ground textures from the photo scans ...")
            photo_tex.make_ground(tdir)
        else:
            log("generating procedural terrain textures (about 2 minutes) ...")
            terrain_textures.make_terrain_textures(tdir)

    def pbr_material(name, key, avg, rough, spec):
        mt = material(name, avg, rough=rough)
        ntree = mt.node_tree
        b = ntree.nodes.get("Principled BSDF")
        im_d = bpy.data.images.load(os.path.join(tdir, key + "_diff.png"), check_existing=True)
        im_n = bpy.data.images.load(os.path.join(tdir, key + "_nrm.png"), check_existing=True)
        im_n.colorspace_settings.name = "Non-Color"
        td = ntree.nodes.new("ShaderNodeTexImage")
        td.image = im_d
        td.location = (-600, 200)
        tn = ntree.nodes.new("ShaderNodeTexImage")
        tn.image = im_n
        tn.location = (-600, -150)
        nm = ntree.nodes.new("ShaderNodeNormalMap")
        nm.location = (-250, -150)
        ntree.links.new(td.outputs["Color"], b.inputs["Base Color"])
        ntree.links.new(tn.outputs["Color"], nm.inputs["Color"])
        ntree.links.new(nm.outputs["Normal"], b.inputs["Normal"])
        for nm_ in ("Specular IOR Level", "Specular"):
            if nm_ in b.inputs:
                b.inputs[nm_].default_value = spec
                break
        return mt

    terrain_mats = [
        pbr_material("terrain_grass", "grass", (0.16, 0.28, 0.08, 1), 0.95, 0.15),
        pbr_material("terrain_forest", "forest", (0.14, 0.10, 0.06, 1), 0.95, 0.10),
        pbr_material("terrain_rock", "rock", (0.38, 0.36, 0.32, 1), 0.80, 0.25),
        pbr_material("terrain_canopy", "canopy", (0.10, 0.17, 0.06, 1), 0.95, 0.10),
    ]
    lu_kn5_mats = {}
    if lu is not None:
        import landuse_textures
        landuse_textures.ensure(tdir)
        for m_ in landuse_build.MATS:
            terrain_mats.append(pbr_material(m_, m_, (0.3, 0.3, 0.15, 1), 0.95, 0.10))
            lu_kn5_mats[m_] = ("ksPerPixelNM", m_ + "_diff", m_ + "_nrm", K5_NM_PROPS(0.26, 0.22, 0.02, 10.0), False)
        # slot PAVE_IDX: town-centre paving (the concrete scan of the detail kit)
        terrain_mats.append(pbr_material("terrain_paving", "det_concrete", (0.5, 0.5, 0.48, 1), 0.85, 0.15))
        lu_kn5_mats["terrain_paving"] = ("ksPerPixelNM", "det_concrete_diff", "det_concrete_nrm",
                                         K5_NM_PROPS(0.30, 0.27, 0.04, 12.0), False)

    kn5_records, kn5_dummies = [], []          # plain-array copies of everything exported, for the .kn5 writer

    def make_obj(name, V, F, uv_vertex=None, uv_loop=None, mat=None, smooth=False, mats=None, face_mat=None):
        me = bpy.data.meshes.new(name)
        V_, F_ = np.asarray(V, np.float32).reshape(-1, 3), np.asarray(F, np.int32)
        if F_.ndim == 2 and len(F_):                         # (arrays, not Python lists: from_pydata took GBs)
            nc_ = F_.shape[1]
            me.vertices.add(len(V_))
            me.vertices.foreach_set("co", V_.ravel())
            me.loops.add(F_.size)
            me.loops.foreach_set("vertex_index", F_.ravel())
            me.polygons.add(len(F_))
            me.polygons.foreach_set("loop_start", np.arange(0, F_.size, nc_, dtype=np.int32))
            me.polygons.foreach_set("use_smooth", np.zeros(len(F_), bool))
            me.update(calc_edges=True)
        else:
            me.from_pydata(V_.tolist(), [], F_.tolist())
            me.update()
        if uv_vertex is not None or uv_loop is not None:
            uvl = me.uv_layers.new(name="UVMap")
            arr = uv_loop if uv_loop is not None else uv_vertex[F.ravel()]
            uvl.data.foreach_set("uv", arr.astype(np.float32).ravel())
        if mat:
            me.materials.append(mat)
        if mats:
            for mm in mats:
                me.materials.append(mm)
            if face_mat is not None:
                me.polygons.foreach_set("material_index", face_mat.astype(np.int32))
        if smooth:
            try:
                me.shade_smooth()
            except Exception:
                for p in me.polygons:
                    p.use_smooth = True
        ob = bpy.data.objects.new(name, me)
        scene.collection.objects.link(ob)
        if uv_vertex is not None:
            kn5_records.append(dict(name=name, V=np.asarray(V, dtype=np.float64), F=np.asarray(F, dtype=np.int32),
                                    UV=np.asarray(uv_vertex, dtype=np.float64),
                                    mats=[mm.name for mm in ([mat] if mat else (mats or []))], face_mat=face_mat))
        return ob

    exp_objs = []

    # road chunks. Country roads without edge lines (trackcfg "plain_refs", outside the towns) get the second
    # road texture: centre dashes only, more worn
    per = max(2, int(CHUNK_ROAD_M / step))
    zrb = zr - base
    # level crossings on the loop road outside the street network (Kolontar, Devecser): the road rises to the rail
    # tops over the last 2-4 m (the street network has its own, with the flangeways: railway.apply_surface)
    rail_ = det_prep.get("railway") if det_prep is not None else None
    if rail_ and rail_["tracks"]:
        import railway as _RWl
        n_x_ = 0
        for t_ in rail_["tracks"]:
            xl_ = t_.get("xloop")
            if xl_ is None or not xl_.any() or t_.get("lifted"):
                continue
            e_ = np.diff(np.r_[0, xl_.astype(int), 0])
            for a_, b_ in zip(np.nonzero(e_ == 1)[0], np.nonzero(e_ == -1)[0]):      # each run of crossing samples
                m_ = (a_ + b_ - 1) // 2
                c_ = t_["P"][m_]
                if region and bool(in_region(c_[None])[0]):
                    continue
                i_ = kd.find((float(c_[0]), float(c_[1]), 0.0))[1]
                rd_ = t_["P"][min(m_ + 2, len(t_["P"]) - 1)] - t_["P"][max(m_ - 2, 0)]
                rd_ = rd_ / max(np.linalg.norm(rd_), 1e-9)
                rn_ = np.array([-rd_[1], rd_[0]])
                ii_ = (i_ + np.arange(-6, 7)) % N
                u_ = np.abs((np.c_[x[ii_], y[ii_]] - c_) @ rn_)
                tt_ = np.clip((_RWl.XING_REACH - u_) / (_RWl.XING_REACH - _RWl.XING_FLAT), 0, 1)
                zrb[ii_] += _RWl.XING_RISE * tt_ * tt_ * (3 - 2 * tt_)          # (2 m samples: the ramps only)
                w_ = np.clip(1.0 - np.abs(t_["s"] - t_["s"][m_]) / 12.0, 0, 1)
                t_["z"] = t_["z"] + _RWl.XING_RISE * w_ * w_ * (3 - 2 * w_)
                n_x_ += 1
        if n_x_:
            log("railway: %d level crossings on the loop road raised to the rail tops" % n_x_)
    plain = np.zeros(N, bool)
    mat_road_b = None
    lvl_ = None
    try:                                              # v103: paint_plan.py: 0 no lines, 1 the centre line, 2 all
        import paint_plan as _PP
        if _PP.on():
            lvl_ = _PP.level_line(np.c_[x, y], ref_at)
            kk_ = int(60.0 / step)
            sh_ = [np.convolve(np.r_[(lvl_ == v_)[-kk_:], lvl_ == v_, (lvl_ == v_)[:kk_]].astype(float), np.ones(2 * kk_ + 1), mode="same")[kk_:-kk_] for v_ in (0, 1, 2)]
            lvl_ = np.argmax(sh_, axis=0)
            log("road surface: the loop's lines: none %.1f km, centre line %.1f km, all %.1f km" % tuple((lvl_ == v_).sum() * step / 1000 for v_ in (0, 1, 2)))
    except Exception as e:  # noqa
        log("paint plan skipped:", e)
        lvl_ = None
    if TC.T.get("plain_refs") or lvl_ is not None:
        plain = np.array([r_ in (TC.T.get("plain_refs") or ()) for r_ in ref_at])
        if lvl_ is not None:
            plain = lvl_ == 1
        elif det_prep is not None and det_prep.get("town") is not None:
            plain &= ~det_prep["town"]
        kk_ = int(60.0 / step)                               # no flicker: runs shorter than 120 m follow their surroundings
        sm_ = np.convolve(np.r_[plain[-kk_:], plain, plain[:kk_]].astype(float), np.ones(2 * kk_ + 1) / (2 * kk_ + 1),
                          mode="same")[kk_:-kk_]
        plain = sm_ > 0.5
        if plain.any():
            if not os.path.exists(os.path.join(tdir, "roadb_diff.png")):
                photo_tex.make_road(tdir, 6.4, TEX_ROAD_LEN, seed=11, markings=True, edge_lines=False, centre_line=True,
                                        name="roadb", worn=0.15)
            mat_road_b = pbr_material("road_asphalt_b", "roadb", (0.12, 0.12, 0.12, 1), 0.82, 0.25)
            lu_kn5_mats["road_asphalt_b"] = ("ksPerPixelNM", "roadb_diff", "roadb_nrm", K5_NM_PROPS(0.30, 0.30, 0.10, 20.0), False)
            log("road surface: %.1f km without edge lines (%s)" % (plain.sum() * step / 1000, ", ".join(TC.T.get("plain_refs") or ("paint_plan",))))
    # round a roundabout the loop road has no centre line and no baked edge lines (the ring's own lines are painted
    # on top by city.rings, broken at every arm): plain asphalt there
    kind = plain.astype(int)
    mat_road_r = None
    on_ring = np.zeros(N, bool)
    for c_, R_, arc_ in loop_rings:
        on_ring |= arc_
    if lvl_ is not None:
        on_ring |= lvl_ == 0
    if on_ring.any():
        if not os.path.exists(os.path.join(tdir, "roadr_diff.png")):
            photo_tex.make_road(tdir, ROAD_WIDTH, TEX_ROAD_LEN, seed=13, markings=False, centre_line=False,
                                edge_lines=False, name="roadr")
        mat_road_r = pbr_material("road_asphalt_r", "roadr", (0.12, 0.12, 0.12, 1), 0.82, 0.25)
        lu_kn5_mats["road_asphalt_r"] = ("ksPerPixelNM", "roadr_diff", "roadr_nrm", K5_NM_PROPS(0.30, 0.30, 0.10, 20.0), False)
        kind[on_ring] = 2
        log("road surface: %d samples round roundabouts without painted lines" % int(on_ring.sum()))
    # where the loop runs round a roundabout the roundabout's own mesh takes over: the loop road ends at its cut row
    # (shared with the roundabout's mouth), and so do its shoulders, sidewalks and kerbs
    in_rb = np.zeros(N, bool)
    for rb_ in ((S_rb or {}).get("rbs") or ()):
        if rb_.get("loop_run") is not None:
            in_rb[rb_["loop_run"]] = True
    pieces = []                                              # (i0, i1, kind) with i1 exclusive
    i0 = 0
    while i0 < N:
        i1 = i0 + 1
        while i1 < N and kind[i1] == kind[i0] and i1 - i0 < per:
            i1 += 1
        pieces.append((i0, i1, int(kind[i0])))
        i0 = i1
    nchunk = len(pieces)
    for c, (i0, i1, pl_) in enumerate(pieces):
        ids = np.arange(i0, i1 + 1)      # last quad uses sample i1 (wraps to 0 on the final chunk)
        wi = ids % N
        k = len(ids)
        V = np.empty((2 * k, 3))
        V[0::2, 0], V[0::2, 1], V[0::2, 2] = Rx[wi], Ry[wi], zrb[wi]
        V[1::2, 0], V[1::2, 1], V[1::2, 2] = Lx[wi], Ly[wi], zrb[wi]
        a = np.arange(k - 1) * 2
        F = np.c_[a, a + 2, a + 3, a + 1]       # R_i, R_i+1, L_i+1, L_i  -> normal +Z
        F = F[~(in_rb[wi[:-1]] | in_rb[wi[1:]])]
        if not len(F):
            continue
        sa = np.r_[s_arc, length][ids]                  # true arc length so dashes stay continuous
        sv = sa / TEX_ROAD_LEN - math.floor(sa[0] / TEX_ROAD_LEN)
        UV = np.empty((2 * k, 2))
        UV[0::2, 0], UV[0::2, 1] = 0.0, sv
        UV[1::2, 0], UV[1::2, 1] = 1.0, sv
        mat_ = mat_road_r if (pl_ == 2 and mat_road_r) else mat_road_b if (pl_ == 1 and mat_road_b) else mat_road
        exp_objs.append(make_obj(phys_name(c, "ROAD"), V, F, uv_vertex=UV, mat=mat_))
    log("road: %d chunk(s)" % nchunk)

    # terrain chunks
    Vt = np.c_[ov, vz - base]
    # (v100) smooth borders between the materials: the drawn triangles are cut along them; Vt, tri, tcls stay as they are
    Vd, trid, tclsd, srcd = Vt, tri, tcls, np.arange(len(tri))
    if TC.T.get("smooth_borders", True):
        import classcut as _CC
        fix_ = (tcls == 2) | ((tcls == PAVE_IDX) if PAVE_IDX is not None else False)
        if WAT is not None and lu is not None:
            fix_ = fix_ | bed_
        Vd, trid, tclsd, srcd = _CC.cut(Vt, tri, tcls, fix_)
        log("ground borders smoothed: %d -> %d triangles" % (len(tri), len(trid)))
    cell = np.floor(Vt[tri].mean(axis=1)[:, :2] / CHUNK_TERRAIN_M).astype(np.int64)[srcd]
    keys, inv = np.unique(cell, axis=0, return_inverse=True)
    inv = inv.ravel()
    nt = 0
    n_far = 0
    near_tris = 0
    st_near = np.zeros(len(tri), bool)
    if st_idx is not None:
        # open world: the ground within ~25 m of every street is solid too (you can leave the street)
        kd_st = kdtree.KDTree(len(S_st["sx"]))
        for k_, (a_, b_) in enumerate(zip(S_st["sx"], S_st["sy"])):
            kd_st.insert((float(a_), float(b_), 0.0), k_)
        kd_st.balance()
        cen2_ = Vt[tri].mean(axis=1)[:, :2]
        si_, sd_ = nearest_many(kd_st, cen2_)
        st_near = sd_ < S_st["shw"][si_] + 25.0
        if S_st.get("net") is not None:                      # and round the car parks set back from the streets
            import roadnet as _NETs
            st_near |= _NETs.field_at(S_st, cen2_) < 10.5
        log("open streets: %d terrain triangles made solid along the streets" % int((st_near & (cdk >= PHYSICS_DIST)).sum()))
    for ci in range(len(keys)):
        sel_all = np.where(inv == ci)[0]
        near = (cdk[srcd[sel_all]] < PHYSICS_DIST) | st_near[srcd[sel_all]]
        # terrain close to the road is collision geometry (NNGRASS); the rest is only drawn (TERRAIN_nnn).
        # Real tracks keep collision at ~170k triangles, so the far terrain must not be physics.
        for part, is_phys in ((sel_all[near], True), (sel_all[~near], False)):
            if len(part) == 0:
                continue
            f = trid[part]
            used, loc = np.unique(f, return_inverse=True)
            V = Vd[used]
            F = loc.reshape(-1, 3)
            UV = V[:, :2] / TEX_TERRAIN
            if is_phys:
                nm = phys_name(nt, "GRASS")
                nt += 1
                near_tris += len(part)
            else:
                nm = "TERRAIN_%03d" % n_far
                n_far += 1
            exp_objs.append(make_obj(nm, V, F, uv_vertex=UV, mats=terrain_mats, face_mat=tclsd[part], smooth=True))
    log("terrain: %d collision chunk(s) (%d triangles within %.0f m of the road), %d visual-only chunk(s)" %
        (nt, near_tris, PHYSICS_DIST, n_far))

    # merged map: where this region's terrain lies (trackcfg "footprint_out"), for the regions that defer to it
    if TC.T.get("footprint_out"):
        try:
            save_footprint(os.path.join(CACHE_DIR, "terrain_footprint.npz"), Vt[:, :2], log=log)
        except Exception as e:  # noqa
            log("footprint skipped:", e)

    stage("horizon")
    # ---- the hills on the horizon (trackcfg "backdrop_km": Somló, the Kab-hegy, the Bakony ridges): a coarse ground
    #      mesh out to that radius, drawn only, cut away under the built terrain and sunk below its edge
    if TC.T.get("backdrop_km"):
        try:
            R_bd = float(TC.T["backdrop_km"]) * 1000.0
            cx_bd, cy_bd = float(x.min() + x.max()) / 2, float(y.min() + y.max()) / 2
            lo_bd, la_bd = to_ll.transform(np.array([cx_bd - R_bd, cx_bd + R_bd]) + ox, np.array([cy_bd - R_bd, cy_bd + R_bd]) + oy)
            dem_bd = TerrariumDem(min(lo_bd), min(la_bd), max(lo_bd), max(la_bd), 11, os.path.join(CACHE_DIR, "dem"))
            st_bd = 180.0
            gx_bd = np.arange(cx_bd - R_bd, cx_bd + R_bd + 1.0, st_bd)
            gy_bd = np.arange(cy_bd - R_bd, cy_bd + R_bd + 1.0, st_bd)
            GX_, GY_ = np.meshgrid(gx_bd, gy_bd)
            lo_g, la_g = to_ll.transform(GX_.ravel() + ox, GY_.ravel() + oy)
            Zb_ = np.asarray(dem_bd.sample(np.asarray(lo_g), np.asarray(la_g)), float) - base
            Pb_ = np.c_[GX_.ravel(), GY_.ravel()]
            # covered: ground of this region, or another region's built ground (trackcfg "backdrop_cut": cell masks of it)
            from mathutils.bvhtree import BVHTree as _BVHb
            bvh_bd = _BVHb.FromPolygons(Vt.tolist(), tri.tolist(), all_triangles=True)
            top_bd = float(Vt[:, 2].max()) + 50.0
            nx_, ny_ = len(gx_bd), len(gy_bd)

            def cover_bd(Q_):
                """(on built ground, the height of this region's)"""
                z_ = np.full(len(Q_), np.nan)
                k_ = ((Q_ > Vt[:, :2].min(0)) & (Q_ < Vt[:, :2].max(0))).all(1)
                if TC.T.get("seam"):                         # (what the seam cuts off is no ground of this region)
                    sm_ = TC.T["seam"]
                    xs_ = float(to_m.transform(sm_["lon"], (sm_["lat_from"] + sm_["lat_to"]) / 2)[0]) - ox
                    y0_, y1_ = (float(to_m.transform(sm_["lon"], sm_[q_])[1]) - oy for q_ in ("lat_from", "lat_to"))
                    k_ &= ~((Q_[:, 1] >= y0_) & (Q_[:, 1] <= y1_) & ((Q_[:, 0] > xs_) if sm_.get("keep", "west") == "west" else (Q_[:, 0] < xs_)))
                for j_ in np.nonzero(k_)[0]:
                    h_ = bvh_bd.ray_cast((float(Q_[j_, 0]), float(Q_[j_, 1]), top_bd), (0.0, 0.0, -1.0))[0]
                    if h_ is not None:
                        z_[j_] = h_[2]
                c_ = ~np.isnan(z_)
                for bm_, bx_, by_, bc2_, bz_ in masks_bd:
                    i_ = np.floor((Q_ - (bx_, by_)) / bc2_).astype(int)
                    o_ = (i_ >= 0).all(1) & (i_[:, 0] < bm_.shape[1]) & (i_[:, 1] < bm_.shape[0])
                    c_[o_] |= bm_[i_[o_, 1], i_[o_, 0]]
                    if bz_ is not None:
                        z_[o_] = np.fmin(z_[o_], bz_[i_[o_, 1], i_[o_, 0]])
                return c_, z_
            masks_bd = []
            for bc_ in TC.T.get("backdrop_cut") or ():
                zc_f = os.path.join(HERE, bc_)
                if not os.path.exists(zc_f):
                    log("backdrop cut %s missing" % bc_)
                    continue
                zc_ = np.load(zc_f)
                masks_bd.append((zc_["mask"], float(zc_["x0"]), float(zc_["y0"]), float(zc_["cell"]), zc_["z"] if "z" in zc_ else None))
            inside_, _ = cover_bd(Pb_)
            near_ = inside_.reshape(ny_, nx_).copy()
            for _ in range(2):                       # (two cells beyond the edge of the built terrain)
                p_ = np.pad(near_, 1)
                near_ = p_[1:-1, 1:-1] | p_[:-2, 1:-1] | p_[2:, 1:-1] | p_[1:-1, :-2] | p_[1:-1, 2:]
            outr_ = np.hypot(Pb_[:, 0] - cx_bd, Pb_[:, 1] - cy_bd) > R_bd
            ii_ = np.arange(nx_ * ny_).reshape(ny_, nx_)
            # the cells by the built terrain in 30 m pieces: those that lie on it are left out, whatever the coarse
            # ground says there (in one 180 m piece a hill beyond the edge covered the valley with its road and trees)
            K_ = 6
            cellq_ = near_[:-1, :-1] | near_[:-1, 1:] | near_[1:, 1:] | near_[1:, :-1]
            cj_, ci2_ = np.nonzero(cellq_)
            f_ = np.arange(K_ + 1)
            uq_, fi_ = np.unique(((cj_[:, None, None] * K_ + f_[:, None]) * (nx_ * K_ + 1) + ci2_[:, None, None] * K_ + f_[None, :]).ravel(), return_inverse=True)
            fi_ = fi_.reshape(len(cj_), K_ + 1, K_ + 1)
            fj_, fx_ = uq_ // (nx_ * K_ + 1), uq_ % (nx_ * K_ + 1)
            Pf_ = np.c_[gx_bd[0] + fx_ * st_bd / K_, gy_bd[0] + fj_ * st_bd / K_]
            cf_, zf_own = cover_bd(Pf_)
            Zg_ = Zb_.reshape(ny_, nx_)
            jj_, xx_ = np.minimum(fj_ // K_, ny_ - 2), np.minimum(fx_ // K_, nx_ - 2)
            v_, u_ = fj_ / K_ - jj_, fx_ / K_ - xx_
            Zf_ = (Zg_[jj_, xx_] * (1 - u_) + Zg_[jj_, xx_ + 1] * u_) * (1 - v_) + (Zg_[jj_ + 1, xx_] * (1 - u_) + Zg_[jj_ + 1, xx_ + 1] * u_) * v_
            # a point on the ground between covered ones counts as covered too (the gap a road leaves)
            fm_ = np.zeros((ny_ * K_ + 3, nx_ * K_ + 3), bool)
            fm_[fj_ + 1, fx_ + 1] = cf_
            cn_ = fm_.copy()
            for _ in range(2):
                n4_ = cn_[:-2, 1:-1].astype(int) + cn_[2:, 1:-1] + cn_[1:-1, :-2] + cn_[1:-1, 2:]
                cn_[1:-1, 1:-1] |= n4_ >= 3
            cf_ = cn_[fj_ + 1, fx_ + 1]
            # the built ground's height runs out into the coarse one over 240 m: no gap under its edge, no step
            df_ = np.full(fm_.shape, np.nan)
            df_[fj_ + 1, fx_ + 1] = np.where(cf_, zf_own - 0.8 - Zf_, np.nan)
            wf_ = np.where(np.isnan(df_), 0.0, 1.0)
            df_ = np.nan_to_num(df_)
            for pn_ in range(8):
                k1_, kn_ = (wf_ > 0).astype(float), np.zeros(wf_.shape)
                s1_ = np.zeros(wf_.shape)
                for ay_, ax_ in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                    s1_ += np.roll(df_ * k1_, (ay_, ax_), (0, 1))
                    kn_ += np.roll(k1_, (ay_, ax_), (0, 1))
                nw_ = (k1_ == 0) & (kn_ > 0)
                df_[nw_] = s1_[nw_] / kn_[nw_]
                q_ = 1.0 - (pn_ + 1) / 9.0
                wf_[nw_] = q_ * q_ * (3 - 2 * q_)
            ce_ = np.pad(cellq_, 1)                          # (on the rim of the fine pieces: the coarse ground's height)
            rim_ = np.zeros(len(fj_), bool)
            for aj_, ax_ in ((0, 0), (0, -1), (-1, 0), (-1, -1)):
                cj2_ = np.where(fj_ % K_ == 0, fj_ // K_ + aj_, fj_ // K_)
                cx2_ = np.where(fx_ % K_ == 0, fx_ // K_ + ax_, fx_ // K_)
                rim_ |= ~ce_[np.clip(cj2_ + 1, 0, ce_.shape[0] - 1), np.clip(cx2_ + 1, 0, ce_.shape[1] - 1)]
            Zf_ = Zf_ + np.where(rim_, 0.0, (df_ * wf_)[fj_ + 1, fx_ + 1])
            del bvh_bd
            n0_ = len(Pb_)
            Pb_ = np.vstack([Pb_, Pf_])
            Zb_ = np.r_[Zb_, Zf_]
            a0_, a1_, a2_, a3_ = (fi_[:, :-1, :-1].ravel(), fi_[:, :-1, 1:].ravel(), fi_[:, 1:, 1:].ravel(), fi_[:, 1:, :-1].ravel())
            # out: a piece that has two or more of its corners on the built ground; its neighbours reach under the edge
            kp_ = cf_[a0_].astype(int) + cf_[a1_] + cf_[a2_] + cf_[a3_] <= 2
            a0_, a1_, a2_, a3_ = a0_[kp_] + n0_, a1_[kp_] + n0_, a2_[kp_] + n0_, a3_[kp_] + n0_
            Ff_ = np.r_[np.c_[a0_, a1_, a2_], np.c_[a0_, a2_, a3_]]
            log("backdrop: %d of %d pieces by the built terrain kept" % (int(kp_.sum()), len(kp_)))
            kc_ = ~cellq_.ravel()
            q0, q1, q2, q3 = ii_[:-1, :-1].ravel()[kc_], ii_[:-1, 1:].ravel()[kc_], ii_[1:, 1:].ravel()[kc_], ii_[1:, :-1].ravel()[kc_]
            Fb_ = np.r_[np.c_[q0, q1, q2], np.c_[q0, q2, q3]]
            Fb_ = Fb_[~outr_[Fb_].any(1)]
            nc_ = len(Fb_)
            Fb_ = np.r_[Fb_, Ff_]
            # forest on the hills and steep ground, fields on the plains
            zc_ = Zb_[Fb_].mean(1)
            sl_ = (Zb_[Fb_].max(1) - Zb_[Fb_].min(1)) / st_bd
            sl_[nc_:] = np.minimum(sl_[nc_:] * K_, 0.07)              # (the small pieces by the edge: their sunk side is no slope)
            zmed_ = float(np.median(Zb_[:n0_]))
            cls_bd = np.where((zc_ > zmed_ + 35.0) | (sl_ > 0.08), 3, 0)      # (3: canopy; the forest floor is near black)
            Vb_ = np.c_[Pb_, Zb_]
            cell_bd = np.floor(Vb_[Fb_].mean(1)[:, :2] / 8000.0).astype(np.int64)
            kb_, ib_ = np.unique(cell_bd, axis=0, return_inverse=True)
            ib_ = ib_.ravel()
            for ci_ in range(len(kb_)):
                part_ = np.nonzero(ib_ == ci_)[0]
                used_, loc_ = np.unique(Fb_[part_], return_inverse=True)
                V_ = Vb_[used_]
                exp_objs.append(make_obj("TERRAIN_FAR_%03d" % ci_, V_, loc_.reshape(-1, 3), uv_vertex=V_[:, :2] / TEX_TERRAIN,
                                         mats=terrain_mats, face_mat=cls_bd[part_], smooth=True))
            log("backdrop: %.0f km of hills round the map, %d triangles in %d chunk(s) (forest on %.0f %%)" % (
                R_bd / 1000, len(Fb_), len(kb_), 100 * float((cls_bd > 0).mean())))
        except Exception as e:  # noqa
            import traceback
            log("backdrop skipped:", e)
            traceback.print_exc()

    stage("houses and roadside detail")
    # ---- village and roadside detail on one stretch (OpenStreetMap; detail_build.py)
    extra_trees = []
    det_kn5_mats = {}
    side_road_xy = []                                  # side-road surfaces: the gravel shoulder stops there
    from mathutils.bvhtree import BVHTree as _BVH
    bvh_ground = _BVH.FromPolygons(Vt.tolist(), tri.tolist(), all_triangles=True)
    gz_top = float(Vt[:, 2].max()) + 50.0

    def ground_fn(px, py):
        hit = bvh_ground.ray_cast((float(px), float(py), gz_top), (0.0, 0.0, -1.0))
        if hit[0] is not None:
            return hit[0].z
        if S_st is not None and S_st.get("net") is not None:      # on the streets' asphalt: just under it
            import roadnet as _NETg
            q_ = np.array([[float(px), float(py)]])
            if _NETg.field_at(S_st, q_)[0] < 0.0:
                zs_ = float(_NETg.surface(S_st, q_)[0])
                zl_, de_ = loop_z_(q_)
                wl_ = float(_ST.own_level(S_st, q_, zs_, zl_, de_, _ST.loop_w(de_))[0])
                return zs_ * (1 - wl_) + (float(zl_[0]) - 0.03) * wl_ - base
        _, i_, _d = kd.find((float(px), float(py), 0.0))          # under the road: the road surface
        return float(zrb[i_])

    if DETAIL and det_prep is not None:
        try:
            import detail_textures
            t_det = time.time()
            stretch_mask, elements, to_local = det_prep["stretch_mask"], det_prep["elements"], det_prep["to_local"]
            sl = None
            ctx = dict(x=x, y=y, z=zrb, tx=tx, ty=ty, nx=nx, ny=ny, hw=hw, kd=kd, stretch_mask=stretch_mask,
                       town=det_prep.get("town"), twisty=twisty, hwv=hwv, s_arc=s_arc, road_kind=kind,
                       tex_road_len=TEX_ROAD_LEN,
                       house_colors=load_json(os.path.join(CACHE_DIR, "house_colors.json")) if HOUSE_COLOURS_FROM_PHOTOS else None, railway=det_prep.get("railway"), base=base,
                       landmarks=load_json(os.path.join(CACHE_DIR, "landmarks.json")),
                       town_extras=bool(TC.T.get("town_extras")), track_cfg=TC.T, streets=S_st, water=WAT, lu=lu,
                       near_loop=lambda P_: nearest_many(kd, np.asarray(P_, float)),
                       area_elements=((load_json(os.path.join(CACHE_DIR, "osm_area.json")) or {}).get("elements")
                                      if TC.T.get("town_extras") else None),
                       step=step, ground=ground_fn, to_local=to_local,
                       has_ground=lambda a_, b_: bvh_ground.ray_cast((a_, b_, gz_top), (0.0, 0.0, -1.0))[0] is not None,
                       ditch_out=(DITCH_FROM + DITCH_WIDTH) if ditch is not None else 0.0)
            ctx["city_centres"] = []
            for la_, lo_, r_ in TC.T.get("city_centres", ()):
                cx_, cy_ = to_local(np.array([lo_]), np.array([la_]))
                ctx["city_centres"].append((float(cx_[0]), float(cy_[0]), float(r_)))
            # the open roads' Mapillary objects and the surveyed guardrails (session mly-objektumok, v82)
            try:
                of_ = load_json(os.path.join(CACHE_DIR, "mly_open_features.json")) or []
                if of_:
                    ox_, oy_ = to_local(np.array([r_[1] for r_ in of_]), np.array([r_[2] for r_ in of_]))
                    ctx["mly_open"] = [(r_[0], float(a_), float(b_)) for r_, a_, b_ in zip(of_, np.ravel(ox_), np.ravel(oy_))]
                gr_ = load_json(os.path.join(CACHE_DIR, "mly_open_guardrails_visual.json")) or []
                sr_ = []
                for g_ in gr_:
                    (la0_, lo0_), (la1_, lo1_) = g_["start"], g_["end"]
                    a_ = np.ravel(to_local(np.array([lo0_]), np.array([la0_]))); b_ = np.ravel(to_local(np.array([lo1_]), np.array([la1_])))
                    for sd_ in (("bal", "jobb") if g_["side"] in ("both", "bal+jobb", "mindket") else (g_["side"],)):
                        sr_.append(((float(a_[0]), float(a_[1])), (float(b_[0]), float(b_[1])), sd_))
                if sr_:
                    ctx["survey_rails"] = sr_
                log("mapillary (open roads): %d objects, %d surveyed guardrail runs" % (len(ctx.get("mly_open", ())), len(sr_)))
            except Exception as e:  # noqa
                log("mapillary (open roads) skipped:", e)
            mly_feats = []
            mp = os.path.join(CACHE_DIR, "mly_loop_features.json")       # whole loop (mly_tiles.py)
            if not os.path.exists(mp):
                mp = os.path.join(CACHE_DIR, "mly_tile_features.json")
            if os.path.exists(mp):                    # Mapillary detections (decoded coverage tiles, CC BY-SA)
                for layer, value, ll in json.load(open(mp, encoding="utf-8")):
                    if value and ll:
                        mly_feats.append((value, ll[0], ll[1]))
            parts, extra_trees, notes, (sign_names, mly_keys) = detail_build.build(ctx, elements, mly_feats)
            import gc as _gc
            _gc.collect()
            detail_textures.make_all(sign_names)
            det_mats = detail_build.materials(sign_names, mly_keys)
            bl_det = {}
            for name, (dif, nrm) in det_mats.items():
                mt = material(name, (0.6, 0.6, 0.6, 1), rough=0.85)
                ntree = mt.node_tree
                b_ = ntree.nodes.get("Principled BSDF")
                td = ntree.nodes.new("ShaderNodeTexImage")
                td.image = bpy.data.images.load(os.path.join(TEX_DIR, dif + ".png"), check_existing=True)
                td.location = (-600, 200)
                ntree.links.new(td.outputs["Color"], b_.inputs["Base Color"])
                if nrm:
                    tn = ntree.nodes.new("ShaderNodeTexImage")
                    tn.image = bpy.data.images.load(os.path.join(TEX_DIR, nrm + ".png"), check_existing=True)
                    tn.image.colorspace_settings.name = "Non-Color"
                    tn.location = (-600, -150)
                    nm_ = ntree.nodes.new("ShaderNodeNormalMap")
                    ntree.links.new(tn.outputs["Color"], nm_.inputs["Color"])
                    ntree.links.new(nm_.outputs["Normal"], b_.inputs["Normal"])
                bl_det[name] = mt
                if name == "det_pothole" or name.startswith("det_fence_"):   # (cut out: the broken edge, the fence's gaps)
                    det_kn5_mats[name] = ("ksPerPixelAT", dif, None, K5_PP_PROPS(0.30, 0.30), True)
                    try:
                        mt.blend_method = "CLIP"
                        ntree.links.new(td.outputs["Alpha"], b_.inputs["Alpha"])
                    except Exception:  # noqa
                        pass
                    bl_det[name] = mt
                    continue
                if name in ("det_street", "det_street_old"):    # the street network: the loop road's own finish
                    b_.inputs["Roughness"].default_value = 0.82
                    for sp_ in ("Specular IOR Level", "Specular"):
                        if sp_ in b_.inputs:
                            b_.inputs[sp_].default_value = mat_road.node_tree.nodes.get("Principled BSDF").inputs[sp_].default_value
                            break
                    det_kn5_mats[name] = ("ksPerPixelNM", dif, nrm, K5_NM_PROPS(0.30, 0.30, 0.10, 20.0), False)
                elif name.startswith("det_car_"):              # the driver's cars: a bit of gloss on the paint
                    b_.inputs["Roughness"].default_value = 0.35
                    det_kn5_mats[name] = ("ksPerPixel", dif, None, [("ksAmbient", 0.32), ("ksDiffuse", 0.34), ("ksSpecular", 0.35),
                                                                   ("ksSpecularEXP", 40.0), ("ksEmissive", 0.0), ("ksAlphaRef", 0.0)], False)
                elif name == "det_water":
                    b_.inputs["Roughness"].default_value = 0.06
                    det_kn5_mats[name] = ("ksPerPixelNM", dif, nrm, K5_NM_PROPS(0.30, 0.25, 0.9, 90.0), False)
                elif nrm:
                    det_kn5_mats[name] = ("ksPerPixelNM", dif, nrm, K5_NM_PROPS(0.30, 0.27, 0.06, 20.0), False)
                else:
                    det_kn5_mats[name] = ("ksPerPixel", dif, None, K5_PP_PROPS(0.34, 0.32), False)
            n_wall = n_road = 0
            n_vis = {}
            for prt in parts:
                if prt["group"] == "phys":
                    nm_obj = phys_name(1000 + n_wall, "WALL")
                    n_wall += 1
                elif prt["group"] == "road":
                    nm_obj = phys_name(1000 + n_road, "ROAD")
                    n_road += 1
                    side_road_xy.append(np.asarray(prt["V"])[:, :2])
                else:
                    kk = prt["mat"][4:]
                    n_vis[kk] = n_vis.get(kk, 0) + 1
                    nm_obj = ("DETF_%s_%03d" if prt["group"] == "far" else "DET_%s_%03d") % (kk.upper(), n_vis[kk])
                # roundabout mouths on the loop road carry on its own (lined) materials
                mt_ = bl_det.get(prt["mat"]) or {"road_asphalt": mat_road, "road_asphalt_b": mat_road_b,
                                                 "road_asphalt_r": mat_road_r}.get(prt["mat"]) or bl_det["det_asphalt"]
                exp_objs.append(make_obj(nm_obj, prt["V"], prt["F"], uv_vertex=prt["UV"], mat=mt_))
            log("detail: %s | %d meshes (%d collision walls, %d side-road surfaces), %.0f s" % (
                ", ".join("%s %s" % (k, v) for k, v in notes.items()), len(parts), n_wall, n_road, time.time() - t_det))
        except Exception as e:  # noqa
            import traceback
            log("DETAIL step failed:", e)
            traceback.print_exc()

    stage("shoulders")
    # ---- pale limestone gravel shoulder along both road edges (shoulder.py)
    got_sh_ = None
    if SHOULDER and TC.T.get("shoulder", True):
        try:
            import shoulder as SH
            import kn5_writer as _K
            SH.make_textures(TEX_DIR)
            mat_sh = pbr_material("road_shoulder", "shoulder", (0.62, 0.58, 0.50, 1), 0.9, 0.15)
            lu_kn5_mats["road_shoulder"] = ("ksPerPixelNM", "shoulder_diff", "shoulder_nrm",
                                            K5_NM_PROPS(0.27, 0.24, 0.04, 12.0), False)
            sk = np.vstack(side_road_xy) if side_road_xy else None
            if sk is not None:
                _, ui_ = np.unique(np.floor(sk / 3.0).astype(np.int64), axis=0, return_index=True)
                sk = sk[ui_]
            tw_ = det_prep.get("town") if det_prep is not None else None
            nosh = twisty.copy() if tw_ is None else (tw_ | twisty)    # town kerbs / winding forest road: no gravel
            sm_sh = np.c_[~nosh & ~in_rb, ~nosh & ~in_rb]
            Vsh, Fsh, Ush, Ish = SH.ribbon(x, y, nx, ny, s_arc, hwv, zrb, ground_fn,
                                           lambda P_: nearest_many(kd, P_)[1], width=SHOULDER_W, skip_xy=sk,
                                           skip_r=6.0, side_mask=sm_sh)
            ch_ = Ish[Fsh[:, 0]] // per
            n_sh = 0
            for c_ in np.unique(ch_):
                f_ = Fsh[ch_ == c_]
                used_, loc_ = np.unique(f_, return_inverse=True)
                U_ = Ush[used_].copy()
                U_[:, 1] -= math.floor(U_[:, 1].min())
                exp_objs.append(make_obj("SHOULDER_%03d" % n_sh, Vsh[used_], loc_.reshape(-1, 3), uv_vertex=U_,
                                         mat=mat_sh))
                n_sh += 1
            log("shoulder: %.1f km of gravel strip (%d chunks)" % (len(Fsh) / 4 * step / 1000, n_sh))
            got_sh_ = (Vsh, Fsh, Ish)
            if SIDEWALKS and lu is not None:
                sm = np.zeros((N, 2), bool)
                for si_, side in enumerate((1.0, -1.0)):
                    pm = np.c_[x + side * nx * (hw + SIDEWALK_FROM + 0.7), y + side * ny * (hw + SIDEWALK_FROM + 0.7)]
                    sm[:, si_] = landuse_build.sample(lu, pm[:, 0], pm[:, 1])[0] == landuse.VILLAGE
                    if ditch is not None:
                        sm[:, si_] &= ~ditch[:, 1 if side > 0 else 0]
                    if tw_ is not None:
                        sm[:, si_] &= ~tw_
                Vsw, Fsw, Usw, Isw = SH.ribbon(x, y, nx, ny, s_arc, hw + SIDEWALK_FROM, zrb, ground_fn,
                                               lambda P_: nearest_many(kd, P_)[1], width=SIDEWALK_W, skip_xy=sk,
                                               skip_r=8.0, inner_on_road=False, side_mask=sm & ~in_rb[:, None], wobble=False)
                if len(Fsw):
                    Usw[:, 0] *= SIDEWALK_W / 2.71                       # concrete scan tile
                    Usw[:, 1] *= 4.0 / 2.71
                    ch_ = Isw[Fsw[:, 0]] // per
                    n_sw = 0
                    for c_ in np.unique(ch_):
                        f_ = Fsw[ch_ == c_]
                        used_, loc_ = np.unique(f_, return_inverse=True)
                        U_ = Usw[used_].copy()
                        U_[:, 1] -= math.floor(U_[:, 1].min())
                        exp_objs.append(make_obj("SIDEWALK_%03d" % n_sw, Vsw[used_], loc_.reshape(-1, 3), uv_vertex=U_,
                                                 mat=bl_det.get("det_concrete") if DETAIL and det_prep is not None and "bl_det" in dir() else mat_sh))
                        n_sw += 1
                    log("sidewalks: %.1f km in villages and towns" % (len(Fsw) / 4 * step / 1000))
            if tw_ is not None and tw_.any():
                # town: 2.2 m sidewalk on a 13 cm kerb right at the road edge
                Vk, Fk, Uk, Ik = SH.ribbon(x, y, nx, ny, s_arc, hwv + 0.12, zrb, ground_fn,
                                           lambda P_: nearest_many(kd, P_)[1], width=2.2, skip_xy=sk, skip_r=7.0,
                                           inner_on_road=False, side_mask=np.c_[tw_ & ~in_rb, tw_ & ~in_rb], wobble=False, lift=0.13)
                mat_k = bl_det.get("det_concrete", mat_sh) if "bl_det" in dir() else mat_sh
                if len(Fk):
                    Uk[:, 0] *= 2.2 / 2.71
                    Uk[:, 1] *= 4.0 / 2.71
                    # kerb face: road edge (road height) up to the sidewalk's inner edge
                    KV, KF, KU = [], [], []
                    mouth_ = [np.zeros(N, bool), np.zeros(N, bool)]
                    if S_st and S_st.get("net") is not None:           # v102: not across the mouth of a side road (3-9 cm of kerb lay there)
                        import roadnet as _NETk
                        for si_, side in enumerate((1.0, -1.0)):
                            mouth_[si_] = np.asarray(_NETk.field_at(S_st, np.c_[x + side * nx * (hwv + 0.6), y + side * ny * (hwv + 0.6)])) < 0.0
                    for si_, side in enumerate((1.0, -1.0)):
                        for i in range(N - 1):
                            if not (tw_[i] and tw_[i + 1]) or in_rb[i] or in_rb[i + 1]:
                                continue
                            if mouth_[si_][i] or mouth_[si_][i + 1]:
                                continue
                            o = len(KV)
                            for j in (i, i + 1):
                                ex, ey = x[j] + side * nx[j] * (hwv[j] + 0.12), y[j] + side * ny[j] * (hwv[j] + 0.12)
                                KV += [(ex, ey, zrb[j] - 0.02), (ex, ey, ground_fn(ex, ey) + 0.13)]
                                KU += [(s_arc[j] / 2.71 % 40, 0.0), (s_arc[j] / 2.71 % 40, 0.06)]
                            f = [(o, o + 2, o + 3), (o, o + 3, o + 1)]
                            KF += f if side > 0 else [(a_, c_, b_) for a_, b_, c_ in f]
                    ch_ = Ik[Fk[:, 0]] // per
                    for c_ in np.unique(ch_):
                        f_ = Fk[ch_ == c_]
                        used_, loc_ = np.unique(f_, return_inverse=True)
                        U_ = Uk[used_].copy()
                        U_[:, 1] -= math.floor(U_[:, 1].min())
                        exp_objs.append(make_obj("SIDEWALK_T%03d" % c_, Vk[used_], loc_.reshape(-1, 3), uv_vertex=U_,
                                                 mat=mat_k))
                    if KF:
                        exp_objs.append(make_obj("CURB_000", np.array(KV, float), np.array(KF, np.int64),
                                                 uv_vertex=np.array(KU, float), mat=mat_k))
                    log("town: %.1f km of kerbed sidewalk" % (len(Fk) / 4 * step / 1000))
        except Exception as e:  # noqa
            import traceback
            log("SHOULDER failed:", e)
            traceback.print_exc()

    try:
        # where no gravel runs along the edge (junctions, the approaches of roundabouts, towns, forest roads) the asphalt
        # has a side face of its own: 10-17 cm over the grass one saw through under it
        got_ = np.zeros((2, N), bool)
        if got_sh_ is not None and len(got_sh_[1]):
            q0_ = got_sh_[1].min(1)
            got_[(q0_ >= len(got_sh_[0]) // 2).astype(int), got_sh_[2][q0_]] = True
        for si_, sd_ in enumerate((1.0, -1.0)):
            j_ = np.nonzero(~got_[si_, :-1] & ~in_rb[:-1] & ~in_rb[1:])[0]
            ex_, ey_ = x + sd_ * nx * hwv, y + sd_ * ny * hwv
            T_ = np.c_[ex_, ey_, zrb + 0.0]
            for c_ in np.unique(j_ // per):
                k_ = j_[j_ // per == c_]
                a_, b_ = T_[k_], T_[k_ + 1]
                dn_ = np.array([0.0, 0.0, 0.35])
                Q_ = np.stack([a_, b_, b_ - dn_, a_ - dn_], 1).reshape(-1, 3)
                v0_ = s_arc[k_] / 4.0 - math.floor(s_arc[k_[0]] / 4.0)
                v1_ = v0_ + step / 4.0
                U_ = np.stack([np.c_[v0_ * 0, v0_], np.c_[v0_ * 0, v1_], np.c_[v0_ * 0 + 0.3, v1_], np.c_[v0_ * 0 + 0.3, v0_]], 1).reshape(-1, 2)
                o_ = np.arange(len(k_))[:, None] * 4
                # outwards: along the road with the outside on the right (n points left) or on the left
                out_ = sd_ * (nx[k_] * (b_ - a_)[:, 1] - ny[k_] * (b_ - a_)[:, 0])
                f1_, f2_ = np.vstack([o_ + [0, 2, 1], o_ + [0, 3, 2]]), np.vstack([o_ + [0, 1, 2], o_ + [0, 2, 3]])
                F_ = np.where((np.tile(out_, 2) > 0)[:, None], f1_, f2_)
                exp_objs.append(make_obj("SHOULDER_S%d_%03d" % (si_, int(c_)), Q_, F_, uv_vertex=U_, mat=mat_road))
            log("road sides without a shoulder: %.1f km (%s)" % (len(j_) * step / 1000, "left" if sd_ > 0 else "right"))
    except Exception as e:  # noqa
        import traceback
        log("road sides failed:", e)
        traceback.print_exc()

    stage("fields and shrubs")
    # ---- open-land vegetation and crop rows from the real land use
    if lu is not None:
        try:
            t_lu = time.time()
            _spj = os.path.join(SPRITE_DIR, "sprites.json")
            _spm = json.load(open(_spj)) if os.path.exists(_spj) else {}
            shrub_h = {k_: _spm[k_]["height"] for k_ in landuse_build.ALL_KEYS
                       if k_ in _spm and os.path.exists(os.path.join(SPRITE_DIR, k_ + ".png"))}
            if not all(k_ in shrub_h for k_ in landuse_build.SHRUB_KEYS):
                shrub_h = None                                   # run sprite_grade.py to make them
            _nd = lambda P_: nearest_many(kd, P_)[1]
            veg = landuse_build.vegetation(lu, lu_data, to_m, ox, oy, _nd, hw, shrub_h=shrub_h,
                                           invent="tcd" not in lu)
            extra_trees = list(extra_trees) + veg
            if "tcd" in lu:
                # real trees outside the woods (Copernicus tree cover), kept off the houses
                bmask = None
                if det_prep is not None:
                    from PIL import Image as _Im, ImageDraw as _Dr, ImageFilter as _Fl
                    import detail_build as _DB2
                    Hh, Ww = lu["cls"].shape
                    im_ = _Im.new("L", (Ww, Hh), 0)
                    dr_ = _Dr.Draw(im_)
                    for b_ in _DB2.collect(det_prep["elements"], det_prep["to_local"])["buildings"]:
                        F_ = (np.asarray(b_["poly"], float) - [lu["x0"], lu["y0"]]) / lu["res"]
                        if len(F_) >= 3:
                            dr_.polygon([tuple(q) for q in F_], fill=255)
                    bmask = np.asarray(im_.filter(_Fl.MaxFilter(3))) > 0
                ct = landuse_build.cover_trees(lu, _nd, hw, bmask)
                extra_trees = extra_trees + ct
                log("copernicus: %d trees outside the woods (tree groups, rows, gardens)" % len(ct))
            from collections import Counter as _C
            log("land use: %d open-land trees and bushes (%s)" % (
                len(veg), ", ".join("%s %d" % kv for kv in _C("bush/fruit" if v[3] else "tree" for v in veg).items())))
            if shrub_h and FOREST_SHRUBS:
                fe, fe_n = landuse_build.forest_edge(lu, x, y, nx, ny, tx, ty, hw, _nd, step, shrub_h,
                                                     setback=FOREST_SETBACK)
                # only where the terrain really is forest (the verge setback and WorldCover clearings decide)
                okf = []
                for f_ in fe:
                    h_ = bvh_ground.ray_cast((float(f_[0]), float(f_[1]), gz_top), (0.0, 0.0, -1.0))
                    okf.append(h_[0] is not None and tcls[h_[2]] in (1, 3))
                fe = [f_ for f_, o_ in zip(fe, okf) if o_]
                extra_trees = extra_trees + fe
                log("forest shrub layer: %d shrubs (%s)" % (len(fe), ", ".join("%s %d" % kv for kv in fe_n.items())))
                if S_st is not None and st_idx is not None and (TC.T.get("wood_corridors") or {}).get("rural_streets"):
                    sm_ = landuse_build.street_mantle(lu, S_st["ways"], st_idx.edge_dist, shrub_h)
                    oks_ = []
                    for f_ in sm_:
                        h_ = bvh_ground.ray_cast((float(f_[0]), float(f_[1]), gz_top), (0.0, 0.0, -1.0))
                        oks_.append(h_[0] is not None and tcls[h_[2]] in (1, 3))
                    sm_ = [f_ for f_, o_ in zip(sm_, oks_) if o_]
                    extra_trees = extra_trees + sm_
                    log("forest edge along the country roads: %d shrubs, nettles and tufts" % len(sm_))
                # single trees, tree rows and hedges beside the country roads measured on the aerial photo (session
                # fasorok, cache_ajka/roadside_trees.json: crown and height from the shadow) - the 10 m tree cover
                # misses the one-row belts
                rt_ = load_json(os.path.join(CACHE_DIR, "roadside_trees.json"))
                if rt_:
                    rngR = np.random.default_rng(77)
                    tr_ = np.array([t_[:4] for t_ in rt_.get("trees", [])], float).reshape(-1, 4)
                    tcd_ = np.asarray(rt_.get("trees_tcd") or [0] * len(tr_), float)
                    n_t_ = n_b_ = 0
                    if len(tr_):
                        xs_, ys_ = to_local(tr_[:, 0], tr_[:, 1])
                        for (x_, y_), (_, _, cr_, h_), tc_ in zip(np.c_[np.ravel(xs_), np.ravel(ys_)], tr_, tcd_):
                            if tc_ >= 50:
                                continue                          # (inside a wood: the tree cover places it)
                            if h_ < 5.0:
                                extra_trees.append(landuse_build._shrub(rngR, x_, y_, max(0.8, h_), shrub_h, landuse_build.MANTLE_KEYS))
                            else:
                                extra_trees.append((float(x_), float(y_), -float(np.clip(h_, 5.0, 32.0)) if TC.T.get("tree_heights", TC.T.get("main_roads")) else float(np.clip(h_ / 15.0, 0.4, 1.35))))
                            n_t_ += 1
                    for k_, ring_ in enumerate(rt_.get("belts", [])):
                        R_ = np.asarray(ring_, float)
                        if len(R_) < 3:
                            continue
                        bx_, by_ = to_local(R_[:, 0], R_[:, 1])
                        Pb_ = np.c_[np.ravel(bx_), np.ravel(by_)]
                        hb_ = float((rt_.get("belt_h") or [6.0] * (k_ + 1))[k_] if k_ < len(rt_.get("belt_h") or []) else 6.0)
                        import matplotlib.path as _mpb
                        pth_ = _mpb.Path(Pb_)
                        gx_, gy_ = np.meshgrid(np.arange(Pb_[:, 0].min(), Pb_[:, 0].max() + 1, 5.0),
                                               np.arange(Pb_[:, 1].min(), Pb_[:, 1].max() + 1, 5.0))
                        G_ = np.c_[gx_.ravel(), gy_.ravel()] + rngR.uniform(-1.8, 1.8, (gx_.size, 2))
                        G_ = G_[pth_.contains_points(G_)]
                        for x_, y_ in G_:
                            hh_ = hb_ * rngR.uniform(0.7, 1.15)
                            if hh_ < 5.0:
                                extra_trees.append(landuse_build._shrub(rngR, x_, y_, max(0.8, hh_), shrub_h, landuse_build.MANTLE_KEYS))
                            else:
                                extra_trees.append((float(x_), float(y_), -float(np.clip(hh_, 5.0, 32.0)) if TC.T.get("tree_heights", TC.T.get("main_roads")) else float(np.clip(hh_ / 15.0, 0.4, 1.3))))
                            n_b_ += 1
                    log("roadside trees from the aerial photo: %d single trees, %d trees / shrubs in %d belts" % (
                        n_t_, n_b_, len(rt_.get("belts", []))))
            if shrub_h and TC.T.get("hedges"):
                hd_ = landuse_build.roadside_hedges(TC.T["hedges"], x, y, nx, ny, tx, ty, s_arc, hwv, ditch, shrub_h,
                                                    (DITCH_FROM + DITCH_WIDTH + 0.7) if ditch is not None else 2.5)
                extra_trees = extra_trees + hd_
                log("roadside hedges (Street View survey): %d shrubs and young trees" % len(hd_))
            if CROP_CARDS:
                import kn5_writer as _K
                cards = landuse_build.crop_cards(lu, x, y, nx, ny, tx, ty, hw, step, kd.find, ground_fn, VERGE_M,
                                                 clear=(S_st or {}).get("over_loop") or ())
                n_cards = 0
                for ckey, (V, F, U) in cards.items():
                    mt = material(ckey, (0.3, 0.4, 0.1, 1), rough=0.9)
                    ntree = mt.node_tree
                    b_ = ntree.nodes.get("Principled BSDF")
                    td = ntree.nodes.new("ShaderNodeTexImage")
                    td.image = bpy.data.images.load(os.path.join(TEX_DIR, ckey + ".png"), check_existing=True)
                    ntree.links.new(td.outputs["Color"], b_.inputs["Base Color"])
                    ntree.links.new(td.outputs["Alpha"], b_.inputs["Alpha"])
                    for attr, val in (("surface_render_method", "DITHERED"), ("blend_method", "CLIP")):
                        try:
                            setattr(mt, attr, val)
                        except Exception:
                            pass
                    lu_kn5_mats[ckey] = ("ksTree", ckey, None, _K.TREE_PROPS(0.30, 0.20, 0.30), True)
                    Vb = V                                   # ground_fn heights are already base-relative
                    cellc = np.floor(Vb[F].mean(axis=1)[:, :2] / CHUNK_TREES_M).astype(np.int64)
                    kc, ic = np.unique(cellc, axis=0, return_inverse=True)
                    ic = ic.ravel()
                    for ci_ in range(len(kc)):
                        f_ = F[ic == ci_]
                        used_, loc_ = np.unique(f_, return_inverse=True)
                        exp_objs.append(make_obj("TREE_CROP_%s_%03d" % (ckey[5:].upper(), ci_), Vb[used_],
                                                 loc_.reshape(-1, 3), uv_vertex=U[used_], mat=mt))
                    n_cards += len(F) // 4
                log("land use: crop rows by the road: %d card quads (%s), %.0f s" % (
                    n_cards, ", ".join("%s %d" % (k[5:], len(v[1]) // 4) for k, v in cards.items()),
                    time.time() - t_lu))
        except Exception as e:  # noqa
            import traceback
            log("LAND USE vegetation / crops failed:", e)
            traceback.print_exc()

    if extra_trees and det_prep is not None and det_prep.get("railway") and det_prep["railway"]["tracks"]:
        import railway as _RW
        et_ = np.array([t_[:2] for t_ in extra_trees], float)
        A_ = np.vstack([t_["P"] for t_ in det_prep["railway"]["tracks"]])
        bb_ = (et_[:, 0] > A_[:, 0].min() - 8) & (et_[:, 0] < A_[:, 0].max() + 8) & \
              (et_[:, 1] > A_[:, 1].min() - 8) & (et_[:, 1] < A_[:, 1].max() + 8)
        bad_ = np.zeros(len(et_), bool)
        if bb_.any():
            bad_[np.nonzero(bb_)[0]] = _RW.near_rail_mask(det_prep["railway"], et_[bb_, 0], et_[bb_, 1], 4.5)
        extra_trees = [t_ for t_, b_ in zip(extra_trees, bad_) if not b_]
        log("railway: %d trees / bushes moved off the line" % int(bad_.sum()))

    stage("trees")
    # ---- trees (forest triangles only, standing on the real terrain mesh)
    sprites = {}
    if TREES and (tcls == 1).any():
        import trees as T
        try:
            try:
                import autumn as _AU
                _AU.make(SPRITE_DIR, log=log)                   # a touch of early autumn in the crowns
            except Exception as e:  # noqa
                log("autumn crowns skipped:", e)
            sprites = T.load_sprites(SPRITE_DIR)
        except Exception as e:  # noqa
            log("WARNING: no tree sprites (%s) - skipping trees" % e)
    if sprites:
        from mathutils.bvhtree import BVHTree
        t_tr = time.time()
        T.ensure_invisible(TEX_DIR)

        def tex_material(name, fname, rough=0.9, alpha=False):
            mt = material(name, (0.2, 0.3, 0.1, 1), rough=rough)
            ntree = mt.node_tree
            b = ntree.nodes.get("Principled BSDF")
            im = bpy.data.images.load(os.path.join(TEX_DIR, fname), check_existing=True)
            tn = ntree.nodes.new("ShaderNodeTexImage")
            tn.image = im
            tn.location = (-600, 200)
            ntree.links.new(tn.outputs["Color"], b.inputs["Base Color"])
            if alpha:
                ntree.links.new(tn.outputs["Alpha"], b.inputs["Alpha"])
                for attr, val in (("surface_render_method", "DITHERED"), ("blend_method", "CLIP"),
                                  ("alpha_threshold", 0.5), ("use_backface_culling", False)):
                    try:
                        setattr(mt, attr, val)
                    except Exception:
                        pass
            for nm_ in ("Specular IOR Level", "Specular"):
                if nm_ in b.inputs:
                    b.inputs[nm_].default_value = 0.1
                    break
            return mt

        # beech / oak come from Sapling (render_broadleaf_sprites.py); the Poly Haven broadleaf ("broad_a") is only
        # a fallback when those have not been baked
        skeys = [k for k in ("fir_a", "fir_b", "fir_c", "beech_a", "beech_b", "oak_a", "beechf_a", "beechf_b", "oakf_a",
                             "bkbeech_a", "bkbeech_b", "bkhorn_a", "bkoak_a", "bkbeech_a2", "bkhorn_a2",
                             "bkbeech_a_aut", "bkbeech_b_aut", "bkhorn_a_aut", "bkoak_a_aut", "bkbeech_a2_aut", "bkhorn_a2_aut",
                             "beechf_a_aut") if k in sprites and not k.endswith("_aut")]
        have_sapling = any(k in sprites for k in ("beech_a", "beech_b", "oak_a"))
        if "broad_a" in sprites:
            skeys.append("broad_a")                      # also the fruit trees and bushes of the open land
        skeys += [k for k in ("shrub_a", "shrub_b", "shrub_c", "bush_a", "bush_b", "fern_a", "nettle_a", "tallgrass_a")
                  if k in sprites]                                           # forest edge / undergrowth
        conif_i = [i for i, k in enumerate(skeys) if k.startswith("fir")]
        broad_i = [i for i, k in enumerate(skeys) if not k.startswith("fir")]
        # Street View 2024 along 8301: tall slender beech / hornbeam with high crowns, some oak; open-grown
        # (crown to the ground) trees only now and then
        have_bk = all(k in sprites for k in ("bkbeech_a", "bkbeech_b", "bkhorn_a", "bkoak_a"))
        # Bakony woods: beech dominant on the hills, hornbeam and sessile / Turkey oak mixed in (ambientCG-leaf bakes);
        # the older bakes stay as a little variety
        BROAD_W = {"beech_a": 0.03, "beech_b": 0.02, "oak_a": 0.03, "beechf_a": 0.0 if have_bk else 0.65,       # (v100: its crown was cut off in a line)
                   "beechf_b": 0.0 if have_bk else 0.10, "oakf_a": 0.0 if have_bk else 0.04,
                   "bkbeech_a": 0.18, "bkbeech_b": 0.20, "bkhorn_a": 0.14, "bkoak_a": 0.06,
                   "bkbeech_a2": 0.12 if "bkbeech_a2" in sprites else 0.0, "bkhorn_a2": 0.10 if "bkhorn_a2" in sprites else 0.0,
                   "broad_a": 0.0 if have_sapling else 1.0,
                   "shrub_a": 0.0, "shrub_b": 0.0, "shrub_c": 0.0, "bush_a": 0.0, "bush_b": 0.0, "fern_a": 0.0,
                   "nettle_a": 0.0, "tallgrass_a": 0.0}
        AUT = 0.0                                            # summer (the user, v100: no orange trees)
        for k_ in list(BROAD_W):
            if k_ + "_aut" in sprites:
                BROAD_W[k_ + "_aut"] = BROAD_W[k_] * AUT
                BROAD_W[k_] *= 1.0 - AUT
        broad_p = np.array([BROAD_W.get(skeys[i], 1.0) for i in broad_i], float)
        broad_p = broad_p / broad_p.sum() if len(broad_p) else broad_p
        mat_bark = tex_material("tree_collision", "invisible.png", alpha=True)   # physics only, not drawn
        mat_spr = [tex_material("tree_" + k, os.path.join("sprites", k + ".png"), alpha=True) for k in skeys]

        bvh = BVHTree.FromPolygons(Vt.tolist(), tri.tolist(), all_triangles=True)
        ztop = float(Vt[:, 2].max()) + 20.0
        cos_max = math.cos(math.radians(TREE_MAX_SLOPE))
        rngT = np.random.default_rng(42)

        # candidate points: jittered grids in strips along both sides of the road, one set per distance band
        cx_, cy_, cb_ = [], [], []
        for bi, (d0, d1, mode, cell, smul) in enumerate(TREE_BANDS):
            cell = cell / math.sqrt(TREE_DENSITY)
            idx = np.arange(0, N, max(1, int(round(cell / step))))
            lats = np.arange(hw + d0, hw + d1, cell)
            I, Lt = np.meshgrid(idx, lats, indexing="ij")
            I, Lt = I.ravel(), Lt.ravel()
            for side in (1.0, -1.0):
                lat = Lt + rngT.uniform(-0.5, 0.5, len(Lt)) * cell
                alo = rngT.uniform(-0.5, 0.5, len(Lt)) * cell
                cx_.append(x[I] + nx[I] * side * lat + tx[I] * alo)
                cy_.append(y[I] + ny[I] * side * lat + ty[I] * alo)
                cb_.append(np.full(len(I), bi))
        cx_, cy_, cb_ = np.concatenate(cx_), np.concatenate(cy_), np.concatenate(cb_)
        ni_, dn = nearest_many(kd, np.c_[cx_, cy_])
        de = dn - hw
        lo = np.array([b[0] for b in TREE_BANDS])[cb_]
        hi = np.array([b[1] for b in TREE_BANDS])[cb_]
        ok = (de >= lo) & (de < hi)
        ok &= (cb_ != len(TREE_BANDS) - 1) | twisty[ni_]
        cx_, cy_, cb_ = cx_[ok], cy_[ok], cb_[ok]
        if region:
            # the open-world town areas beyond the bands: their woods and parks, same density as the outer band
            bo_ = len(TREE_BANDS) - 2
            cell_ = TREE_BANDS[bo_][3] / math.sqrt(TREE_DENSITY)
            ex_, ey_ = np.meshgrid(np.arange(region["bbox"][0], region["bbox"][2], cell_),
                                   np.arange(region["bbox"][1], region["bbox"][3], cell_))
            E_ = np.c_[ex_.ravel(), ey_.ravel()] + rngT.uniform(-0.5, 0.5, (ex_.size, 2)) * cell_
            E_ = E_[in_region(E_)]
            _, de_ = nearest_many(kd, E_)
            E_ = E_[de_ - hw >= TREE_BANDS[bo_][1]]
            cx_, cy_ = np.r_[cx_, E_[:, 0]], np.r_[cy_, E_[:, 1]]
            cb_ = np.r_[cb_, np.full(len(E_), bo_)]
            log("trees: %d candidate positions in the open-world town areas" % len(E_))
            if S_st is not None and (TC.T.get("wood_corridors") or {}).get("rural_streets"):
                # the woods along the country roads, dense up to the road as on the loop (Mapillary on road 8 / 7308 /
                # 73115: a wall of trees and shrubs, not a sparse 13 m grid set back) - 6.5 m grid within 40 m
                Er_, Eb_ = [], []
                for w_ in S_st["ways"]:
                    if not w_.get("rural") or len(w_["P"]) < 2:
                        continue
                    P_ = np.asarray(w_["P"], float)
                    L_ = np.r_[0, np.cumsum(np.hypot(*np.diff(P_, axis=0).T))]
                    s_ = np.arange(3.0, L_[-1], 6.5)
                    if not len(s_):
                        continue
                    C_ = np.c_[np.interp(s_, L_, P_[:, 0]), np.interp(s_, L_, P_[:, 1])]
                    T_ = np.gradient(C_, axis=0) if len(C_) > 1 else np.array([[1.0, 0.0]])
                    T_ = T_ / np.maximum(np.linalg.norm(T_, axis=1, keepdims=True), 1e-9)
                    N_ = np.c_[-T_[:, 1], T_[:, 0]]
                    for sd_ in (1.0, -1.0):
                        for o_ in np.arange(w_["w"] / 2 + 4.0, w_["w"] / 2 + 40.0, 6.5):
                            Q_ = C_ + N_ * sd_ * o_ + rngT.uniform(-2.6, 2.6, (len(C_), 2))
                            Er_.append(Q_)
                            Eb_.append(np.full(len(Q_), 0 if o_ < w_["w"] / 2 + 18.0 else 1))
                if Er_:
                    Er_, Eb_ = np.vstack(Er_), np.concatenate(Eb_)
                    cx_, cy_ = np.r_[cx_, Er_[:, 0]], np.r_[cy_, Er_[:, 1]]
                    cb_ = np.r_[cb_, Eb_]
                    log("trees: %d candidate positions in the woods along the country roads" % len(Er_))
        if S_st is not None and S_st.get("net") is not None:
            import touge as _TG
            Qt_, bt_ = _TG.tree_candidates(S_st, rngT)
            if len(Qt_):                                   # first: they win over the coarse grids' candidates
                dt_ = _TG.edge_dist(S_st, np.c_[cx_, cy_])
                cx_, cy_, cb_ = cx_[dt_ > 210.0], cy_[dt_ > 210.0], cb_[dt_ > 210.0]
                cx_, cy_, cb_ = np.r_[Qt_[:, 0], cx_], np.r_[Qt_[:, 1], cy_], np.r_[bt_, cb_]
                log("touge: %d candidate tree positions" % len(Qt_))
        _, ui = np.unique(np.floor(np.c_[cx_, cy_] / 1.8).astype(np.int64), axis=0, return_index=True)
        cx_, cy_, cb_ = cx_[ui], cy_[ui], cb_[ui]
        if st_idx is not None:
            off_ = np.array([st_idx.edge_dist(float(a_), float(b_)) > 1.5 for a_, b_ in zip(cx_, cy_)], bool)
            off_ &= ~_ST.in_median(S_st, np.c_[cx_, cy_])            # no trees between a dual road's carriageways
            cx_, cy_, cb_ = cx_[off_], cy_[off_], cb_[off_]
        log("trees: %d candidate positions, dropping them onto the terrain ..." % len(cx_))

        keep_t, zt = [], []
        rc = bvh.ray_cast
        for k in range(len(cx_)):
            hit = rc((float(cx_[k]), float(cy_[k]), ztop), (0.0, 0.0, -1.0))
            if hit[0] is None:
                continue
            if tcls[hit[2]] == 1 and hit[1].z > cos_max:
                keep_t.append(k)
                zt.append(hit[0].z)
        keep_t = np.array(keep_t, dtype=np.int64)
        pz = np.array(zt)
        if lu is not None and "tcd" in lu:
            # thin the forest to the real canopy density (open woods, edges, young stands)
            tc_ = landuse_build.sample_raster(lu, lu["tcd"], cx_[keep_t], cy_[keep_t]).astype(np.float32)
            acc_ = rngT.random(len(keep_t)) < np.clip(tc_ / 75.0, 0.12, 1.0)
            if S_st is not None and S_st.get("net") is not None:
                import touge as _TG                            # dense along the touge
                acc_ |= _TG.edge_dist(S_st, np.c_[cx_[keep_t], cy_[keep_t]]) < 205.0
            keep_t, pz = keep_t[acc_], pz[acc_]
        if S_st is not None and S_st.get("net") is not None:
            import touge as _TG
            op_ = ~_TG.in_clearing(np.c_[cx_[keep_t], cy_[keep_t]], 3.0)
            keep_t, pz = keep_t[op_], pz[op_]
            if extra_trees:
                extra_trees = [t_ for t_, b_ in zip(extra_trees, ~_TG.in_clearing(np.array([t_[:2] for t_ in extra_trees], float), 0.0)) if b_]
        if TC.T.get("fuel_stations"):                         # nothing grows on the fuel stations' forecourts
            import fuel as _FU
            op_ = ~_FU.clear_mask(cx_[keep_t], cy_[keep_t])
            log("fuel stations: %d trees / bushes off the forecourts" % int((~op_).sum()))
            keep_t, pz = keep_t[op_], pz[op_]
            if extra_trees:
                ke_ = ~_FU.clear_mask([t_[0] for t_ in extra_trees], [t_[1] for t_ in extra_trees])
                extra_trees = [t_ for t_, b_ in zip(extra_trees, ke_) if b_]
        if TC.NAME == "ajka":                                 # v101: the plant's yards by the Gyar utca crossing (plant_yard.py;
            import plant_yard as _PYt                         # OSM's wood 320532061 covers the bare gravel yard)
            op_ = ~_PYt.clear_mask(cx_[keep_t], cy_[keep_t])
            keep_t, pz = keep_t[op_], pz[op_]
            if extra_trees:
                ke_ = ~_PYt.clear_mask(np.array([t_[0] for t_ in extra_trees], float), np.array([t_[1] for t_ in extra_trees], float))
                extra_trees = [t_ for t_, b_ in zip(extra_trees, ke_) if b_]
            log("plant yard: %d trees / bushes off the yards" % int((~op_).sum()))
        try:
            import places as _PLt
            if _PLt.STATE:                                   # the meadow at Szent Istvan u. 59, the yard of Kele u. 15
                op_ = ~_PLt.clear_mask(cx_[keep_t], cy_[keep_t])
                n_pl_ = int((~op_).sum())
                keep_t, pz = keep_t[op_], pz[op_]
                if extra_trees:
                    ke_ = ~_PLt.clear_mask(np.array([t_[0] for t_ in extra_trees], float), np.array([t_[1] for t_ in extra_trees], float))
                    n_pl_ += int((~ke_).sum())
                    extra_trees = [t_ for t_, b_ in zip(extra_trees, ke_) if b_]
                log("places: %d trees / bushes off the meadow and the yard" % n_pl_)
        except Exception as e:  # noqa
            log("places: trees not cleared:", e)
        if WAT is not None:
            dry_ = ~_WT.in_water(WAT, np.c_[cx_[keep_t], cy_[keep_t]], 1.0)
            keep_t, pz = keep_t[dry_], pz[dry_]
            if extra_trees:
                dry_ = ~_WT.in_water(WAT, np.array([t_[:2] for t_ in extra_trees], float), 0.8)
                extra_trees = [t_ for t_, b_ in zip(extra_trees, dry_) if b_]
                log("water: %d trees and bushes kept out of it" % int((~dry_).sum()))
            wpl_ = _WT.plants(WAT, np.random.default_rng(23), sprites)
            extra_trees = list(extra_trees) + wpl_
            log("water: %d reeds, bushes and alders along the shores" % len(wpl_))
        px, py, pb = cx_[keep_t], cy_[keep_t], cb_[keep_t]
        if S_st is not None and S_st.get("decks") and len(px):
            import bridges_auto as _BA
            kb_ = _BA.deck_dist(S_st, np.c_[px, py])[0] > 3.5
            px, py, pz, pb = px[kb_], py[kb_], pz[kb_], pb[kb_]
        n_forest = len(px)
        if S_st is not None and S_st.get("net") is not None and lu is not None and "tcd" in lu:
            import touge as _TG
            ug_ = _TG.undergrowth(S_st, lambda Q_: landuse_build.sample_raster(lu, lu["tcd"], Q_[:, 0], Q_[:, 1]), rngT, sprites)
            extra_trees = list(extra_trees) + ug_
            log("touge: %d ferns, nettles, shrubs and tufts of grass" % len(ug_))
        if extra_trees and st_idx is not None:
            n0_ = len(extra_trees)
            extra_trees = [t_ for t_ in extra_trees if st_idx.edge_dist(float(t_[0]), float(t_[1])) > 0.45]
            if extra_trees:
                med_ = _ST.in_median(S_st, np.array([t_[:2] for t_ in extra_trees], float))
                extra_trees = [t_ for t_, b_ in zip(extra_trees, med_) if not b_]
            if S_st.get("rbs"):
                # nothing on a roundabout's carriageway or its mouths; the island keeps its own trees
                import roundabouts as _RB
                et_ = np.array([t_[:2] for t_ in extra_trees], float)
                bad_ = _RB.in_outline(S_st, et_, margin=0.8)
                for rb_ in S_st["rbs"]:
                    bad_ &= ~(np.hypot(et_[:, 0] - rb_["c"][0], et_[:, 1] - rb_["c"][1]) < rb_["r_in"] - 0.8)
                extra_trees = [t_ for t_, b_ in zip(extra_trees, bad_) if not b_]
            if S_st.get("net") is not None and extra_trees:         # rounded corners and car parks
                import roadnet as _NET
                fe_ = _NET.field_at(S_st, np.array([t_[:2] for t_ in extra_trees], float))
                extra_trees = [t_ for t_, f_ in zip(extra_trees, fe_) if f_ > 0.45]
            if S_st.get("decks") and extra_trees:
                import bridges_auto as _BA
                fe_ = _BA.deck_dist(S_st, np.array([t_[:2] for t_ in extra_trees], float))[0]
                extra_trees = [t_ for t_, f_ in zip(extra_trees, fe_) if f_ > 3.0]
            log("open streets: %d trees / bushes kept off the streets" % (n0_ - len(extra_trees)))
        if extra_trees:
            # only where this region has ground of its own (off its edge they took the loop road's height: woods hanging
            # in the sky at Band, v89)
            def own_(a_, b_):
                return bvh_ground.ray_cast((a_, b_, gz_top), (0.0, 0.0, -1.0))[0] is not None or \
                    (st_idx is not None and st_idx.edge_dist(a_, b_) < 25.0 and kd.find((a_, b_, 0.0))[2] < 60.0)
            n0_ = len(extra_trees)
            extra_trees = [t_ for t_ in extra_trees if own_(float(t_[0]), float(t_[1]))]
            log("trees: %d of %d extra ones stood off this region's ground, left out" % (n0_ - len(extra_trees), n0_))
        if extra_trees:
            et = np.array([t_[:3] for t_ in extra_trees], dtype=float)
            et_key = [t_[3] if len(t_) > 3 else None for t_ in extra_trees]
            px = np.r_[px, et[:, 0]]
            py = np.r_[py, et[:, 1]]
            pz = np.r_[pz, [ground_fn(a_, b_) for a_, b_ in et[:, :2]]]
            far_band = next(i_ for i_, b_ in enumerate(TREE_BANDS) if b_[2] != "near")
            pb = np.r_[pb, np.full(len(et), far_band)]
        try:
            # the clearings under the power lines (the survey v83: trees stood on the line routes in the woods): no
            # tree within 12 m of an OSM power=line / minor_line that runs outside the villages
            from PIL import Image as _ImP, ImageDraw as _DrP
            pw_ = []
            for e_ in (load_json(os.path.join(CACHE_DIR, "osm_area.json")) or {}).get("elements", []):
                if e_.get("type") == "way" and e_.get("tags", {}).get("power") in ("line", "minor_line") and e_.get("geometry"):
                    g_ = [p_ for p_ in e_["geometry"] if p_]
                    if len(g_) >= 2:
                        a_, b_ = to_m.transform([p_["lon"] for p_ in g_], [p_["lat"] for p_ in g_])
                        pw_.append(np.c_[np.asarray(a_) - ox, np.asarray(b_) - oy])
            if pw_ and len(px):
                cl2_ = 4.0
                gx0_, gy0_ = float(px.min()) - 20, float(py.min()) - 20
                Wg_, Hg_ = int((float(px.max()) - gx0_) / cl2_) + 3, int((float(py.max()) - gy0_) / cl2_) + 3
                img_ = _ImP.new("L", (Wg_, Hg_), 0)
                dg_ = _DrP.Draw(img_)
                for L_ in pw_:
                    dg_.line([((a_ - gx0_) / cl2_, (b_ - gy0_) / cl2_) for a_, b_ in L_], fill=255, width=int(24.0 / cl2_))
                mg_ = np.asarray(img_) > 0
                cc_ = np.clip(((px - gx0_) / cl2_).astype(np.int64), 0, Wg_ - 1)
                rr_ = np.clip(((py - gy0_) / cl2_).astype(np.int64), 0, Hg_ - 1)
                keep_ = ~mg_[rr_, cc_]
                if st_idx is not None:                                # (in a village the lines run among the trees)
                    keep_ |= np.array([st_idx.edge_dist(float(a_), float(b_)) < 15.0 for a_, b_ in zip(px, py)], bool)
                keep_[n_forest:] = True                              # (only the woods' trees: the extras are keyed by position)
                n_forest = int(keep_[:n_forest].sum())
                log("power line clearings: %d trees removed" % int((~keep_).sum()))
                px, py, pz, pb = px[keep_], py[keep_], pz[keep_], pb[keep_]
        except Exception as e:  # noqa
            log("power line clearings skipped:", e)
        n_tr = len(px)
        # species: smooth patches of conifer plantation among broadleaf woods
        if lu is not None and "dlt" in lu:
            dl_ = landuse_build.sample_raster(lu, lu["dlt"], px, py)              # Copernicus leaf type
            pat = (dl_ == 2) & (rngT.random(n_tr) < 0.9)
        elif lu is not None and "leaf" in lu:
            pat = rngT.random(n_tr) < landuse_build.conifer_share(lu, px, py)     # OSM leaf_type
        else:
            pat = (np.sin(px / 650 + 1.3) + np.sin(py / 830 + 0.4) + 0.6 * np.sin((px + py) / 310)) > 0.9
        if not broad_i:
            pat[:] = True
        if not conif_i:
            pat[:] = False
        if S_st is not None and S_st.get("net") is not None and conif_i:
            import touge as _TG                            # the woods along the forest roads: a spruce now and then
            pat[:n_forest] |= (_TG.edge_dist(S_st, np.c_[px[:n_forest], py[:n_forest]]) < 210.0) & (rngT.random(n_forest) < 0.1)
        if broad_i:
            pat[n_forest:] = False                       # garden and roadside trees are broadleaf
        vidx = np.where(pat, rngT.choice(conif_i, n_tr) if conif_i else 0,
                        rngT.choice(broad_i, n_tr, p=broad_p) if broad_i else 0)
        if extra_trees:                                  # sprite asked for by the land use (bushes, fruit trees)
            for j_, k_ in enumerate(et_key):
                if k_ in skeys:
                    vidx[n_forest + j_] = skeys.index(k_)
        rot = rngT.uniform(0, 2 * math.pi, n_tr)
        flip = rngT.random(n_tr) < 0.5
        smul_t = np.array([b[4] for b in TREE_BANDS])[pb]
        is_near = np.array([b[2] == "near" for b in TREE_BANDS])[pb]
        broad_scale = (2.6, 4.2) if skeys and all(k == "broad_a" for k in skeys if not k.startswith("fir")) \
            else (0.80, 1.20)                      # the Poly Haven fallback is only 4.6 m tall; Sapling trees are full size
        sc_t = np.where(pat, rngT.uniform(0.85, 1.45, n_tr), rngT.uniform(*broad_scale, n_tr)) * smul_t
        if extra_trees:
            sc_t[n_forest:] = et[:, 2]                   # smaller fruit / garden trees
        spr_h = np.array([sprites[skeys[i]]["height"] for i in vidx])
        spr_w = np.array([sprites[skeys[i]]["width"] for i in vidx])
        # v103 (found by the Balaton map's builder): a tree measured on the photo comes as minus its height in metres; the pictures are 17-27 m tall, not 15,
        # these trees stood 1.67 times too tall
        mt_ = sc_t < 0
        sc_t[mt_] = -sc_t[mt_] / spr_h[mt_]
        if mt_.any():
            log("trees: %d at the height measured on the photo, median %.1f m" % (int(mt_.sum()), float(np.median((sc_t * spr_h)[mt_]))))
        squeeze_t = np.where(pat | np.array([skeys[i] == "broad_a" for i in vidx]), 1.0, TREE_BROAD_SQUEEZE)
        squeeze_t[np.array([skeys[i].startswith("shrub") for i in vidx])] = 0.85
        squeeze_t[np.array([skeys[i] in ("bush_a", "bush_b", "fern_a", "nettle_a", "tallgrass_a") for i in vidx])] = 1.0
        squeeze_t[np.array([skeys[i] in ("beechf_a", "beechf_b", "oakf_a") for i in vidx])] = 0.72
        squeeze_t[np.array([skeys[i].startswith("bk") for i in vidx])] = 0.66     # forest-grown already; packed stands
        # nothing hangs lower than 4.8 m over a road (2.8 m in a street): where a crown would, a tree with a clean trunk stands instead (or,
        # among the bushes and garden trees, a smaller one)
        import touge as _TG
        prof_ = _TG.low_crown(SPRITE_DIR, {k_: sprites[k_] for k_ in skeys})
        d_road_ = np.maximum(0.0, nearest_many(kd, np.c_[px, py])[1] - hw)
        if S_st is not None and S_st.get("net") is not None:
            import roadnet as _NET
            d_road_ = np.minimum(d_road_, np.maximum(0.0, _NET.field_at(S_st, np.c_[px, py])))
        if TC.T.get("main_roads"):
            # v103: no trunk closer than 1.5 m to the asphalt of a numbered road (the photo's trees are good to about 2 m): moved out to 1.9 m, dropped
            # where another road is in the way. Streets without a number keep their kerbside trees
            try:
                low_kind_ = np.array([skeys[i].startswith(("bush", "fern", "nettle", "tallgrass", "shrub")) for i in vidx])
                cand_ = np.nonzero((d_road_ < 1.5) & ~low_kind_ & (spr_h * sc_t > 3.0))[0]
                away_ = np.zeros(n_tr, bool)
                n_num_ = n_mv_ = 0
                for k in cand_:
                    p_ = np.array([px[k], py[k]], float)
                    il_, dl_ = (float(np.ravel(v_)[0]) for v_ in nearest_many(kd, p_[None]))
                    il_ = int(il_)
                    c_ = None
                    if dl_ - hw < 1.5 and (ref_at[il_] or TC.T.get("ref_all")):
                        c_ = np.array([x[il_], y[il_]], float)
                    elif S_st is not None and st_idx is not None:
                        q_, dq_ = st_idx.query(float(p_[0]), float(p_[1]), 2)
                        if q_ is not None and S_st["ways"][int(S_st["swid"][q_])].get("ref"):
                            c_ = np.array([S_st["sx"][q_], S_st["sy"][q_]], float)
                    if c_ is None:
                        continue
                    n_num_ += 1
                    u_ = (p_ - c_) / max(float(np.hypot(*(p_ - c_))), 1e-6)
                    p2_ = p_ + u_ * (1.9 - float(d_road_[k]))
                    d2_ = max(0.0, float(np.ravel(nearest_many(kd, p2_[None])[1])[0]) - hw)
                    if S_st is not None and S_st.get("net") is not None:
                        d2_ = min(d2_, max(0.0, float(np.ravel(_NET.field_at(S_st, p2_[None]))[0])))
                    if d2_ < 1.5:
                        away_[k] = True
                    else:
                        px[k], py[k], pz[k], d_road_[k] = p2_[0], p2_[1], ground_fn(float(p2_[0]), float(p2_[1])), d2_
                        n_mv_ += 1
                log("trees: %d trunks stood closer than 1.5 m to a numbered road (%d to any road): %d moved out, %d dropped" % (n_num_, len(cand_), n_mv_, int(away_.sum())))
                if away_.any():
                    g_ = ~away_
                    px, py, pz, pb, pat, vidx, rot, flip, smul_t, is_near, sc_t, squeeze_t, d_road_ = (a_[g_] for a_ in (px, py, pz, pb, pat, vidx, rot, flip, smul_t, is_near, sc_t, squeeze_t, d_road_))
                    n_forest = int(g_[:n_forest].sum())
                    n_tr = len(px)
            except Exception as e:  # noqa
                import traceback
                log("trees at the lane skipped:", e)
                traceback.print_exc()
        clean_ = [i_ for i_ in broad_i if skeys[i_] in prof_ and _TG.low_half(prof_[skeys[i_]], 1.0, 6.0) < 0.8 and sprites[skeys[i_]]["height"] > 12.0]
        n_sw_ = n_sm_ = n_gone_ = 0
        gone_ = np.zeros(n_tr, bool)
        for k in np.nonzero(d_road_ < 11.5)[0]:
            key_ = skeys[vidx[k]]
            if key_ not in prof_:
                continue
            wild_ = k < n_forest                              # (street trees: pruned up to 2.8 m, the kerb lane may be under them)
            low_ = _TG.low_half(prof_[key_], sc_t[k], 4.8 if wild_ else 2.8) * squeeze_t[k]
            room_ = max(0.1, d_road_[k] - 0.15) if wild_ else d_road_[k] + 0.35
            if low_ <= room_ or low_ < 0.3:
                continue
            tall_ = (sprites[key_]["height"] + sprites[key_]["zmin"]) * sc_t[k]
            if tall_ > 12.0 and clean_:
                j_ = int(clean_[int(rngT.integers(len(clean_)))])
                sc_t[k] = min(1.25, tall_ / sprites[skeys[j_]]["height"])
                vidx[k] = j_
                squeeze_t[k] = 0.66 if skeys[j_].startswith("bk") else 0.72
                if _TG.low_half(prof_[skeys[j_]], sc_t[k]) * squeeze_t[k] > room_:
                    sc_t[k] = max(sc_t[k], 4.8 / 6.0)
                n_sw_ += 1
            else:
                f_ = room_ / low_
                if f_ < 0.3:
                    gone_[k] = True
                    n_gone_ += 1
                else:
                    sc_t[k] *= f_
                    n_sm_ += 1
        log("trees: %d by the roads swapped for ones with a clean trunk, %d bushes / small trees made smaller, %d dropped" % (n_sw_, n_sm_, n_gone_))
        if gone_.any():
            g_ = ~gone_
            px, py, pz, pb, pat, vidx, rot, flip, smul_t, is_near, sc_t, squeeze_t = (a_[g_] for a_ in (px, py, pz, pb, pat, vidx, rot, flip, smul_t, is_near, sc_t, squeeze_t))
            n_tr = len(px)
        spr_h = np.array([sprites[skeys[i]]["height"] for i in vidx])
        spr_w = np.array([sprites[skeys[i]]["width"] for i in vidx])
        spr_w = spr_w * squeeze_t
        gap_ = _TG.gaps(SPRITE_DIR, {k_: sprites[k_] for k_ in skeys})          # some bakes end above their picture's lower edge
        spr_z = np.array([min(sprites[k_]["zmin"], 0.1 - gap_.get(k_, 0.0)) for k_ in skeys])[vidx]
        log("trees: %d placed (%d with collidable trunks; %.0f %% conifer)" %
            (n_tr, is_near.sum(), 100.0 * pat.mean() if n_tr else 0))

        def groups(sel_idx, per_tree_verts, chunk=CHUNK_TREES_M):
            cells = np.floor(np.c_[px[sel_idx], py[sel_idx]] / chunk).astype(np.int64)
            keys_, inv_ = np.unique(cells, axis=0, return_inverse=True)
            inv_ = inv_.ravel()
            maxn = max(1, TREE_MAX_VERTS // per_tree_verts)
            out = []
            for ci_ in range(len(keys_)):
                s_ = sel_idx[inv_ == ci_]
                for a_ in range(0, len(s_), maxn):
                    out.append(s_[a_:a_ + maxn])
            return out

        n_obj = [0, 0, 0]
        small_ = np.array([skeys[i] in ("shrub_a", "shrub_b", "shrub_c", "bush_a", "bush_b", "fern_a", "nettle_a", "tallgrass_a")
                           for i in vidx]) | (spr_h * sc_t < 9.0)
        small_[:n_forest] = False
        # trees more than TREE_SHADOW_M from every road: no shadows (the shadow passes drew every tree of the forest
        # again; their shadows fall on the forest, not on the road) - the forest roads ran at 30 fps
        from mathutils import kdtree as _kdT
        rp_ = [np.c_[x, y]]
        if S_st is not None and S_st.get("ways"):
            rp_.append(np.c_[S_st["sx"], S_st["sy"]])
        rp_ = np.vstack(rp_)
        kdT_ = _kdT.KDTree(len(rp_))
        for k_, (a_, b_) in enumerate(rp_):
            kdT_.insert((float(a_), float(b_), 0.0), k_)
        kdT_.balance()
        droad_ = np.array([kdT_.find((float(a_), float(b_), 0.0))[2] for a_, b_ in zip(px, py)])
        far_t_ = (droad_ > TREE_SHADOW_M) & ~small_
        log("trees: %d of them more than %.0f m from a road cast no shadow" % (int(far_t_.sum()), TREE_SHADOW_M))
        plant_groups_ = groups(np.nonzero(small_)[0], 12, 150.0)      # plants: small chunks, drawn near the camera only
        for gi in plant_groups_ + groups(np.nonzero(~small_ & ~far_t_)[0], 12) + \
                [(-1, g_) for g_ in groups(np.nonzero(far_t_)[0], 12, 600.0)]:
            far_g_ = isinstance(gi, tuple)
            if far_g_:
                gi = gi[1]
            plant_ = bool(small_[gi[0]])
            bV, bF, bU, bM = [], [], [], []
            bo = 0
            for vi in range(len(skeys)):
                s_ = gi[vidx[gi] == vi]
                if not len(s_):
                    continue
                V, F, U = T.sprite_cross(np.c_[px[s_], py[s_], pz[s_]], spr_h[s_] * sc_t[s_], spr_w[s_] * sc_t[s_],
                                         rot[s_], flip[s_], spr_z[s_] * sc_t[s_],
                                         views=sprites[skeys[vi]]["views"])
                bV.append(V)
                bF.append(F + bo)
                bU.append(U)
                bM.append(np.full(len(F), vi))
                bo += len(V)
            if plant_:
                exp_objs.append(make_obj("PLANT_%03d" % n_obj[2], np.vstack(bV), np.vstack(bF),
                                         uv_vertex=np.vstack(bU), mats=mat_spr, face_mat=np.concatenate(bM)))
                n_obj[2] += 1
                continue
            exp_objs.append(make_obj(("TREEF_%03d" if far_g_ else "TREE_%03d") % n_obj[0], np.vstack(bV), np.vstack(bF),
                                     uv_vertex=np.vstack(bU), mats=mat_spr, face_mat=np.concatenate(bM)))
            n_obj[0] += 1
        near_idx = np.where(is_near)[0]
        for gi in groups(near_idx, 12):
            V, F, U = T.trunk_collider(np.c_[px[gi], py[gi], pz[gi]], rot[gi])
            exp_objs.append(make_obj(phys_name(n_obj[1], "WALL"), V, F, uv_vertex=U, mat=mat_bark, smooth=True))
            n_obj[1] += 1
        log("trees: %d billboard chunk(s), %d plant chunk(s) (drawn within 170 m), %d collidable trunk chunk(s), %.0f s" %
            (n_obj[0], n_obj[2], n_obj[1], time.time() - t_tr))

    # reference centreline (not exported)
    cu = bpy.data.curves.new("ref_centerline", "CURVE")
    cu.dimensions = "3D"
    sp = cu.splines.new("POLY")
    sp.points.add(N - 1)
    co = np.c_[x, y, zrb + 0.05, np.ones(N)]
    sp.points.foreach_set("co", co.ravel())
    sp.use_cyclic_u = True
    ref = bpy.data.objects.new("ref_centerline", cu)
    scene.collection.objects.link(ref)

    stage("start places")
    # ---- 7. AC empties
    # Real Kunos tracks: the empty's local Z axis points in the driving direction and local Y up.
    # Blender's FBX exporter pre-multiplies the Y-up conversion, so the same holds here: local Z = forward,
    # local Y = world up, local X = left (the cross product), i.e. columns [left, up, forward].
    def empty(name, px, py, pz, i, size=1.0):
        e = bpy.data.objects.new(name, None)
        e.empty_display_type = "ARROWS"
        e.empty_display_size = size
        e.location = (px, py, pz)
        m = mathutils.Matrix(((nx[i], 0.0, tx[i]), (ny[i], 0.0, ty[i]), (0.0, 1.0, 0.0)))
        e.rotation_euler = m.to_euler()
        scene.collection.objects.link(e)
        exp_objs.append(e)
        # same empty for the .kn5: world matrix converted to Y-up, stored as a row-vector matrix
        Mw = mathutils.Matrix.Translation((px, py, pz)) @ m.to_4x4()
        G4 = mathutils.Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))
        kn5_dummies.append((name, [list(r) for r in (G4 @ Mw).transposed()]))
        return e

    def at(i, lateral=0.0):
        i %= N
        return (x[i] + nx[i] * lateral, y[i] + ny[i] * lateral, zrb[i] + 0.1, i)

    def start_set(i0):
        """the AC empties for a start / finish line at centre-line sample i0"""
        empty("AC_TIME_0_L", *at(i0, hw + 0.3))
        empty("AC_TIME_0_R", *at(i0, -hw - 0.3))
        empty("AC_TIME_1_L", *at(i0, hw + 0.3))             # lap track: finish = start line
        empty("AC_TIME_1_R", *at(i0, -hw - 0.3))
        empty("AC_HOTLAP_START_0", *at(i0 - int(10 / step), 0.0))
        for k in range(N_START):                            # staggered grid behind the line, higher slot = further back
            empty("AC_START_%d" % k, *at(i0 - int((8.0 + START_ROW_M * k) / step),
                                         START_LANE_M if k % 2 == 0 else -START_LANE_M))
        for k in range(N_PIT):
            # no pit lane on a public road: the spawn points (practice / hotlap) are the grid slots on the road,
            # so you start right at the village
            empty("AC_PIT_%d" % k, *at(i0 - int((PIT_BACK_M + START_ROW_M * k) / step),
                                       -START_LANE_M if k % 2 == 0 else START_LANE_M))

    # one layout per village on the loop (cache/places_near_loop.json, OSM place nodes), each with its own start
    layouts = []
    if VILLAGE_STARTS:
        import detail_textures as _DT
        pl = load_json(os.path.join(CACHE_DIR, "places_near_loop.json")) or []
        if TC.T.get("starts"):                              # the map names its own start places (trackcfg)
            pl = [dict(name=n_, lat=la_, lon=lo_, dist=0, place="town") for n_, la_, lo_ in TC.T["starts"]]
        cand = []
        for p_ in pl:
            if p_.get("dist", 1e9) > VILLAGE_MAX_DIST:
                continue
            px_, py_ = to_m.transform(p_["lon"], p_["lat"])
            d_ = np.hypot(x - (px_ - ox), y - (py_ - oy))
            i_ = int(np.argmin(d_))
            cand.append((float(s_arc[i_]), i_, p_["name"], 0 if p_["place"] in ("town", "village") else 1))
        cand.sort()
        for s_, i_, nm_, rank in cand:                      # one start per km: villages beat hamlets
            gap_ = 300.0 if TC.T.get("starts") else 1000.0
            near = [k for k, l in enumerate(layouts) if abs(l[0] - s_) < gap_ or abs(abs(l[0] - s_) - length) < gap_]
            if near:
                k = near[0]
                if rank < layouts[k][3]:
                    layouts[k] = (s_, i_, nm_, rank)
                continue
            layouts.append((s_, i_, nm_, rank))
        layouts.sort(key=lambda l: (l[0] + 1500.0) % length)    # a start just before the loop's end counts as first
        # the loop's own start (Bakonykoppany) first
        layouts = [(n_ + 1, "%02d_%s" % (n_ + 1, _DT.slugify(l[2])), l[2], l[1]) for n_, l in enumerate(layouts)]
        log("village starts: %s" % ", ".join("%s (%.1f km)" % (l[2], s_arc[l[3]] / 1000) for l in layouts))
    if not layouts:
        start_set(0)
    layout_dummies = {}
    for n_, slug, nm_, i0 in layouts:
        before = len(kn5_dummies)
        n_objs = len(exp_objs)
        start_set(i0)
        layout_dummies[slug] = (nm_, i0, kn5_dummies[before:])
        del kn5_dummies[before:]                             # not in the shared kn5: in the layout's own kn5
        if n_ != 1:                                          # Blender / FBX keep only the first layout's empties
            for ob in exp_objs[n_objs:]:
                bpy.data.objects.remove(ob, do_unlink=True)
            del exp_objs[n_objs:]

    # point-to-point sprints on the loop (trackcfg "sprints": name, start / finish (lat, lon)): start and finish gates
    # (AC_AB_START / AC_AB_FINISH), a split half way, the grid behind the start line
    sprint_slugs = set()
    for sp_ in (TC.T.get("sprints") or ()) if layout_dummies else ():
        try:
            import detail_textures as _DT
            ia_ = int(np.argmin(np.hypot(*(np.c_[x, y] - (np.asarray(to_m.transform(sp_["start"][1], sp_["start"][0])) - (ox, oy))).T)))
            ib_ = int(np.argmin(np.hypot(*(np.c_[x, y] - (np.asarray(to_m.transform(sp_["finish"][1], sp_["finish"][0])) - (ox, oy))).T)))
            ib_ = (ib_ - int(sp_.get("finish_back_m", 0.0) / step)) % N
            n_ab_ = (ib_ - ia_) % N
            before = len(kn5_dummies)
            n_objs = len(exp_objs)
            empty("AC_AB_START_L", *at(ia_, hw + 0.3))
            empty("AC_AB_START_R", *at(ia_, -hw - 0.3))
            empty("AC_AB_FINISH_L", *at(ib_, hw + 0.3))
            empty("AC_AB_FINISH_R", *at(ib_, -hw - 0.3))
            empty("AC_TIME_0_L", *at(ia_ + n_ab_ // 2, hw + 0.3))
            empty("AC_TIME_0_R", *at(ia_ + n_ab_ // 2, -hw - 0.3))
            empty("AC_HOTLAP_START_0", *at(ia_ - int(10 / step), 0.0))
            for k in range(N_START):
                empty("AC_START_%d" % k, *at(ia_ - int((8.0 + START_ROW_M * k) / step), START_LANE_M if k % 2 == 0 else -START_LANE_M))
            for k in range(N_PIT):
                empty("AC_PIT_%d" % k, *at(ia_ - int((PIT_BACK_M + START_ROW_M * k) / step), -START_LANE_M if k % 2 == 0 else START_LANE_M))
            slug_ = "%02d_%s" % (len(layout_dummies) + 1, _DT.slugify(sp_["name"]))
            layout_dummies[slug_] = (sp_["name"], ia_, kn5_dummies[before:])
            del kn5_dummies[before:]
            for ob in exp_objs[n_objs:]:
                bpy.data.objects.remove(ob, do_unlink=True)
            del exp_objs[n_objs:]
            sprint_slugs.add(slug_)
            log("sprint %s: %.2f km from %.1f km to %.1f km of the loop" % (slug_, n_ab_ * step / 1000, s_arc[ia_] / 1000, s_arc[ib_] / 1000))
        except Exception as e:  # noqa
            import traceback
            log("sprint layout failed:", e)
            traceback.print_exc()

    touge_path = None
    if S_st is not None and S_st.get("net") is not None and TC.T.get("touge") and layout_dummies:
        # the touge's own layout: start at the bottom, finish at the top (A to B)
        try:
            import touge as _TG
            import detail_textures as _DT
            import roadnet as _NETt
            R_ = _TG.route(S_st)
            if R_ is not None and len(R_) > 300:
                zR_ = _NETt.surface(S_st, R_) + _NETt.LIFT - base
                tR_ = np.gradient(R_, axis=0)
                tR_ /= np.maximum(np.hypot(tR_[:, 0], tR_[:, 1]), 1e-9)[:, None]
                nR_ = np.c_[-tR_[:, 1], tR_[:, 0]]
                hR_ = float(TC.T["touge"].get("width", 5.8)) / 2

                def empty_t(name, k_, lat_):
                    k_ = int(np.clip(k_, 0, len(R_) - 1))
                    p_ = R_[k_] + nR_[k_] * lat_
                    m_ = mathutils.Matrix(((nR_[k_, 0], 0.0, tR_[k_, 0]), (nR_[k_, 1], 0.0, tR_[k_, 1]), (0.0, 1.0, 0.0)))
                    Mw_ = mathutils.Matrix.Translation((p_[0], p_[1], zR_[k_] + 0.1)) @ m_.to_4x4()
                    G4_ = mathutils.Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))
                    return (name, [list(r_) for r_ in (G4_ @ Mw_).transposed()])
                # a start place of the one map, like the villages' (its own AI line of 2 km crashed the game where the
                # scenery file was an older one, and the touge belongs to the map): the loop's line, gates and minimap
                i_s = 110
                first_dm_ = next(iter(layout_dummies.values()))
                # timed from the junction at its foot to the finish (trackcfg touge "finish": the Sarcsi-kut)
                i_f = len(R_) - 20
                if TC.T["touge"].get("finish"):
                    fx_, fy_ = np.asarray(to_m.transform(TC.T["touge"]["finish"][1], TC.T["touge"]["finish"][0])) - (ox, oy)
                    i_f = int(np.argmin(np.hypot(R_[:, 0] - fx_, R_[:, 1] - fy_)))
                i_s0 = max(0, i_s - 4)
                dm_ = [empty_t("AC_AB_START_L", i_s0, hR_ + 0.4), empty_t("AC_AB_START_R", i_s0, -hR_ - 0.4),
                       empty_t("AC_AB_FINISH_L", i_f, hR_ + 0.4), empty_t("AC_AB_FINISH_R", i_f, -hR_ - 0.4),
                       empty_t("AC_TIME_0_L", (i_s0 + i_f) // 2, hR_ + 0.4), empty_t("AC_TIME_0_R", (i_s0 + i_f) // 2, -hR_ - 0.4)]
                dm_.append(empty_t("AC_HOTLAP_START_0", i_s - 14, 0.0))
                for k_ in range(N_START):
                    dm_.append(empty_t("AC_START_%d" % k_, i_s - 10 - 8 * k_, 1.35 if k_ % 2 == 0 else -1.35))
                for k_ in range(N_PIT):
                    dm_.append(empty_t("AC_PIT_%d" % k_, i_s - 10 - 8 * k_, -1.35 if k_ % 2 == 0 else 1.35))
                tslug_ = "%02d_%s" % (len(layout_dummies) + 1, _DT.slugify(TC.T["touge"]["name"]))
                layout_dummies[tslug_] = (TC.T["touge"]["name"], first_dm_[1], dm_)
                sprint_slugs.add(tslug_)
                touge_path = dict(slug=tslug_, P=np.c_[R_, zR_], half=hR_, n=nR_)
                log("touge start %s: at the foot of %.2f km of forest road, %.0f m up" % (tslug_, len(R_) / 1000, float(zR_[-1] - zR_[0])))
        except Exception as e:  # noqa
            import traceback
            log("touge layout failed:", e)
            traceback.print_exc()

    SPRINTS_UI.update(sprint_slugs)

    # ---- make the saved file open with the whole loop visible (default clip end is only 1 km)
    ext = float(max(x.max() - x.min(), y.max() - y.min()))
    cx0, cy0 = float((x.max() + x.min()) / 2), float((y.max() + y.min()) / 2)
    for scr in bpy.data.screens:
        for area in scr.areas:
            if area.type == "VIEW_3D":
                for sp3 in area.spaces:
                    if sp3.type == "VIEW_3D":
                        sp3.clip_start = 1.0
                        sp3.clip_end = 200000.0
                        try:
                            sp3.shading.type = "SOLID"
                            sp3.shading.color_type = "TEXTURE"     # show the road texture in Solid mode
                        except Exception:
                            pass
                        r3 = sp3.region_3d
                        if r3:
                            r3.view_perspective = "ORTHO"
                            r3.view_rotation = mathutils.Euler((0, 0, 0)).to_quaternion()   # top view
                            r3.view_location = (cx0, cy0, 0.0)
                            r3.view_distance = ext * 1.2

    stage("save and export")
    # ---- save / export
    os.makedirs(OUT_DIR, exist_ok=True)
    blend = os.path.join(OUT_DIR, OUT_NAME + ".blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend)
    log("saved", blend)
    if not export_fbx:                                       # the .kn5 is written from kn5_records: free the scene
        exp_objs.clear()
        bpy.data.batch_remove(list(bpy.data.objects))
        bpy.data.batch_remove(list(bpy.data.meshes))
        import gc as _gc2
        _gc2.collect()
    ac_dir = os.path.join(OUT_DIR, "ac_track")
    loop_area = 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))      # x east, y north: >0 = anticlockwise
    write_track_files(ac_dir, OUT_NAME, length, "anticlockwise" if loop_area > 0 else "clockwise")
    if WRITE_KN5:
        try:
            import ac_package
            sprite_names = sorted(set(m[5:] for r in kn5_records for m in r["mats"] if m.startswith("tree_") and m != "tree_collision"))
            # with village layouts the shared kn5 gets its own name: an old single-layout bakony_loop.kn5 left in the
            # game folder carries Bakonykoppany start empties and would win over every layout's own ones
            kn5_name = (OUT_NAME + "_scenery") if layout_dummies else OUT_NAME
            if layout_dummies and os.path.exists(os.path.join(ac_dir, OUT_NAME + ".kn5")):
                os.remove(os.path.join(ac_dir, OUT_NAME + ".kn5"))         # our own previous output, not shipped
            for df_ in TC.T.get("defer_to") or ():
                kn5_records[:] = clip_to_footprint(kn5_records, os.path.join(CACHE_DIR, df_["footprint"]),
                                                   int(df_.get("inset_cells", 1)), log=log)
            if TC.T.get("seam"):
                kn5_records[:] = clip_to_seam(kn5_records, TC.T["seam"], to_m, ox, oy, log=log)
            FIT_ = None
            if TC.T.get("fit_to"):
                # v98: the heights of the regions already built, where this one touches them (seam_fit.py)
                import seam_fit
                fp_ = [os.path.join(HERE, p_) for p_ in TC.T["fit_to"]]
                for p_ in fp_:
                    if not os.path.exists(p_):
                        log("seam fit: %s missing" % p_)
                FIT_ = seam_fit.fit(kn5_records, [p_ for p_ in fp_ if os.path.exists(p_)], log=log)
                if FIT_ is not None:
                    FIT_.apply(kn5_records, log=log)
                    kn5_dummies[:] = seam_fit.move_dummies(FIT_, kn5_dummies)
                    for k_ in layout_dummies:
                        layout_dummies[k_] = layout_dummies[k_][:2] + (seam_fit.move_dummies(FIT_, layout_dummies[k_][2]),)
                    zrb = np.asarray(zrb, float) + FIT_(np.c_[x, y])
                    if touge_path is not None:
                        touge_path["P"] = np.array(touge_path["P"], float)
                        touge_path["P"][:, 2] += FIT_(touge_path["P"][:, :2])
            if TC.T.get("fit_to"):
                try:
                    import seam_fill                         # v98: no holes in the ground along the seams
                    fr_ = seam_fill.patch(kn5_records, [os.path.join(HERE, p_) for p_ in TC.T["fit_to"]
                                                        if os.path.exists(os.path.join(HERE, p_))], "99GRASS900", log=log)
                    if fr_ is not None:
                        kn5_records.append(fr_)
                    fr_ = seam_fill.curtain(kn5_records, [os.path.join(HERE, p_) for p_ in TC.T["fit_to"]
                                                          if os.path.exists(os.path.join(HERE, p_))], "TERRAIN_SKIRT", log=log)
                    if fr_ is not None:
                        kn5_records.append(fr_)
                except Exception as e:  # noqa
                    import traceback
                    log("seam fill failed:", e)
                    traceback.print_exc()
            try:
                stage("clearing the roads")
                import road_clear                            # v98: no ground, bushes or trees in the carriageways
                road_clear.clear(kn5_records, log=log)
                kn5_records[:] = [r_ for r_ in kn5_records if len(r_["F"])]
            except Exception as e:  # noqa
                import traceback
                log("road clear failed:", e)
                traceback.print_exc()
            stage("kn5 file")
            ac_package.write_kn5_file(os.path.join(ac_dir, kn5_name + ".kn5"), "FBX: %s.fbx" % OUT_NAME, kn5_records,
                                      kn5_dummies, TEX_DIR, os.path.join(CACHE_DIR, "dds"), sprite_names, log=log,
                                      extra_mats=dict(det_kn5_mats, **lu_kn5_mats))
            if GRASS_FX:
                write_grass_fx(ac_dir, det_kn5_mats, lu is not None)
            try:
                import road_clear                            # v101: for bridges/v101/onroad.py (nothing on a carriageway)
                road_clear.write_ref(os.path.join(os.path.dirname(os.path.abspath(ac_dir)), "onroad_ref.npz"), det_prep.get("streets") if det_prep is not None else None)
            except Exception as e:  # noqa
                log("onroad_ref not written:", e)
            if layout_dummies:
                # one more layout from the first start: AI on the right-hand lane at the speed limits ("traffic")
                first_ = next(iter(layout_dummies.values()))
                stage("layouts")
                tr_slug = "%02d_traffic" % (len(layout_dummies) + 1)
                layout_dummies[tr_slug] = (first_[0] + " traffic", first_[1], first_[2])
                write_layouts(ac_dir, kn5_name, layout_dummies, x, y, zrb, length, "anticlockwise" if loop_area > 0
                              else "clockwise", ac_package)
                try:
                    stage("AI lines and maps")
                    cap_ = np.full(N, 90.0 / 3.6)
                    for pl_ in load_json(os.path.join(CACHE_DIR, "places_near_loop.json")) or []:
                        tx_, ty_ = to_m.transform(pl_["lon"], pl_["lat"])
                        rr_ = 1000.0 if pl_.get("place") == "town" else 480.0
                        cap_[np.hypot(x - (tx_ - ox), y - (ty_ - oy)) < rr_] = 50.0 / 3.6
                    st_lines_ = [w_["P"] for w_ in S_st["ways"]] if S_st else []
                    write_ai_and_maps(ac_dir, layout_dummies, x, y, zrb,
                                      dict(nx=nx, ny=ny, hwv=hwv if hwv is not None else np.full(N, hw), cap=cap_,
                                           streets=st_lines_, traffic={tr_slug}, S=S_st, water=WAT,
                                           touge=[w_["P"] for w_ in S_st["ways"] if w_.get("touge")] if S_st else []))
                    if touge_path is not None:
                        up_ = os.path.join(ac_dir, "ui", touge_path["slug"], "ui_track.json")
                        ui_ = load_json(up_) or {}
                        ui_.update(name="%s - %s" % (TRACK_TITLE, TC.T["touge"]["name"]),
                                   description="The whole map, starting at the foot of the Parkerdo touge: Jokai ut, Jokaibanya and the hairpins up to the Sarcsi-kut (the Csinger valley road starts here as well).")
                        with open(up_, "w", encoding="utf-8") as f_:
                            json.dump(ui_, f_, indent=1, ensure_ascii=False)
                except Exception as e:  # noqa
                    import traceback
                    log("AI lines / maps failed:", e)
                    traceback.print_exc()
                try:
                    # Custom Shaders Patch "Traffic" mode: lanes on every street and the loop road (traffic_csp.py)
                    stage("traffic lanes")
                    import traffic_csp as _TCSP
                    import streets as _ST3
                    cap2_ = np.full(N, 90.0 / 3.6)
                    for pl_ in load_json(os.path.join(CACHE_DIR, "places_near_loop.json")) or []:
                        tx_, ty_ = to_m.transform(pl_["lon"], pl_["lat"])
                        cap2_[np.hypot(x - (tx_ - ox), y - (ty_ - oy)) < (1000.0 if pl_.get("place") == "town" else 480.0)] = 50.0 / 3.6
                    _TCSP.write([os.path.join(ac_dir, s_, "data", "traffic.json") for s_ in layout_dummies], S_st,
                                dict(x=x, y=y, z=zrb, hw=hwv if hwv is not None else np.full(N, hw), cap=cap2_, base=base,
                                     near=lambda P_: nearest_many(kd, np.asarray(P_, float))),
                                (lambda P_: _ST3._z_fill(S_st, np.asarray(P_, float)) - base + 0.05 +
                                 (FIT_(np.asarray(P_, float)) if FIT_ is not None else 0.0)) if S_st else None,
                                log=log)
                except Exception as e:  # noqa
                    import traceback
                    log("CSP traffic failed:", e)
                    traceback.print_exc()
            else:
                ac_package.make_outline(os.path.join(ac_dir, "ui", "outline.png"), x, y)
                ac_package.make_preview(os.path.join(ac_dir, "ui", "preview.png"), os.path.join(OUT_DIR, "preview_beech_oak.png"))
            zsize, files = ac_package.make_zip(os.path.join(OUT_DIR, OUT_NAME + "_cm.zip"), ac_dir, OUT_NAME)
            log("zip for Content Manager: %s_cm.zip  %.0f MB (%d files)" % (OUT_NAME, zsize / 1e6, len(files)))
        except Exception as e:  # noqa
            import traceback
            log("KN5 / zip step failed:", e)
            traceback.print_exc()
    if export_fbx:
        try:
            # KS Editor looks for textures in a "texture" folder next to the FBX: copy what the scene uses and
            # point the images there for the export (the saved .blend above keeps the originals)
            tex_out = os.path.join(ac_dir, "texture")
            os.makedirs(tex_out, exist_ok=True)
            n_copied = 0
            for im in bpy.data.images:
                src = bpy.path.abspath(im.filepath) if im.filepath else ""
                if src and os.path.isfile(src):
                    dst = os.path.join(tex_out, os.path.basename(src))
                    if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(src):
                        shutil.copyfile(src, dst)
                        n_copied += 1
                    im.filepath = dst
            old_fbx = os.path.join(OUT_DIR, OUT_NAME + ".fbx")
            if os.path.exists(old_fbx):
                os.remove(old_fbx)                      # superseded by ac_track/<name>.fbx
            bpy.ops.object.select_all(action="DESELECT")
            for ob in exp_objs:
                ob.select_set(True)
            # Kunos' FBX preset: triangulate, Y-up, metres at scale 1.0, smoothing groups, binary
            bpy.ops.export_scene.fbx(filepath=os.path.join(ac_dir, OUT_NAME + ".fbx"),
                                     use_selection=True, object_types={"MESH", "EMPTY"},
                                     apply_scale_options="FBX_SCALE_ALL", global_scale=1.0,
                                     axis_forward="-Z", axis_up="Y", mesh_smooth_type="FACE",
                                     use_triangles=True, bake_anim=False, path_mode="RELATIVE")
            log("exported FBX to ac_track/ (%d texture files copied)" % n_copied)
        except Exception as e:  # noqa
            log("FBX export failed:", e)
    stage_table()
    log("done in %.0f s" % (time.time() - t_start))


if __name__ == "__main__":
    build()
