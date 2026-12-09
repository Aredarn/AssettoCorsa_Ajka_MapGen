"""
mly_open.py - Mapillary (CC BY-SA) map features along the open-world roads outside the loop:
  the east / south-west corridor roads (east_corridor.json, sw_corridor.json), road 8 Rendek - Kislod, and the
  main roads inside Ajka's boundary off the loop (7308, 7309, 7306, 73129).

  python mly_open.py ways      -> cache/mly_open_ways.json     selected OSM ways (id, ref, name, geometry)
  python mly_open.py fetch     -> cache/mly_open_tiles/*.pbf   z14 vector tiles (traffic signs + points)
  python mly_open.py build     -> cache/mly_open_features.json [value, lon, lat, way id, side, dist m, n]
  python mly_open.py rails     -> cache/mly_open_guardrail_hits.json  guard-rail detections sampled on photos

side is "bal" / "jobb" (left / right looking along the way's node order), dist the distance from the way's
centre line in metres, n how many raw detections were merged into it. The token is read from
mapillary_token.txt and never printed.
"""
import os
import sys
import json
import math
import time
import urllib.request

import numpy as np

import trackcfg
import mapillary
import mvt

CACHE = trackcfg.CACHE
TDIR = os.path.join(CACHE, "mly_open_tiles")
LAYERS = ("mly_map_feature_traffic_sign", "mly_map_feature_point")
Z = 14
LAT0 = 47.1
MLAT = 111320.0
MLON = 111320.0 * math.cos(math.radians(LAT0))
MAJOR = {"motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "trunk_link", "primary_link",
         "secondary_link", "tertiary_link"}
AJKA_REFS = {"7308", "7309", "7306", "73129"}


def xy(lonlat):
    a = np.asarray(lonlat, float)
    return np.c_[(a[:, 0] - 17.55) * MLON, (a[:, 1] - LAT0) * MLAT]


def seg_dist(p, a, b):
    """distance of points p (N,2) to segments a->b (M,2): (N,M) distance, (N,M) t"""
    ab = b - a
    L2 = np.maximum((ab ** 2).sum(1), 1e-9)
    t = np.clip(((p[:, None, :] - a[None]) * ab[None]).sum(2) / L2[None], 0, 1)
    q = a[None] + t[..., None] * ab[None]
    return np.hypot(*(p[:, None, :] - q).transpose(2, 0, 1)), t


def poly_dist(p, line):
    """min distance of points p to a polyline (both local metres)"""
    out = np.full(len(p), 1e9)
    for k in range(0, len(line) - 1, 400):
        seg = line[k:k + 401]
        if len(seg) < 2:
            break
        d, _ = seg_dist(p, seg[:-1], seg[1:])
        out = np.minimum(out, d.min(1))
    return out


def point_in_poly(x, y, poly):
    inside = np.zeros(len(x), bool)
    px, py = poly[:, 0], poly[:, 1]
    j = len(poly) - 1
    for i in range(len(poly)):
        c = ((py[i] > y) != (py[j] > y)) & (x < (px[j] - px[i]) * (y - py[i]) / (py[j] - py[i] + 1e-15) + px[i])
        inside ^= c
        j = i
    return inside


def osm_ways():
    d = json.load(open(os.path.join(CACHE, "osm_area.json"), encoding="utf-8"))
    out = []
    for e in d["elements"]:
        t = e.get("tags", {})
        if e.get("type") == "way" and t.get("highway") in MAJOR and e.get("geometry"):
            out.append(e)
    return out


def select_ways():
    ways = osm_ways()
    loop = xy(np.array(json.load(open(os.path.join(CACHE, "route.json"))))[:, :2])
    corr = []
    for fn in (trackcfg.T.get("country_corridors") or {}).get("files") or ():
        for ln in json.load(open(os.path.join(CACHE, fn)))["lines"]:
            if len(ln) >= 2:
                corr.append(xy(ln))
    is_ajka = trackcfg.NAME == "ajka"
    bpoly = xy(json.load(open(os.path.join(CACHE, "ajka_boundary.json"), encoding="utf-8"))["geojson"]["coordinates"][0])         if is_ajka else None
    # other maps: the open villages (round areas of the open_areas files) count like Ajka's boundary
    circ = []
    for fn in ([] if is_ajka else trackcfg.T.get("open_areas") or ()):
        for lo_, la_, r_ in json.load(open(os.path.join(CACHE, fn), encoding="utf-8")).get("circles") or ():
            circ.append((xy(np.array([[lo_, la_]]))[0], r_))
    # road 8 Rendek - Kislod: from Ajkarendek's west end to the Kislod junction (73121)
    sel = []
    for w in ways:
        g = np.array([[p["lon"], p["lat"]] for p in w["geometry"]])
        P = xy(g)
        # sample every ~20 m
        seg = np.hypot(*np.diff(P, axis=0).T)
        L = seg.sum()
        if L < 5:
            continue
        s = np.r_[0, np.cumsum(seg)]
        ss = np.linspace(0, L, max(2, int(L / 20) + 1))
        S = np.c_[np.interp(ss, s, P[:, 0]), np.interp(ss, s, P[:, 1])]
        on_loop = (poly_dist(S, loop) < 15).mean()
        if on_loop > 0.5:
            continue
        ref = w["tags"].get("ref", "")
        why = None
        dc = np.full(len(S), 1e9)
        for c in corr:
            if np.hypot(*(c.mean(0) - S.mean(0))) < 20000:
                dc = np.minimum(dc, poly_dist(S, c))
        if (dc < 6).mean() > 0.6:
            why = "corridor"
        elif is_ajka and ref == "8" and 17.545 < S[:, 0].mean() / MLON + 17.55 < 17.6115:
            why = "road8"
        elif is_ajka and ref in AJKA_REFS and point_in_poly(S[:, 0], S[:, 1], bpoly).mean() > 0.5:
            why = "ajka"
        elif not is_ajka and ref and any(np.hypot(*(S - c_).T).min() < r_ for c_, r_ in circ):
            why = "village"
        if why:
            sel.append(dict(id=w["id"], ref=ref, name=w["tags"].get("name", ""), hw=w["tags"]["highway"],
                            why=why, len=round(float(L)), geom=g.tolist()))
    return sel


def cmd_ways():
    sel = select_ways()
    json.dump(sel, open(os.path.join(CACHE, "mly_open_ways.json"), "w"))
    import collections
    c = collections.defaultdict(float)
    for w in sel:
        c[(w["why"], w["ref"])] += w["len"]
    for k, v in sorted(c.items()):
        print("%-9s %-7s %7.1f km" % (k[0], k[1], v / 1000))
    print("ways", len(sel), "total %.1f km" % (sum(w["len"] for w in sel) / 1000))


def load_ways():
    return json.load(open(os.path.join(CACHE, "mly_open_ways.json")))


def tile_of(lon, lat, z=Z):
    n = 2 ** z
    x = int((lon + 180.0) / 360.0 * n)
    y = int((1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n)
    return x, y


def cmd_fetch():
    os.makedirs(TDIR, exist_ok=True)
    tiles = set()
    for w in load_ways():
        g = np.array(w["geom"])
        for k in range(len(g)):
            a = g[k]
            b = g[min(k + 1, len(g) - 1)]
            for f in np.linspace(0, 1, 8):
                lo, la = a + (b - a) * f
                for dlo, dla in ((0, 0), (0.0008, 0), (-0.0008, 0), (0, 0.0006), (0, -0.0006)):
                    tiles.add(tile_of(lo + dlo, la + dla))
    tok = mapillary.token()
    n_get = n_err = 0
    for layer in LAYERS:
        for x, y in sorted(tiles):
            fp = os.path.join(TDIR, "%s_%d_%d_%d.pbf" % (layer, Z, x, y))
            if os.path.exists(fp):
                continue
            url = "https://tiles.mapillary.com/maps/vtp/%s/2/%d/%d/%d?access_token=%s" % (layer, Z, x, y, tok)
            try:
                data = urllib.request.urlopen(urllib.request.Request(url, headers=mapillary.UA), timeout=60).read()
            except Exception as e:  # noqa  (never print the URL: it carries the token)
                n_err += 1
                print("tile %s %d/%d failed: %s" % (layer, x, y, type(e).__name__ + " %s" % getattr(e, "code", "")))
                continue
            open(fp, "wb").write(data)
            n_get += 1
            time.sleep(0.05)
    print("tiles %d (%d downloaded, %d failed)" % (len(tiles), n_get, n_err))


def raw_features():
    out = []
    for fn in sorted(os.listdir(TDIR)):
        if not fn.endswith(".pbf"):
            continue
        parts = fn[:-4].split("_")
        z, x, y = int(parts[-3]), int(parts[-2]), int(parts[-1])
        data = open(os.path.join(TDIR, fn), "rb").read()
        if not data:
            continue
        for lname, feats in mvt.decode(data, z, x, y).items():
            for f in feats:
                if f["coords"]:
                    p = f["props"]
                    out.append(dict(layer=lname, value=p.get("value"), lon=f["coords"][0][0], lat=f["coords"][0][1],
                                    id=p.get("id", f.get("id")), first=p.get("first_seen_at"),
                                    last=p.get("last_seen_at")))
    # tiles overlap only at edges: the same feature id can come twice
    seen, uniq = set(), []
    for f in out:
        k = (f["id"], f["value"], round(f["lon"], 7), round(f["lat"], 7))
        if k in seen:
            continue
        seen.add(k)
        uniq.append(f)
    return uniq


class Snapper:
    """nearest selected way (and the loop, to drop what the loop already has)"""

    def __init__(self, ways):
        A, B, W = [], [], []
        for w in ways:
            P = xy(w["geom"])
            A.append(P[:-1])
            B.append(P[1:])
            W += [w["id"]] * (len(P) - 1)
        self.a, self.b, self.w = np.vstack(A), np.vstack(B), np.array(W)
        self.loop = xy(np.array(json.load(open(os.path.join(CACHE, "route.json"))))[:, :2])

    def snap(self, P):
        n = len(P)
        best = np.full(n, 1e9)
        bi = np.zeros(n, int)
        bt = np.zeros(n)
        for k in range(0, len(self.a), 500):
            d, t = seg_dist(P, self.a[k:k + 500], self.b[k:k + 500])
            j = d.argmin(1)
            dj = d[np.arange(n), j]
            m = dj < best
            best[m], bi[m], bt[m] = dj[m], j[m] + k, t[np.arange(n), j][m]
        ab = self.b[bi] - self.a[bi]
        v = P - (self.a[bi] + bt[:, None] * ab)
        cross = ab[:, 0] * v[:, 1] - ab[:, 1] * v[:, 0]
        side = np.where(cross > 0, "bal", "jobb")
        dl = poly_dist(P, self.loop)
        return self.w[bi], side, best, dl


SIGN_POINT = ("object--traffic-sign--front", "object--traffic-sign--back", "object--traffic-sign--direction-front",
              "object--traffic-sign--direction-back", "object--traffic-sign--information-parking",
              "object--sign--back")
FAR_OK = ("object--sign--advertisement", "object--support--utility-pole", "object--support--pole",
          "object--street-light", "object--sign--store", "object--banner")


def merge_radius(v):
    if v.startswith("object--support") or v.startswith("object--street-light"):
        return 6.0
    if v.startswith("object--sign--advertisement") or v.startswith("object--sign--store"):
        return 10.0
    if v.startswith("marking--"):
        return 4.0
    return 8.0


def cmd_build():
    ways = load_ways()
    raw = raw_features()
    P = xy([[f["lon"], f["lat"]] for f in raw])
    sn = Snapper(ways)
    wid, side, dist, dloop = sn.snap(P)
    keep = []
    for k, f in enumerate(raw):
        if dist[k] > 60 or dloop[k] < dist[k]:      # far from the open roads, or nearer the loop (already done)
            continue
        f.update(way=int(wid[k]), side=str(side[k]), dist=float(dist[k]), x=P[k, 0], y=P[k, 1], n=1)
        keep.append(f)
    n_raw = len(keep)
    # 1) same value close together = one object seen on several photo sequences
    keep.sort(key=lambda f: -(f["last"] or 0))
    out = []
    for f in keep:
        r = merge_radius(f["value"] or "")
        for g in out:
            if g["value"] == f["value"] and math.hypot(g["x"] - f["x"], g["y"] - f["y"]) < r:
                g["n"] += 1
                break
        else:
            out.append(f)
    n_same = len(out)
    # 2) a generic sign point next to a recognised (typed) sign is the same plate
    typed = [f for f in out if f["layer"] == "mly_map_feature_traffic_sign"]
    out2 = []
    for f in out:
        if f["value"] in SIGN_POINT and any(math.hypot(g["x"] - f["x"], g["y"] - f["y"]) < 5.0 and g["side"] == f["side"]
                                            for g in typed):
            continue
        out2.append(f)
    n_gen = len(out2)
    # 3) implausible: > 25 m from the road, except boards and poles
    out3 = [f for f in out2 if f["value"] and (f["dist"] <= 25 or f["value"].startswith(FAR_OK))]
    rows = [[f["value"], round(f["lon"], 7), round(f["lat"], 7), f["way"], f["side"], round(f["dist"], 1), f["n"]]
            for f in out3]
    rows.sort(key=lambda r: (r[3], r[1]))
    json.dump(rows, open(os.path.join(CACHE, "mly_open_features.json"), "w"), ensure_ascii=False)
    print("raw in tiles %d | near open roads %d | after same-value merge %d | after sign merge %d | after 25 m %d"
          % (len(raw), n_raw, n_same, n_gen, len(out3)))
    import collections
    c = collections.Counter(r[0] for r in rows)
    for v, n in c.most_common():
        print("  %4d  %s" % (n, v))


# ---------------------------------------------------------------- guard rails from the photos' segmentation
ITDIR = os.path.join(CACHE, "mly_open_img_tiles")
OLD_ITDIR = os.path.join(CACHE, "mly_img_tiles")          # the loop's tiles (read only)
DET_CACHE = os.path.join(CACHE, "mly_open_detections.json")
RAIL = "construction--barrier--guard-rail"


def way_tiles(pad=0.0006):
    tiles = set()
    for w in load_ways():
        g = np.array(w["geom"])
        for k in range(len(g)):
            a, b = g[k], g[min(k + 1, len(g) - 1)]
            for f in np.linspace(0, 1, 8):
                lo, la = a + (b - a) * f
                for dlo, dla in ((0, 0), (pad, 0), (-pad, 0), (0, pad), (0, -pad)):
                    tiles.add(tile_of(lo + dlo, la + dla))
    return tiles


def images():
    os.makedirs(ITDIR, exist_ok=True)
    tok = mapillary.token()
    out = {}
    for x, y in sorted(way_tiles(0.0003)):
        fp = os.path.join(OLD_ITDIR, "img_14_%d_%d.pbf" % (x, y))
        if not os.path.exists(fp):
            fp = os.path.join(ITDIR, "img_14_%d_%d.pbf" % (x, y))
        if not os.path.exists(fp):
            url = "https://tiles.mapillary.com/maps/vtp/mly1_public/2/14/%d/%d?access_token=%s" % (x, y, tok)
            try:
                data = urllib.request.urlopen(urllib.request.Request(url, headers=mapillary.UA), timeout=90).read()
            except Exception as e:  # noqa  (never print the URL)
                print("image tile %d/%d failed: %s" % (x, y, type(e).__name__))
                continue
            open(fp, "wb").write(data)
            time.sleep(0.05)
        for f in mvt.decode(open(fp, "rb").read(), 14, x, y).get("image", []):
            p = f["props"]
            if f["coords"] and p.get("id") is not None:
                out[str(p["id"])] = dict(id=str(p["id"]), lon=f["coords"][0][0], lat=f["coords"][0][1],
                                         compass=p.get("compass_angle"), pano=bool(p.get("is_pano")),
                                         t=p.get("captured_at") or 0, seq=p.get("sequence_id"))
    return list(out.values())


def chains(ways):
    """ways of the same ref joined end to end -> list of (ref, [way ids], (N,2) lonlat)"""
    by_ref = {}
    for w in ways:
        by_ref.setdefault(w["ref"], []).append(w)
    out = []
    for ref, ws in by_ref.items():
        left = {w["id"]: w for w in ws}
        while left:
            wid, w = next(iter(left.items()))
            del left[wid]
            ids, g = [wid], [tuple(p) for p in w["geom"]]
            grown = True
            while grown:
                grown = False
                for oid, o in list(left.items()):
                    og = [tuple(p) for p in o["geom"]]
                    if og[0] == g[-1]:
                        g += og[1:]; ids.append(oid)
                    elif og[-1] == g[-1]:
                        g += og[::-1][1:]; ids.append(oid)
                    elif og[-1] == g[0]:
                        g = og[:-1] + g; ids.insert(0, oid)
                    elif og[0] == g[0]:
                        g = og[::-1][:-1] + g; ids.insert(0, oid)
                    else:
                        continue
                    del left[oid]
                    grown = True
            out.append((ref, ids, np.array(g)))
    return out


def resample(P, step):
    seg = np.hypot(*np.diff(P, axis=0).T)
    s = np.r_[0, np.cumsum(seg)]
    ss = np.arange(0, s[-1] + 1e-6, step)
    return ss, np.c_[np.interp(ss, s, P[:, 0]), np.interp(ss, s, P[:, 1])]


def heading_at(S):
    d = np.gradient(S, axis=0)
    return np.degrees(np.arctan2(d[:, 0], d[:, 1])) % 360       # clockwise from north


def angdiff(a, b):
    return (a - b + 180) % 360 - 180


def pick_images(step=20.0):
    ways = load_ways()
    ims = images()
    IP = xy([[i["lon"], i["lat"]] for i in ims])
    picks = []
    for ci, (ref, ids, g) in enumerate(chains(ways)):
        P = xy(g)
        if len(P) < 2:
            continue
        ss, S = resample(P, step)
        if len(S) < 2:
            continue
        hd = heading_at(S)
        near = np.where(poly_dist(IP, P) < 15)[0]
        if not len(near):
            continue
        for k in range(len(S)):
            d = np.hypot(IP[near, 0] - S[k, 0], IP[near, 1] - S[k, 1])
            cand = near[d < step * 0.75]
            ranked = []
            dcand = d[d < step * 0.75]
            for c, dist_c in zip(cand, dcand):
                im = ims[c]
                if im["compass"] is None:
                    continue
                a = abs(angdiff(im["compass"], hd[k]))
                al = min(a, 180 - a)
                if not im["pano"] and al > 35:
                    continue
                ranked.append((im["t"] / 8.64e7 - al * 2 - dist_c * 5, im))
            ranked.sort(key=lambda r: -r[0])
            if ranked:
                picks.append(dict(ci=ci, ref=ref, ways=ids, s=float(ss[k]), lon=float(g[0][0]), im=ranked[0][1],
                                  cands=[r[1] for r in ranked[:8]], hd=float(hd[k]), x=float(S[k, 0]), y=float(S[k, 1])))
    return picks


def det_geom(b64):
    """segmentation polygon in normalised image coords: [(x, y)] with x,y in 0..1 (y down)"""
    import base64
    data = base64.b64decode(b64)
    dec = mvt.decode(data, 0, 0, 0)
    pts = []
    for lname, feats in dec.items():
        for f in feats:
            for lon, lat in f["coords"]:
                X = (lon + 180.0) / 360.0
                Y = (1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0
                pts.append((X, Y))
    return pts


def fetch_detections(ids):
    import concurrent.futures
    cache = json.load(open(DET_CACHE)) if os.path.exists(DET_CACHE) else {}
    todo = [i for i in ids if i not in cache]
    print("detections: %d cached, %d to fetch" % (len(ids) - len(todo), len(todo)))

    def one(iid):
        try:
            d = mapillary._get("/%s/detections" % iid, {"fields": "value,geometry"})
        except Exception as e:  # noqa
            return iid, None
        res = []
        for x in d.get("data", []):
            v = x.get("value")
            if v and ("barrier" in v or "guard" in v):
                try:
                    pts = det_geom(x["geometry"])
                except Exception:  # noqa
                    pts = []
                if pts:
                    a = np.array(pts)
                    res.append([v, float(a[:, 0].min()), float(a[:, 0].max()), float(a[:, 1].min()),
                                float(a[:, 1].max()), float(a[:, 0].mean()), len(a)])
            elif v:
                res.append([v])
        return iid, res

    done = 0
    with concurrent.futures.ThreadPoolExecutor(8) as ex:
        for iid, res in ex.map(one, todo):
            if res is not None:
                cache[iid] = res
            done += 1
            if done % 400 == 0:
                json.dump(cache, open(DET_CACHE, "w"))
                print("  %d/%d" % (done, len(todo)))
    json.dump(cache, open(DET_CACHE, "w"))
    return cache


def cmd_rails():
    picks = pick_images()
    print("stations with a photo:", len(picks), "| panoramas:", sum(p["im"]["pano"] for p in picks))
    det = fetch_detections(sorted({p["im"]["id"] for p in picks}))
    for rnd in range(1, 6):               # photos without any segmentation: try the next candidate
        more = set()
        for p in picks:
            if det.get(p["im"]["id"]):
                continue
            for c in p["cands"]:
                if c["id"] not in det:
                    more.add(c["id"])
                    break
                if det.get(c["id"]):
                    p["im"] = c
                    break
        if not more:
            break
        print("round", rnd, "extra photos", len(more))
        det = fetch_detections(sorted(more))
    for p in picks:
        if not det.get(p["im"]["id"]):
            for c in p["cands"]:
                if det.get(c["id"]):
                    p["im"] = c
                    break
    print("stations with segmentation:", sum(1 for p in picks if det.get(p["im"]["id"])), "of", len(picks))
    hits = []
    for p in picks:
        im = p["im"]
        dd = det.get(im["id"])
        if dd is None:
            continue
        fwd = abs(angdiff(im["compass"], p["hd"])) < 90        # camera looks along the chain direction
        for x in dd:
            if x[0] != RAIL or len(x) < 7:
                continue
            x0, x1, y0, y1, xm = x[1:6]
            if (x1 - x0) * (y1 - y0) < 0.004:                  # tiny = far away
                continue
            if im["pano"]:
                cols = np.linspace(x0, x1, 6)
                for cx in cols:
                    b = im["compass"] + (cx - 0.5) * 360
                    rel = angdiff(b, p["hd"])
                    if abs(rel) < 15 or abs(rel) > 165:
                        continue
                    hits.append([p["ci"], p["s"], "bal" if rel < 0 else "jobb", 1 if abs(rel) < 90 else -1, im["id"]])
            else:
                b = im["compass"] + (xm - 0.5) * 70
                rel = angdiff(b, im["compass"])
                side_cam = "bal" if rel < 0 else "jobb"
                side = side_cam if fwd else ("jobb" if side_cam == "bal" else "bal")
                hits.append([p["ci"], p["s"], side, 1 if fwd else -1, im["id"]])
    json.dump(dict(picks=[[p["ci"], p["ref"], p["s"], p["im"]["id"], p["im"]["pano"], p["x"], p["y"]] for p in picks],
                   hits=hits), open(os.path.join(CACHE, "mly_open_guardrail_hits.json"), "w"))
    print("guard-rail hits:", len(hits))


def lonlat(P):
    P = np.atleast_2d(P)
    return np.c_[P[:, 0] / MLON + 17.55, P[:, 1] / MLAT + LAT0]


def cmd_segments(BIN=10.0, REACH=35.0):
    """guard-rail hits -> runs along each road chain and side -> cache/mly_open_guardrails.json"""
    H = json.load(open(os.path.join(CACHE, "mly_open_guardrail_hits.json")))
    det = json.load(open(DET_CACHE))
    ch = chains(load_ways())
    out = []
    for ci, (ref, ids, g) in enumerate(ch):
        P = xy(g)
        if len(P) < 2:
            continue
        seg = np.hypot(*np.diff(P, axis=0).T)
        s_node = np.r_[0, np.cumsum(seg)]
        L = s_node[-1]
        nb = int(L / BIN) + 1
        for side in ("bal", "jobb"):
            pos = np.zeros(nb)
            neg = np.zeros(nb)
            photos = [set() for _ in range(nb)]
            hit_st = {}
            for h in H["hits"]:
                if h[0] == ci and h[2] == side:
                    hit_st.setdefault((h[1], h[4]), h[3])
            for p in H["picks"]:
                pci, pref, ps, iid = p[0], p[1], p[2], p[3]
                if pci != ci or not det.get(iid):
                    continue
                key = (ps, iid)
                if key in hit_st:
                    dr = hit_st[key]
                    a, b = sorted((ps, ps + dr * REACH))
                    k0, k1 = int(max(0, a) / BIN), int(min(L, b) / BIN)
                    pos[k0:k1 + 1] += 1
                    for k in range(k0, k1 + 1):
                        photos[k].add(iid)
                else:
                    a, b = ps - 10, ps + 10
                    k0, k1 = int(max(0, a) / BIN), int(min(L, b) / BIN)
                    neg[k0:k1 + 1] += 1
            rail = (pos > 0) & (pos >= 0.6 * neg)
            # close gaps <= 30 m, drop runs < 25 m
            k = 0
            runs = []
            while k < nb:
                if rail[k]:
                    j = k
                    while j + 1 < nb and rail[j + 1]:
                        j += 1
                    runs.append([k, j])
                    k = j + 1
                else:
                    k += 1
            merged = []
            for r in runs:
                if merged and (r[0] - merged[-1][1] - 1) * BIN <= 30:
                    merged[-1][1] = r[1]
                else:
                    merged.append(r)
            for a, b in merged:
                s0, s1 = a * BIN, min(L, (b + 1) * BIN)
                if s1 - s0 < 25:
                    continue
                p0 = np.array([np.interp(s0, s_node, P[:, 0]), np.interp(s0, s_node, P[:, 1])])
                p1 = np.array([np.interp(s1, s_node, P[:, 0]), np.interp(s1, s_node, P[:, 1])])
                ll = lonlat(np.vstack([p0, p1]))
                ims = set().union(*photos[a:b + 1])
                # the OSM way under the start and its own direction (side may flip if the way runs backwards)
                way_at = None
                acc = 0.0
                ws = {w["id"]: w for w in load_ways()}
                for wid in ids:
                    wl = ws[wid]["len"]
                    if acc + wl >= s0:
                        way_at = wid
                        break
                    acc += wl
                wg = xy(ws[way_at]["geom"]) if way_at else None
                same = True
                if wg is not None and len(wg) > 1:
                    dw = wg[-1] - wg[0]
                    k0 = min(len(P) - 2, int(np.searchsorted(s_node, s0)))
                    dc = P[min(len(P) - 1, k0 + 1)] - P[max(0, k0 - 1)]
                    same = float(np.dot(dw, dc)) >= 0
                out.append(dict(ref=ref, chain=ci, side=side, s0=round(s0), s1=round(s1), len=round(s1 - s0),
                                start=[round(ll[0, 1], 6), round(ll[0, 0], 6)], end=[round(ll[1, 1], 6), round(ll[1, 0], 6)],
                                chain_from=[round(g[0][1], 5), round(g[0][0], 5)], chain_to=[round(g[-1][1], 5), round(g[-1][0], 5)],
                                way=way_at, way_side=side if same else ("jobb" if side == "bal" else "bal"),
                                photos=sorted(ims)[:6], n_photos=len(ims)))
    json.dump(out, open(os.path.join(CACHE, "mly_open_guardrails.json"), "w"), ensure_ascii=False, indent=0)
    tot = sum(o["len"] for o in out)
    print("guard-rail runs %d, %.1f km" % (len(out), tot / 1000))
    for o in out:
        print("%-6s ch%-2d %-4s %5d-%5d m %4d m  %s -> %s  photos %d" % (o["ref"], o["chain"], o["side"], o["s0"], o["s1"],
              o["len"], o["start"], o["end"], o["n_photos"]))


if __name__ == "__main__":
    {"ways": cmd_ways, "fetch": cmd_fetch, "build": cmd_build, "rails": cmd_rails,
     "segments": cmd_segments}[sys.argv[1]]()
