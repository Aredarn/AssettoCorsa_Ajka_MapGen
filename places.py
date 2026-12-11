"""
places.py - places the driver knows by heart, built as they are (trackcfg "known_places"; the driver told where and what):

  Szent Istvan u. 59, Tosokberend: the yellow block of flats - ground floor and three storeys, three staircases on
  the front, balconies at the back, a red tiled hip roof - at the foot of the slope down from the street; the access
  road runs down along its front; its 14 garages (two rows of seven facing each other) on the yard between it and the
  next block; the meadow round it, no trees on it.
  Kele u. 15: the family house and its fenced yard; 15/A: the small house, two parking places in front of it.

  init(to_local, to_lonlat, cache_dir)   the geometry, from the OSM outlines
  patch(data, name)        the OSM data as it is there (applied to every OSM file the build reads): the access road
                           moved to the house front (OSM drew it through the block's corner, so the block was dropped
                           as standing on the street), the car park given to the garages, the aisle 6 m wide, the
                           parking places of 15/A added, the buildings marked as built here
  custom(tags)             the key of a building built here (detail_build.houses hands it over)
  build_building(B, key, P), build_extras(B)
  clear_mask(X, Y)         no trees on the meadow, the yard, the garages
  make_textures(tex_dir), MATERIALS
All of it generated here; nothing copied.
"""
import math

import numpy as np

STATE = {}
MATERIALS = ["det_wall_59", "det_wall_59b", "det_garage_door", "det_hnum_59", "det_hnum_15", "det_hnum_15a",
             "det_soffit"]
FH = 2.9                 # storey height


def cfg():
    import trackcfg as TC
    return TC.T.get("known_places") or {}


# ------------------------------------------------------------------ geometry from the OSM outlines
def _poly(e, to_local):
    g = [p for p in (e.get("geometry") or []) if p]
    if len(g) < 3:
        return None
    X, Y = to_local(np.array([p["lon"] for p in g]), np.array([p["lat"] for p in g]))
    P = np.c_[X, Y]
    if np.allclose(P[0], P[-1]):
        P = P[:-1]
    return P


def frame(P):
    """oriented rectangle of an outline: centre, unit long axis u, unit short axis v, half length a, half width b"""
    P = np.asarray(P, float)
    c = P.mean(0)
    Q = P - c
    w, V = np.linalg.eigh(Q.T @ Q)
    u = V[:, 1] / np.linalg.norm(V[:, 1])
    v = np.array([-u[1], u[0]])
    s, t = Q @ u, Q @ v
    c = c + u * (s.max() + s.min()) / 2 + v * (t.max() + t.min()) / 2
    return c, u, v, (s.max() - s.min()) / 2, (t.max() - t.min()) / 2


def _seg_dist(p, A, B):
    ab = B - A
    t = np.clip(((p - A) @ ab) / max(float(ab @ ab), 1e-9), 0, 1)
    return float(np.hypot(*(A + ab * t - p))), A + ab * t, ab / max(np.linalg.norm(ab), 1e-9)


def init(to_local, to_lonlat, cache_dir, log=print):
    """read the outlines and the streets round the places; work out the new access road, the garages, the meadow,
    the yard and the parking places"""
    c = cfg()
    STATE.clear()
    if not c:
        return
    import json
    import os
    els = {}
    for fn in ("loop_osm.json", "osm_area.json", "town_osm.json", "ms_buildings_area.json"):
        p = os.path.join(cache_dir, fn)
        if os.path.exists(p):
            for e in json.load(open(p, encoding="utf-8")).get("elements", []):
                els.setdefault((e["type"], e["id"]), e)
    STATE.update(to_local=to_local, to_lonlat=to_lonlat, ways={}, drop=set(), tag={}, add=[], clear=[], garages=[],
                 houses={}, yard=None, pads=[])
    hw = [(e, _poly(e, to_local) if False else None) for e in ()]
    highways = []
    for e in els.values():
        if e["type"] == "way" and "highway" in e.get("tags", {}) and e.get("geometry"):
            g = [p for p in e["geometry"] if p]
            X, Y = to_local(np.array([p["lon"] for p in g]), np.array([p["lat"] for p in g]))
            highways.append((e, np.c_[X, Y]))

    def ms_near(at, r=15.0):
        """the Microsoft footprint at (lat, lon): their ids are running numbers, another download moves them"""
        x_, y_ = to_local(np.array([at[1]]), np.array([at[0]]))
        q = np.array([float(np.ravel(x_)[0]), float(np.ravel(y_)[0])])
        best = None
        for k_, e in els.items():
            if e["type"] == "way" and -9000000 < e["id"] <= -1000000 and e.get("geometry"):
                g0 = e["geometry"][0]
                if abs(g0["lat"] - at[0]) > 0.002 or abs(g0["lon"] - at[1]) > 0.003:
                    continue
                d_ = float(np.hypot(*(_poly(e, to_local).mean(0) - q)))
                if d_ < r and (best is None or d_ < best[0]):
                    best = (d_, e["id"])
        if best is None:
            log("places: no Microsoft footprint at", at)
        return None if best is None else best[1]

    def nearest_street(pt, classes=("residential", "unclassified", "living_street", "tertiary", "secondary")):
        best = None
        for e, Q in highways:
            if e["tags"]["highway"] not in classes:
                continue
            if np.hypot(*(Q - pt).T).min() > 200:
                continue
            for j in range(len(Q) - 1):
                d, q, t = _seg_dist(pt, Q[j], Q[j + 1])
                if best is None or d < best[0]:
                    best = (d, q, t, e)
        return best

    # ---- the block of flats, its access road, the garages, the meadow
    bk = c.get("block")
    if bk:
        A = _poly(els[("way", bk["osm"])], to_local)
        cA, u, v, a, b = frame(A)
        acc = c["access"]
        road = _poly(els[("way", acc["way"])], to_local) if False else None
        e_road = els[("way", acc["way"])]
        g = [p for p in e_road["geometry"] if p]
        R0 = np.c_[to_local(np.array([p["lon"] for p in g]), np.array([p["lat"] for p in g]))]
        # the front: the long side towards the access road
        f = v if (R0.mean(0) - cA) @ v > 0 else -v
        if u @ (R0[-1] - R0[0]) < 0:
            u = -u                                       # u runs down the access road
        F0 = cA - u * a + f * b                          # front face, its end at the street
        off = float(acc.get("front", 7.5))
        P_road = lambda s: F0 + u * s + f * off           # noqa: E731
        nb = acc.get("next_block")
        Bb = _poly(els[("way", nb)], to_local) if nb else None
        s_end_a = 2 * a
        if Bb is not None:
            sB = (Bb - F0) @ u
            s_gap = (s_end_a + float(sB.min())) / 2       # the gap between the two blocks
            s_far = float(sB.max()) + 6.0
        else:
            s_gap, s_far = s_end_a + 6.0, s_end_a + 40.0
        J = P_road(s_gap)
        new_road = [R0[0], J, P_road(s_gap + (s_far - s_gap) * 0.4), P_road(s_far)]
        STATE["ways"][acc["way"]] = (new_road, {})
        aisle_len = 46.0
        d_aisle = -f
        STATE["ways"][acc["aisle"]] = ([J, J + d_aisle * aisle_len], {"width": "9"})     # the garages' concrete yard
        if acc.get("lot"):
            STATE["drop"].add(acc["lot"])
        STATE["tag"][bk["osm"]] = {"bakony:place": "block"}
        if nb:
            STATE["tag"][nb] = {"bakony:keep": "yes"}
        # garages: two rows of seven along the aisle, behind the blocks, doors facing the aisle
        n_g = int(acc.get("garages", 14))
        per_row = (n_g + 1) // 2
        back = max(2 * b, float(((Bb - F0) @ -f).max()) if Bb is not None else 2 * b)   # deepest back face
        start = off + back + 1.5
        rows = []
        for side in (-1.0, 1.0):
            n_row = per_row if side < 0 else n_g - per_row
            rows.append(dict(J=J, d=d_aisle, side=side * u, start=start, n=n_row, lat0=4.5, depth=6.0, width=3.0))
        STATE["garages"] = rows
        STATE["block"] = dict(P=A, c=cA, u=u, v=f, a=a, b=b, spec=bk)
        # the meadow: round the blocks and the garages, behind them and in front down to the road
        span = s_far + 15.0
        mead = [F0 + u * -12.0 + f * (off + 6.0), F0 + u * span + f * (off + 6.0),
                F0 + u * span - f * (start + 24.0 + 30.0), F0 + u * -12.0 - f * (start + 24.0 + 30.0)]
        STATE["clear"].append(np.array(mead))
        log("places: block %s (%.0f x %.0f m), access road along its front at %.1f m, %d garages, meadow %.0f x %.0f m" % (
            bk.get("name", ""), 2 * a, 2 * b, off, n_g, span + 12.0, off + start + 60.0))

    # ---- building heights the driver knows (Ajka centre: the ten-storey towers, the five-storey row, the post)
    for bid, lv in (c.get("levels") or {}).items():
        STATE["tag"].setdefault(int(bid), {}).update({"building:levels": str(lv)})
        if lv >= 5:
            STATE["tag"][int(bid)].update({"building": "apartments"})
    if c.get("levels"):
        log("places: storeys of %d buildings set" % len(c["levels"]))
    # ---- open forecourts (fuel stations, the driver's places): no trees there - (lat, lon, radius m)
    import trackcfg as TCc_
    for la_, lo_, r_ in TCc_.T.get("clear_spots") or ():
        cx_, cy_ = to_local(np.array([lo_]), np.array([la_]))
        t_ = np.linspace(0, 2 * np.pi, 24, endpoint=False)
        STATE.setdefault("clear", []).append(np.c_[float(np.ravel(cx_)[0]) + r_ * np.cos(t_), float(np.ravel(cy_)[0]) + r_ * np.sin(t_)])
    # ---- buildings OSM and the Microsoft footprints lack, traced on the aerial photo (lat, lon corners)
    import trackcfg as TC_
    for i_ in TC_.T.get("drop_buildings") or ():          # footprints under a landmark built on its own
        STATE["drop"].add(int(i_))
    for at_ in TC_.T.get("drop_buildings_at") or ():
        i_ = ms_near(at_, 20.0)
        if i_ is not None:
            STATE["drop"].add(int(i_))
    xbs_ = list(c.get("extra_buildings", ())) + list(TC_.T.get("extra_buildings") or ())
    for k, xb in enumerate(xbs_):
        ll_ = np.asarray(xb["poly"], float)
        X_, Y_ = to_local(ll_[:, 1], ll_[:, 0])
        tags_ = {"building": xb.get("building", "industrial"), "source": "aerial_trace"}
        if xb.get("levels"):
            tags_["building:levels"] = str(xb["levels"])
        if xb.get("name"):
            tags_["name"] = xb["name"]
        tags_.update(xb.get("tags", {}))
        STATE["add"].append(_element(-900000500 - k, np.c_[X_, Y_], tags_, to_lonlat))
    if xbs_:
        log("places: %d buildings traced on the aerial photo added" % len(xbs_))
    # ---- right-turn slip lanes with an island (Ajka, Fo ut / Petofi u. / Csingeri ut / Beke u.)
    for sl in c.get("slips", ()):
        try:
            way_a, way_b = els[("way", sl["a"])], els[("way", sl["b"])]
            ga = [p for p in way_a["geometry"] if p]
            gb = [p for p in way_b["geometry"] if p]
            A = np.c_[to_local(np.array([p["lon"] for p in ga]), np.array([p["lat"] for p in ga]))]
            Bp = np.c_[to_local(np.array([p["lon"] for p in gb]), np.array([p["lat"] for p in gb]))]
            cc = np.asarray(to_local(np.array([sl["at"][1]]), np.array([sl["at"][0]])), float).ravel()

            def arm(P, dist):
                """the point `dist` m along the way from the junction end, and the unit direction there"""
                if np.hypot(*(P[0] - cc)) > np.hypot(*(P[-1] - cc)):
                    P = P[::-1]
                L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
                q = np.array([np.interp(dist, L, P[:, 0]), np.interp(dist, L, P[:, 1])])
                return q, (q - cc) / max(np.linalg.norm(q - cc), 1e-9)
            qa, ua = arm(A, sl.get("da", 34.0))
            qb, ub = arm(Bp, sl.get("db", 30.0))
            pa = ub - (ub @ ua) * ua
            pa /= max(np.linalg.norm(pa), 1e-9)
            pb = ua - (ua @ ub) * ub
            pb /= max(np.linalg.norm(pb), 1e-9)
            S0 = qa + pa * sl.get("lane", 1.7)
            E0 = qb + pb * sl.get("lane", 1.7)
            bis = (ua + ub) / max(np.linalg.norm(ua + ub), 1e-9)
            apex = sl.get("apex", 16.0)
            kb = (apex - 0.25 * ((S0 - cc) @ bis) - 0.25 * ((E0 - cc) @ bis)) / 0.5
            K = cc + bis * kb
            ts = np.linspace(0, 1, 16)
            curve = [(1 - t) ** 2 * S0 + 2 * (1 - t) * t * K + t ** 2 * E0 for t in ts]
            STATE["add"].append(_element(-900000100 - len(STATE["add"]), np.array(curve), {
                "highway": sl.get("cls", "secondary_link"), "oneway": "yes", "width": str(sl.get("width", 4.2)),
                "bakony:place": "slip"}, to_lonlat, closed=False))
            log("places: right-turn slip lane %s -> %s, its middle %.0f m from the junction" % (sl["a"], sl["b"], apex))
        except Exception as e:  # noqa
            log("places: slip lane skipped:", e)
    # ---- the houses (Kele u. 15 and 15/A), the yard, the parking places
    for hs in c.get("houses", ()):
        key = ("way", hs["osm"] if "osm" in hs else ms_near(hs["ms_at"]))
        e = els.get(key)
        if e is None:
            log("places: house %s not in the data" % hs.get("name"))
            continue
        P = _poly(e, to_local)
        cH, u, v, a, b = frame(P)
        ns = nearest_street(cH)
        if ns is None:
            continue
        dS, qS, tS, eS = ns
        f = (qS - cH) / max(np.linalg.norm(qS - cH), 1e-9)          # towards the street
        # the house's axes: the front is the side facing the street
        if abs(f @ u) > abs(f @ v):
            u, v, a, b = v, -u, b, a
        if f @ v < 0:
            v = -v
        if u[0] * v[1] - u[1] * v[0] < 0:
            u = -u
        sid = e["id"]
        STATE["tag"][sid] = {"bakony:place": "house:%s" % hs["name"]}
        STATE["houses"][hs["name"]] = dict(P=P, c=cH, u=u, v=v, a=a, b=b, spec=hs, street=(qS, tS, eS["tags"].get("name")),
                                           dS=dS)
        if hs.get("parking"):
            # in front of the house at the street: 2.7 m per car, 5 m deep, from the street's edge
            half = float(_street_halfwidth(eS["tags"]))
            nrm = np.array([-tS[1], tS[0]])
            if nrm @ (cH - qS) < 0:
                nrm = -nrm
            along = float((cH - qS) @ tS)
            q0 = qS + tS * along
            w = 2.7 * int(hs["parking"])
            d0, d1 = half - 0.3, half + 5.0
            pad = [q0 - tS * w / 2 + nrm * d0, q0 + tS * w / 2 + nrm * d0, q0 + tS * w / 2 + nrm * d1, q0 - tS * w / 2 + nrm * d1]
            STATE["pads"].append(np.array(pad))
            STATE["add"].append(_element(-900000001 - len(STATE["pads"]), pad, {"amenity": "parking", "parking": "surface",
                                                                                 "bakony:place": "pads"}, to_lonlat))
    if c.get("yard"):
        hs = [STATE["houses"][n] for n in c["yard"] if n in STATE["houses"]]
        hs = [h for h in hs if np.hypot(*(h["c"] - hs[0]["c"])) < 80.0]
        if hs:
            h0 = hs[0]
            u, v = h0["u"], h0["v"]
            pts = np.vstack([h["P"] for h in hs])
            s, t = (pts - h0["c"]) @ u, (pts - h0["c"]) @ v
            # from 1 m behind the street's edge (the fence) to 9 m behind the houses, 3 m beside them
            qS, tS, _ = h0["street"]
            half = 2.75
            t_front = float((qS - h0["c"]) @ v) - half - 1.2
            s0, s1, tb = s.min() - 3.0, s.max() + 3.0, t.min() - 9.0

            def clear_of_streets(sv, tv):
                pt = h0["c"] + u * sv + v * tv
                ns = nearest_street(pt)
                return ns is None or ns[0] > _street_halfwidth(ns[3]["tags"]) + 1.0
            for _ in range(40):                          # no edge of the yard on a street: pull it in (not past the houses)
                ok = True
                tq = np.linspace(tb, t_front - 1.5, 8)
                if s0 < s.min() - 0.6 and not all(clear_of_streets(s0, q) for q in tq):
                    s0 += 0.5
                    ok = False
                if s1 > s.max() + 0.6 and not all(clear_of_streets(s1, q) for q in tq):
                    s1 -= 0.5
                    ok = False
                if tb < t.min() - 1.0 and not all(clear_of_streets(q, tb) for q in np.linspace(s0, s1, 8)):
                    tb += 0.5
                    ok = False
                if ok:
                    break
            box = [(s0, tb), (s1, tb), (s1, t_front), (s0, t_front)]
            Y = np.array([h0["c"] + u * p + v * q for p, q in box])
            STATE["yard"] = dict(P=Y, u=u, v=v, c=h0["c"], t_front=t_front, s0=s0, s1=s1, t_back=tb)
            STATE["clear"].append(Y)
    for P in STATE["pads"]:
        STATE["clear"].append(P)


def _street_halfwidth(t):
    try:
        import streets as ST
        return ST._width(t, t.get("highway") if t.get("highway") in ST.CLASS else "residential") / 2
    except Exception:  # noqa
        return 2.75


def _element(eid, P, tags, to_lonlat, closed=True):
    P = np.asarray(P, float)
    if closed:
        lo, la = to_lonlat(np.r_[P[:, 0], P[0, 0]], np.r_[P[:, 1], P[0, 1]])
        nodes = [int(eid) * 10 - k for k in range(len(P))] + [int(eid) * 10]
    else:
        lo, la = to_lonlat(P[:, 0], P[:, 1])
        nodes = [int(eid) * 100 - k for k in range(len(P))]
    return dict(type="way", id=int(eid), tags=dict(tags), nodes=nodes,
                geometry=[dict(lat=float(b), lon=float(a)) for a, b in zip(lo, la)])


def patch(data, name=""):
    """the OSM data as it is at the places (see the module docstring)"""
    if not STATE or not data or "elements" not in data:
        return data
    tl = STATE["to_lonlat"]
    out = []
    for e in data["elements"]:
        if e.get("type") == "way":
            if e["id"] in STATE["drop"]:
                continue
            if e["id"] in STATE["ways"]:
                P, tags = STATE["ways"][e["id"]]
                P = np.asarray(P, float)
                n = len(e.get("geometry") or [])
                if n and n != len(P):                   # keep the node count (ids are shared with other ways)
                    L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
                    s = np.linspace(0, L[-1], n)
                    P = np.c_[np.interp(s, L, P[:, 0]), np.interp(s, L, P[:, 1])]
                lo, la = tl(P[:, 0], P[:, 1])
                e = dict(e, geometry=[dict(lat=float(b), lon=float(a)) for a, b in zip(lo, la)],
                         tags=dict(e.get("tags", {}), **tags))
            if e["id"] in STATE["tag"]:
                e = dict(e, tags=dict(e.get("tags", {}), **STATE["tag"][e["id"]]))
        out.append(e)
    if name == "osm_area.json":
        have = {(e["type"], e["id"]) for e in out}
        out += [e for e in STATE["add"] if (e["type"], e["id"]) not in have]
    return dict(data, elements=out)


def car_spots(keys, row=0, gap=0.35):
    """the driver's cars in front of the garages (row 0: the side of the yellow block), nose to the door, one per
    garage from the first: [(key, x, y, yaw)]"""
    rows = STATE.get("garages") or ()
    if not rows:
        return []
    import carmodels as CMD
    r = rows[row]
    J, dd, side = np.asarray(r["J"]), np.asarray(r["d"]), np.asarray(r["side"])
    out = []
    for k, key in enumerate(keys[:r["n"]]):
        L = CMD.MODELS[key]["L"]
        c = J + dd * (r["start"] + (k + 0.5) * r["width"]) + side * (r["lat0"] - gap - L / 2)
        out.append((key, float(c[0]), float(c[1]), math.atan2(side[1], side[0])))
    return out


def custom(tags):
    return (tags or {}).get("bakony:place")


def keep(tags):
    return (tags or {}).get("bakony:keep") == "yes" or custom(tags) is not None


def clear_mask(X, Y):
    X, Y = np.asarray(X, float), np.asarray(Y, float)
    m = np.zeros(len(X), bool)
    for P in STATE.get("clear", ()):
        x0, y0 = P.min(0) - 1
        x1, y1 = P.max(0) + 1
        k = np.nonzero((X > x0) & (X < x1) & (Y > y0) & (Y < y1))[0]
        if not len(k):
            continue
        inside = np.zeros(len(k), bool)
        n = len(P)
        for i in range(n):
            ax, ay = P[i]
            bx, by = P[(i + 1) % n]
            cond = (ay > Y[k]) != (by > Y[k])
            xi = ax + (Y[k] - ay) * (bx - ax) / np.where(by - ay == 0, 1e-12, by - ay)
            inside ^= cond & (X[k] < xi)
        m[k] |= inside
    return m


# ------------------------------------------------------------------ building
def build_building(B, key, P):
    """called by detail_build.houses for a building marked here"""
    if key == "block" and STATE.get("block"):
        _block(B, STATE["block"])
        return True
    if key.startswith("house:"):
        h = STATE["houses"].get(key[6:])
        if h:
            _house(B, h)
            return True
    return False


def build_extras(B):
    """the garages, the yard with its fence, the house numbers"""
    n = 0
    for row in STATE.get("garages", ()):
        n += _garage_row(B, row)
    if STATE.get("yard"):
        _yard(B, STATE["yard"])
    B.notes["place_garages"] = n


def _quad_uv(B, mat, p, uv, group="vis", double=False):
    B.g.quad(mat, *[tuple(map(float, q)) for q in p], uv=uv, group=group, double=double)


def _wall(B, mat, a, b, z0, z1, tile=2.7, group="phys", out=None, s0=0.0):
    """a vertical wall from a to b (seen from the side `out` points to)"""
    L = float(np.hypot(*(b - a)))
    q = [(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)]
    d = (b - a) / max(L, 1e-9)
    nrm = np.array([d[1], -d[0]])
    if out is not None and nrm @ out < 0:
        q = [q[1], q[0], q[3], q[2]]
    uv = ((s0 / tile, z0 / tile), ((s0 + L) / tile, z0 / tile), ((s0 + L) / tile, z1 / tile), (s0 / tile, z1 / tile))
    if out is not None and nrm @ out < 0:
        uv = (uv[1], uv[0], uv[3], uv[2])
    B.g.quad(mat, *q, uv=uv, group=group)


def _panel(B, mat, c, along, out, w, z0, z1, o=0.04, uv=((0, 0), (1, 0), (1, 1), (0, 1))):
    """a flat rectangle on a wall: centre c (2-D) on the wall line, `along` the wall, facing `out`"""
    a = c - along * w / 2 + out * o
    b = c + along * w / 2 + out * o
    q = [(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)]
    nrm = np.array([along[1], -along[0]])
    if nrm @ out < 0:
        q = [q[1], q[0], q[3], q[2]]
        uv = (uv[1], uv[0], uv[3], uv[2])
    B.g.quad(mat, *q, uv=uv)


def _window(B, c, along, out, w, h, zb, lit_p, rng, shutter=True):
    mat = "det_window_lit" if rng.random() < lit_p else "det_window"
    _panel(B, mat, c, along, out, w, zb, zb + h, 0.03)
    yaw = math.atan2(along[1], along[0])
    s = c + out * 0.07
    B.g.box("det_concrete", (s[0], s[1], zb - 0.07), (w + 0.12, 0.16, 0.07), yaw=yaw, uv_full=True)      # sill
    if shutter:
        r = c + out * 0.06
        B.g.box("det_wall_59b" if False else "det_concrete", (r[0], r[1], zb + h), (w + 0.04, 0.12, 0.2), yaw=yaw, uv_full=True)


def _hip_roof(B, c, u, v, a, b, z_eave, pitch, over, mat="det_roof_clay"):
    """hip roof over the rectangle (centre c, axes u v, half sizes a >= b), eaves `over` m out; soffits, gutters"""
    if a < b:                                            # the ridge along the longer side
        u, v, a, b = v, -u, b, a
    A_, B_ = a + over, b + over
    h = B_ * math.tan(math.radians(pitch))
    zr = z_eave + h
    r0, r1 = c - u * max(A_ - B_, 0.05), c + u * max(A_ - B_, 0.05)
    E = [c - u * A_ - v * B_, c + u * A_ - v * B_, c + u * A_ + v * B_, c - u * A_ + v * B_]
    Z = lambda p, z: (float(p[0]), float(p[1]), float(z))                  # noqa: E731
    sl = B_ / math.cos(math.radians(pitch))
    # long slopes
    for (e0, e1, q0, q1, sg) in ((E[0], E[1], r0, r1, -1), (E[2], E[3], r1, r0, 1)):
        Lw = float(np.hypot(*(e1 - e0)))
        tq0, tq1 = float((q0 - e0) @ ((e1 - e0) / Lw)), float((q1 - e0) @ ((e1 - e0) / Lw))
        B.g.quad(mat, Z(e0, z_eave), Z(e1, z_eave), Z(q1, zr), Z(q0, zr),
                 uv=((0, 0), (Lw / 2.2, 0), (tq1 / 2.2, sl / 2.2), (tq0 / 2.2, sl / 2.2)))
    # hips
    for (e0, e1, q) in ((E[1], E[2], r1), (E[3], E[0], r0)):
        Lw = float(np.hypot(*(e1 - e0)))
        B.g.tri(mat, Z(e0, z_eave), Z(e1, z_eave), Z(q, zr), uv=((0, 0), (Lw / 2.2, 0), (Lw / 4.4, sl / 2.2)))
    # soffit (under the eaves) and fascia
    W = [c - u * a - v * b, c + u * a - v * b, c + u * a + v * b, c - u * a + v * b]
    for i in range(4):
        e0, e1, w0, w1 = E[i], E[(i + 1) % 4], W[i], W[(i + 1) % 4]
        B.g.quad("det_soffit", Z(w0, z_eave - 0.02), Z(w1, z_eave - 0.02), Z(e1, z_eave - 0.02), Z(e0, z_eave - 0.02), double=True)
        B.g.quad("det_soffit", Z(e0, z_eave - 0.2), Z(e1, z_eave - 0.2), Z(e1, z_eave + 0.02), Z(e0, z_eave + 0.02), double=True)
        B.g.tube("det_metal", [Z(e0 + (e0 - c) * 0.0, z_eave - 0.08), Z(e1, z_eave - 0.08)], 0.06, sides=4)    # gutter
    return zr, h


def _block(B, blk):
    """the yellow block of flats: ground floor + three storeys, three staircases on the front (door, canopy, steps,
    the landing windows, the house number on the middle one), windows with sills and shutter boxes, balconies at the
    back, small windows on the gable ends, cellar windows, the red tiled hip roof with chimneys and aerials, gutters
    and down pipes"""
    spec = blk["spec"]
    c, u, v, a, b = blk["c"], blk["u"], blk["v"], blk["a"], blk["b"]        # v: the front (towards the road)
    rng = np.random.default_rng(59)
    corners = [c - u * a - v * b, c + u * a - v * b, c + u * a + v * b, c - u * a + v * b]
    gz = np.array([B.ground(float(p[0]), float(p[1])) for p in corners] + [B.ground(float(c[0]), float(c[1]))])
    floor = float(np.median(gz)) + 0.45
    z_lo = float(gz.min()) - 0.4
    levels = int(spec.get("levels", 4))
    top = floor + levels * FH + 0.3
    # socle and walls
    for i in range(4):
        p0, p1 = corners[i], corners[(i + 1) % 4]
        out = (p0 + p1) / 2 - c
        out /= np.linalg.norm(out)
        _wall(B, "det_socle", p0, p1, z_lo, floor + 0.35, out=out)
        _wall(B, "det_wall_59", p0, p1, floor + 0.35, top, tile=3.0, out=out)
        _wall(B, "det_soffit", p0 + out * 0.02, p1 + out * 0.02, top - 0.32, top - 0.02, tile=2.0, group="vis", out=out)
    L = 2 * a
    n_st = int(spec.get("stairs", 3))
    stairs = [-a + L * (2 * k + 1) / (2 * n_st) for k in range(n_st)]
    front = c + v * b
    back = c - v * b
    # ---- front: staircases and windows
    for k, s in enumerate(stairs):
        p = front + u * s
        _panel(B, "det_wall_59b", p, u, v, 2.6, floor + 0.35, top - 0.32, 0.015,
               uv=((0, 0), (2.6 / 3.0, 0), (2.6 / 3.0, (top - floor) / 3.0), (0, (top - floor) / 3.0)))
        _panel(B, "det_door", p, u, v, 1.7, floor, floor + 2.35, 0.05)
        q = p + v * 0.7
        B.g.box("det_concrete", (q[0], q[1], floor - 1.0), (2.8, 1.4, 1.0), yaw=math.atan2(u[1], u[0]), tile=2.7)   # landing
        for st in range(3):                                                    # steps down to the path
            q = p + v * (1.55 + 0.32 * st)
            B.g.box("det_concrete", (q[0], q[1], floor - 1.0), (2.4, 0.32, max(0.05, 0.85 - 0.17 * (st + 1))),
                    yaw=math.atan2(u[1], u[0]), tile=2.7)
        q = p + v * 0.75
        B.g.box("det_concrete", (q[0], q[1], floor + 2.6), (3.0, 1.5, 0.15), yaw=math.atan2(u[1], u[0]), uv_full=True)   # canopy
        lamp = p + v * 0.12
        B.g.box("det_lamp", (lamp[0], lamp[1], floor + 2.4), (0.3, 0.12, 0.14), yaw=math.atan2(u[1], u[0]), uv_full=True)
        for fl in range(levels - 1):                                           # landing windows, half a storey up
            zb = floor + fl * FH + FH * 0.5 + 0.9
            _window(B, p, u, v, 1.2, 1.0, zb, 0.6, rng, shutter=False)
        if k == len(stairs) // 2:
            num = p + u * 1.25
            _panel(B, "det_hnum_59", num, u, v, 0.42, floor + 2.05, floor + 2.33, 0.05)
    for side, wall_c, out in ((1, front, v), (-1, back, -v)):
        m = int((L - 1.0) // 3.0)
        pan = L / m
        for k in range(m):
            s = -a + (k + 0.5) * pan
            if side > 0 and min(abs(s - st) for st in stairs) < 1.9:
                continue
            p = wall_c + u * s
            balc = side < 0 and spec.get("balconies", True) and k % 2 == 1 and min(abs(s - st) for st in stairs) > 2.0
            for fl in range(levels):
                z = floor + fl * FH
                if balc and fl >= 1:
                    _panel(B, "det_window_lit" if rng.random() < 0.3 else "det_window", p - u * 0.55, u, out, 0.9, z + 0.05, z + 2.25, 0.03)
                    _panel(B, "det_window", p + u * 0.6, u, out, 1.1, z + 0.9, z + 2.25, 0.03)
                    hw_, dp = min(1.45, pan / 2 - 0.05), 1.3
                    yaw = math.atan2(u[1], u[0])
                    sc = p + out * (dp / 2)
                    B.g.box("det_concrete", (sc[0], sc[1], z - 0.18), (2 * hw_, dp, 0.18), yaw=yaw, uv_full=True, bottom=True)
                    fc = p + out * (dp - 0.04)
                    B.g.box("det_wall_59b", (fc[0], fc[1], z), (2 * hw_, 0.08, 1.0), yaw=yaw, uv_full=True)      # parapet
                    for sg in (-1, 1):
                        sp = p + u * (sg * (hw_ - 0.04)) + out * (dp / 2)
                        B.g.box("det_wall_59b", (sp[0], sp[1], z), (0.08, dp, 1.0), yaw=yaw, uv_full=True)
                    if rng.random() < 0.25:                                    # a satellite dish
                        dsh = p + u * (hw_ - 0.35) + out * (dp - 0.3)
                        B.g.box("det_concrete", (dsh[0], dsh[1], z + 1.0), (0.55, 0.06, 0.55), yaw=yaw + 0.5, uv_full=True)
                    continue
                if balc and fl == 0:
                    _window(B, p, u, out, 1.5, 1.4, z + 0.85, 0.3, rng)
                    continue
                _window(B, p, u, out, 1.5, 1.4, z + 0.85, 0.3, rng)
            # cellar window
            cw = p + u * 0.6
            _panel(B, "det_wire", cw, u, out, 0.7, floor - 0.05, floor + 0.3, 0.03)
    # gable ends: two small windows a storey
    for sg in (-1, 1):
        ec = c + u * sg * a
        out = u * sg
        for fl in range(levels):
            z = floor + fl * FH
            for t in (-b * 0.35, b * 0.35):
                _window(B, ec + v * t, v, out, 0.7, 0.9, z + 1.25, 0.2, rng, shutter=False)
    # roof: red tiles, 32 degrees, chimneys and aerials, down pipes
    zr, h = _hip_roof(B, c, u, v, a, b, top, float(spec.get("roof_pitch", 32.0)), 0.5)
    for k, s in enumerate(stairs):
        for t in (-b * 0.32, b * 0.32):
            q = c + u * (s + (1.6 if t > 0 else -1.6)) + v * t
            zs = top + (b + 0.5 - abs(t)) * math.tan(math.radians(float(spec.get("roof_pitch", 32.0))))
            B.g.box("det_red_brick", (q[0], q[1], zs - 0.4), (0.55, 0.55, zr - zs + 1.3), yaw=math.atan2(u[1], u[0]), tile=1.0)
            B.g.box("det_concrete", (q[0], q[1], zr + 0.9), (0.7, 0.7, 0.08), yaw=math.atan2(u[1], u[0]), uv_full=True)
        if k != 1:
            q = c + u * (s + 0.8)
            B.g.tube("det_metal", [(q[0], q[1], zr - 0.1), (q[0], q[1], zr + 2.2)], 0.025, sides=3)
            for zz, w in ((zr + 1.7, 1.2), (zr + 2.0, 0.9)):
                B.g.tube("det_metal", [tuple(q - u * w / 2) + (zz,), tuple(q + u * w / 2) + (zz,)], 0.015, sides=3)
    for p in corners + [c - v * b, c + v * b]:
        out = (p - c) / max(np.linalg.norm(p - c), 1e-9)
        q = p + out * 0.25
        B.g.tube("det_metal", [(q[0], q[1], top - 0.1), (q[0], q[1], z_lo + 0.4)], 0.05, sides=4)
    B.notes["place_block"] = 1


def _house(B, h):
    """a family house (Kele u. 15) or a small one (15/A): one storey, windows with sills and shutter boxes, the door
    with a porch roof on the street side, a hip (or, small, gable) roof of red tiles, a chimney, gutters"""
    spec = h["spec"]
    c, u, v, a, b = h["c"], h["u"], h["v"], h["a"], h["b"]
    rng = np.random.default_rng(abs(hash(spec["name"])) % (2 ** 31))
    corners = [c - u * a - v * b, c + u * a - v * b, c + u * a + v * b, c - u * a + v * b]
    gz = np.array([B.ground(float(p[0]), float(p[1])) for p in corners] + [B.ground(float(c[0]), float(c[1]))])
    floor = float(np.median(gz)) + (0.5 if not spec.get("small") else 0.3)
    z_lo = float(gz.min()) - 0.4
    top = floor + (2.95 if not spec.get("small") else 2.6)
    wall = spec.get("wall", "det_wall_beige" if not spec.get("small") else "det_wall_white")
    for i in range(4):
        p0, p1 = corners[i], corners[(i + 1) % 4]
        out = (p0 + p1) / 2 - c
        out /= np.linalg.norm(out)
        _wall(B, "det_socle", p0, p1, z_lo, floor + 0.2, out=out)
        _wall(B, wall, p0, p1, floor + 0.2, top, tile=2.7, out=out)
        e = p1 - p0
        L = float(np.hypot(*e))
        along = e / L
        m = max(1, int((L - 1.0) // 3.2))
        street_side = out @ v > 0.7
        for k in range(m):
            t = (k + 0.5) * L / m
            p = p0 + along * t
            if street_side and abs(t - L / 2) < 1.0:
                continue
            _window(B, p, along, out, 1.3 if not spec.get("small") else 1.0, 1.3 if not spec.get("small") else 1.1,
                    floor + 0.9, 0.25, rng)
        if street_side:
            p = p0 + along * (L / 2)
            _panel(B, "det_door", p, along, out, 1.0, floor, floor + 2.15, 0.05)
            q = p + out * 0.7
            B.g.box("det_concrete", (q[0], q[1], floor - 0.6), (2.0, 1.4, 0.6), yaw=math.atan2(along[1], along[0]), tile=2.7)
            B.g.box("det_roof_clay", (q[0], q[1], floor + 2.35), (2.2, 1.5, 0.12), yaw=math.atan2(along[1], along[0]), uv_full=True)
            key = "det_hnum_15a" if spec.get("small") else "det_hnum_15"
            _panel(B, key, p + along * 0.9, along, out, 0.36, floor + 1.75, floor + 2.0, 0.05)
    if spec.get("small"):
        # gable roof along the long axis
        if a < b:
            u, v, a, b = v, -u, b, a
        over, pitch = 0.4, 35.0
        A_, B_ = a + over, b + over
        hh = B_ * math.tan(math.radians(pitch))
        Z = lambda p, z: (float(p[0]), float(p[1]), float(z))                # noqa: E731
        r0, r1 = c - u * A_, c + u * A_
        sl = B_ / math.cos(math.radians(pitch))
        for sg in (-1, 1):
            e0, e1 = c - u * A_ + v * sg * B_, c + u * A_ + v * sg * B_
            q = [Z(e0, top), Z(e1, top), Z(r1, top + hh), Z(r0, top + hh)]
            if sg > 0:
                q = [q[1], q[0], q[3], q[2]]
            B.g.quad("det_roof_clay", *q, uv=((0, 0), (2 * A_ / 2.2, 0), (2 * A_ / 2.2, sl / 2.2), (0, sl / 2.2)))
        for sg in (-1, 1):                                                       # gable triangles
            g0, g1, gt = c + u * sg * a - v * b, c + u * sg * a + v * b, c + u * sg * a
            tri = [Z(g0, top), Z(g1, top), Z(gt, top + b * math.tan(math.radians(pitch)))]
            if sg < 0:
                tri = tri[::-1]
            B.g.tri(wall, *tri, uv=((0, 0), (1, 0), (0.5, 0.5)))
        zr = top + hh
    else:
        zr, _ = _hip_roof(B, c, u, v, a, b, top, 33.0, 0.6)
    q = c - v * b * 0.3 + u * a * 0.3
    zs = top + (b + 0.5 - b * 0.3) * math.tan(math.radians(33.0))
    B.g.box("det_red_brick", (q[0], q[1], zs - 0.5), (0.5, 0.5, max(0.8, zr - zs + 0.9)), yaw=math.atan2(u[1], u[0]), tile=1.0)
    B.notes["place_houses"] = B.notes.get("place_houses", 0) + 1


def _garage_row(B, row):
    """a row of garages along the aisle: rendered walls, flat roof falling to the back with a fascia, up-and-over
    doors in four colours, a concrete apron strip"""
    J, d, side = row["J"], row["d"], row["side"]
    n, w, dep, lat0 = row["n"], row["width"], row["depth"], row["lat0"]
    rng = np.random.default_rng(14 + int(side @ np.array([1.0, 0.0]) * 10))
    yaw = math.atan2(d[1], d[0])
    for k in range(n):
        s0 = row["start"] + k * w
        f0 = J + d * s0 + side * lat0                    # front corners
        f1 = J + d * (s0 + w) + side * lat0
        b0, b1 = f0 + side * dep, f1 + side * dep
        cen = (f0 + f1 + b0 + b1) / 4
        zg = min(B.ground(float(f0[0]), float(f0[1])), B.ground(float(f1[0]), float(f1[1])))
        zb = min(zg, B.ground(float(cen[0]), float(cen[1]))) - 0.4
        floor = zg + 0.05
        hf, hb = 2.55, 2.3
        out_front = -side
        # walls: back, the side walls (the first and every one after), the front pillars and lintel
        _wall(B, "det_wall_white", b0, b1, zb, floor + hb, out=side)
        for (p, q, o) in ((f0, b0, -d), (f1, b1, d)):
            pts = [(p[0], p[1], zb), (q[0], q[1], zb), (q[0], q[1], floor + hb), (p[0], p[1], floor + hf)]
            nrm = np.array([(q - p)[1], -(q - p)[0]])
            if nrm @ o < 0:
                pts = [pts[1], pts[0], pts[3], pts[2]]
            B.g.quad("det_wall_white", *pts, group="phys")
        _wall(B, "det_wall_white", f0, f1, floor + 2.15, floor + hf, out=out_front)
        for p in (f0, f1):
            _wall(B, "det_wall_white", p, p + d * (0.25 if p is f0 else -0.25), zb, floor + 2.15, out=out_front)
        col = int(rng.choice(4, p=[0.35, 0.3, 0.2, 0.15]))
        dc = (f0 + f1) / 2 - side * 0.0
        uv = ((col / 4.0, 0), ((col + 1) / 4.0, 0), ((col + 1) / 4.0, 1), (col / 4.0, 1))
        _panel(B, "det_garage_door", dc + side * 0.12, d, out_front, w - 0.5, floor, floor + 2.15, 0.0, uv=uv)
        # roof slab with a fascia, falling to the back
        r = [f0 - side * 0.25, f1 - side * 0.25, b1 + side * 0.15, b0 + side * 0.15]
        zz = [floor + hf + 0.12, floor + hf + 0.12, floor + hb + 0.12, floor + hb + 0.12]
        q = [(p[0], p[1], z) for p, z in zip(r, zz)]
        nz = np.cross(np.subtract(q[1], q[0]), np.subtract(q[2], q[0]))[2]
        if nz < 0:
            q = q[::-1]
        B.g.quad("det_roof_grey", *q, uv=((0, 0), (1.5, 0), (1.5, 3.0), (0, 3.0)))
        _wall(B, "det_concrete", r[0], r[1], floor + hf - 0.05, floor + hf + 0.14, out=out_front, group="vis")
        # the concrete apron in front of the door
        ap = [f0, f1, f1 - side * 1.6, f0 - side * 1.6]
        za = [B.ground(float(p[0]), float(p[1])) + 0.04 for p in ap]
        qa = [(p[0], p[1], z) for p, z in zip(ap, za)]
        if np.cross(np.subtract(qa[1], qa[0]), np.subtract(qa[2], qa[0]))[2] < 0:
            qa = qa[::-1]
        B.g.quad("det_concrete", *qa)
    return n


def _yard(B, y):
    """the yard of Kele u. 15 (and 15/A): a lawn behind a fence - brick pillars and boards where it faces a street,
    with the car gate and a garden gate on the front, open at the parking places of 15/A - wire on posts round the
    rest; a paved drive to the house"""
    u, v, c = y["u"], y["v"], y["c"]
    s0, s1, tf, tb = y["s0"], y["s1"], y["t_front"], y["t_back"]
    W = lambda s, t: c + u * s + v * t                                 # noqa: E731
    gate_c, gate_w = (s0 + s1) / 2 + (s1 - s0) * 0.22, 3.6
    ped_c = gate_c - gate_w / 2 - 1.2
    pads = STATE.get("pads", ())

    def in_pad(p):
        for P in pads:
            q = np.asarray(P, float)
            cen = q.mean(0)
            if np.hypot(*(p - cen)) < 0.5 * np.hypot(*(q.max(0) - q.min(0))) + 0.8:
                return True
        return False
    edges = [((s0, tf), (s1, tf), "front"), ((s1, tf), (s1, tb), None), ((s1, tb), (s0, tb), None), ((s0, tb), (s0, tf), None)]
    for (sa, ta), (sb, tb_), role in edges:
        A_, B_ = W(sa, ta), W(sb, tb_)
        L = float(np.hypot(*(B_ - A_)))
        e = (B_ - A_) / max(L, 1e-9)
        out = np.array([e[1], -e[0]])
        if out @ ((A_ + B_) / 2 - c) < 0:
            out = -out
        mid = (A_ + B_) / 2
        street = role == "front" or B.road_dist(float(mid[0] + out[0] * 3.0), float(mid[1] + out[1] * 3.0)) < B.hw + 1.5
        yaw = math.atan2(e[1], e[0])
        k = max(1, int(round(L / 2.4)))
        for j in range(k):
            p0, p1 = A_ + e * L * j / k, A_ + e * L * (j + 1) / k
            pm = (p0 + p1) / 2
            if in_pad(pm):
                continue
            z0 = B.ground(float(p0[0]), float(p0[1]))
            z1 = B.ground(float(p1[0]), float(p1[1]))
            zb = min(z0, z1)
            sm = float((pm - c) @ u)
            gate = role == "front" and (abs(sm - gate_c) < gate_w / 2 or abs(sm - ped_c) < 0.6)
            if street:
                B.g.box("det_red_brick", (p0[0], p0[1], z0 - 0.3), (0.38, 0.38, 1.95), yaw=yaw, tile=1.0)
                if gate:
                    B.g.quad("det_metal", (p0[0], p0[1], zb + 0.08), (p1[0], p1[1], zb + 0.08), (p1[0], p1[1], zb + 1.5),
                             (p0[0], p0[1], zb + 1.5), uv=((0, 0), (L / k, 0), (L / k, 1.0), (0, 1.0)), double=True)
                    continue
                a_, b_ = p0 + e * 0.19, p1 - e * 0.19
                B.g.box("det_red_brick", (pm[0], pm[1], zb - 0.3), (L / k - 0.38, 0.3, 0.75), yaw=yaw, tile=1.0)
                B.g.quad("det_wood", (a_[0], a_[1], zb + 0.5), (b_[0], b_[1], zb + 0.5), (b_[0], b_[1], zb + 1.55),
                         (a_[0], a_[1], zb + 1.55), uv=((0, 0), (L / k, 0), (L / k, 1.0), (0, 1.0)), double=True)
            else:
                B.g.box("det_metal", (p0[0], p0[1], z0 - 0.3), (0.06, 0.06, 1.75), yaw=yaw, uv_full=True)
                for zz in (0.25, 0.8, 1.35):
                    B.g.tube("det_wire", [(p0[0], p0[1], z0 + zz), (p1[0], p1[1], z1 + zz)], 0.01, sides=3)
    # paved drive from the gate to the house
    hs = STATE["houses"]
    h0 = next(iter(hs.values()))
    t_house = float((h0["c"] - c) @ v) + h0["b"]
    k = max(2, int((tf - t_house) / 1.0))
    ts = np.linspace(t_house + 0.2, tf, k + 1)
    P0 = np.array([W(gate_c - 1.5, t) for t in ts])
    P1 = np.array([W(gate_c + 1.5, t) for t in ts])
    V = np.r_[np.c_[P0, [B.ground(float(p[0]), float(p[1])) + 0.035 for p in P0]],
              np.c_[P1, [B.ground(float(p[0]), float(p[1])) + 0.035 for p in P1]]]
    F = []
    for i in range(k):
        F += [(i, i + 1, k + 2 + i), (i, k + 2 + i, k + 1 + i)]
    F = np.array(F, np.int64)
    dd = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])[:, 2] < 0
    F[dd] = F[dd][:, [0, 2, 1]]
    UV = np.r_[np.c_[np.zeros(k + 1), ts / 1.5], np.c_[np.full(k + 1, 2.0), ts / 1.5]]
    B.g.add("det_paver", V, F, UV, "vis")


# ------------------------------------------------------------------ textures
def make_textures(tex_dir):
    import os
    from PIL import Image, ImageDraw, ImageFont
    rng = np.random.default_rng(5959)
    src = os.path.join(tex_dir, "det_wall_yellow_diff.png")
    if os.path.exists(src):
        A = np.asarray(Image.open(src).convert("RGB"), np.float32)
    else:
        A = np.full((256, 256, 3), 200.0, np.float32) * (0.95 + 0.1 * rng.random((256, 256, 1)))
    lum = A.mean(-1, keepdims=True) / max(float(A.mean()), 1.0)
    yel = np.array([226, 186, 84], np.float32)
    och = np.array([196, 146, 62], np.float32)
    Image.fromarray(np.clip(lum * yel, 0, 255).astype(np.uint8)).save(os.path.join(tex_dir, "det_wall_59_diff.png"))
    Image.fromarray(np.clip(lum * och, 0, 255).astype(np.uint8)).save(os.path.join(tex_dir, "det_wall_59b_diff.png"))
    Image.new("RGB", (8, 8), (236, 232, 222)).save(os.path.join(tex_dir, "det_soffit_diff.png"))
    # up-and-over garage doors, four colours side by side (brown, off-white, green, grey-blue), horizontal ribs
    W, H = 512, 256
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    cols = [(112, 74, 46), (214, 210, 198), (58, 96, 62), (96, 110, 124)]
    for i, col in enumerate(cols):
        x0 = i * W // 4
        d.rectangle((x0, 0, x0 + W // 4 - 1, H - 1), fill=col)
        for y in range(8, H, 14):
            sh = tuple(int(cc * 0.82) for cc in col)
            d.line((x0 + 4, y, x0 + W // 4 - 5, y), fill=sh, width=3)
        d.rectangle((x0, 0, x0 + W // 4 - 1, H - 1), outline=(70, 70, 70), width=4)
        d.rectangle((x0 + W // 8 - 8, H // 2 - 4, x0 + W // 8 + 8, H // 2 + 4), fill=(40, 40, 40))     # handle
    A = np.asarray(im, np.float32) * (0.9 + 0.12 * rng.random((H, W, 1)))
    Image.fromarray(np.clip(A, 0, 255).astype(np.uint8)).save(os.path.join(tex_dir, "det_garage_door_diff.png"))
    # house numbers: blue enamel plates, white digits
    for key, txt in (("59", "59"), ("15", "15"), ("15a", "15/A")):
        im = Image.new("RGB", (160, 100), (24, 64, 140))
        d = ImageDraw.Draw(im)
        d.rectangle((3, 3, 156, 96), outline=(240, 240, 240), width=4)
        try:
            fnt = ImageFont.truetype("arialbd.ttf", 66 if len(txt) <= 2 else 50)
        except Exception:  # noqa
            fnt = ImageFont.load_default()
        bb = d.textbbox((0, 0), txt, font=fnt)
        d.text(((160 - (bb[2] - bb[0])) / 2 - bb[0], (100 - (bb[3] - bb[1])) / 2 - bb[1]), txt, fill=(245, 245, 245), font=fnt)
        im.save(os.path.join(tex_dir, "det_hnum_%s_diff.png" % key))
