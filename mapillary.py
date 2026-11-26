"""
mapillary.py - Mapillary (CC BY-SA 4.0) street-level data along the detailed stretch.

  images        position, GPS altitude, SfM-computed altitude, capture time, sequence of every photo near the road
  map features  detected objects with positions: traffic signs (with their type) and points such as poles,
                street lights, benches

Needs a client token in bakony_ac/mapillary_token.txt (never printed or written anywhere else). Results are
cached in cache/mapillary_*.json. Attribution: "Street-level imagery and data (c) Mapillary contributors, CC BY-SA".
"""
import os
import json
import time
import urllib.request
import urllib.parse

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
import trackcfg
CACHE = trackcfg.CACHE
API = "https://graph.mapillary.com"
UA = {"User-Agent": "bakony-ac-track-script/1.0"}


def token():
    """first non-empty of mapillary_token.txt / token.txt"""
    for fn in ("mapillary_token.txt", "token.txt"):
        p = os.path.join(HERE, fn)
        if os.path.exists(p):
            with open(p, encoding="utf-8-sig") as f:
                t = f.read().strip()
            if t:
                return t
    raise RuntimeError("no Mapillary token: put it in bakony_ac/mapillary_token.txt")


def _get(path, params):
    params = dict(params)
    params["access_token"] = token()
    url = API + path + "?" + urllib.parse.urlencode(params)
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers=UA)
            return json.loads(urllib.request.urlopen(req, timeout=90).read())
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")[:300]
            if e.code in (429, 500, 502, 503) and attempt < 3:
                time.sleep(3 * (attempt + 1))
                continue
            raise RuntimeError("Mapillary %s: HTTP %d %s" % (path, e.code, body))
        except Exception as e:  # noqa
            if attempt < 3:
                time.sleep(3)
                continue
            raise RuntimeError("Mapillary %s: %s" % (path, type(e).__name__))


def tiles_along(line_lonlat, every_m=600.0, half_deg=0.0035):
    """small bounding boxes along the road (the API limits bbox area)"""
    lon, lat = line_lonlat[:, 0], line_lonlat[:, 1]
    mlat = 111320.0
    mlon = 111320.0 * np.cos(np.radians(lat.mean()))
    d = np.r_[0, np.cumsum(np.hypot(np.diff(lon) * mlon, np.diff(lat) * mlat))]
    out = []
    for s in np.arange(0, d[-1] + every_m, every_m):
        x, y = np.interp(s, d, lon), np.interp(s, d, lat)
        out.append((x - half_deg * 1.5, y - half_deg, x + half_deg * 1.5, y + half_deg))
    return out


IMAGE_FIELDS = "id,geometry,computed_geometry,altitude,computed_altitude,captured_at,sequence,camera_type,compass_angle,computed_compass_angle,is_pano"
FEATURE_FIELDS = "id,object_value,object_type,geometry,aligned_direction,first_seen_at,last_seen_at"


def fetch_images(line_lonlat, log=print):
    cp = os.path.join(CACHE, "mapillary_images.json")
    if os.path.exists(cp):
        return json.load(open(cp, encoding="utf-8"))
    seen = {}
    tiles = tiles_along(line_lonlat)
    for k, bb in enumerate(tiles):
        d = _get("/images", {"bbox": "%.6f,%.6f,%.6f,%.6f" % bb, "fields": IMAGE_FIELDS, "limit": 2000})
        for im in d.get("data", []):
            seen[im["id"]] = im
        if k % 5 == 0:
            log("mapillary images: tile %d/%d, %d photos so far" % (k + 1, len(tiles), len(seen)))
        time.sleep(0.15)
    data = list(seen.values())
    json.dump(data, open(cp, "w", encoding="utf-8"))
    return data


def fetch_features(line_lonlat, log=print):
    cp = os.path.join(CACHE, "mapillary_features.json")
    if os.path.exists(cp):
        return json.load(open(cp, encoding="utf-8"))
    seen = {}
    tiles = tiles_along(line_lonlat)
    for k, bb in enumerate(tiles):
        for ot in ("trafficsign", "point"):
            d = _get("/map_features", {"bbox": "%.6f,%.6f,%.6f,%.6f" % bb, "fields": FEATURE_FIELDS,
                                       "object_type": ot, "limit": 2000})
            for f in d.get("data", []):
                seen[f["id"]] = f
            time.sleep(0.15)
    data = list(seen.values())
    json.dump(data, open(cp, "w", encoding="utf-8"))
    log("mapillary map features: %d" % len(data))
    return data


if __name__ == "__main__":
    import collections
    import detail_osm
    line = detail_osm.stretch_line()
    ims = fetch_images(line)
    print("photos near the stretch:", len(ims))
    seqs = collections.Counter(im.get("sequence") for im in ims)
    print("sequences:", len(seqs), "| photos with GPS altitude:", sum(1 for i in ims if i.get("altitude") is not None),
          "| with computed altitude:", sum(1 for i in ims if i.get("computed_altitude") is not None))
    yrs = collections.Counter(time.gmtime(i["captured_at"] / 1000).tm_year for i in ims if i.get("captured_at"))
    print("capture years:", dict(sorted(yrs.items())))
    feats = fetch_features(line)
    vals = collections.Counter(f.get("object_value") for f in feats)
    print("map features:", len(feats), "| most common:")
    for v, n in vals.most_common(40):
        print("  %4d  %s" % (n, v))
