"""
signplan.py (v102) - which traffic signs are really put up. Used where trackcfg has sign_plan=True (Veszprem).

The user, v101: "a lot of the signs are superfluous and often in the wrong place". Two sources put them up side by side: rules (a give-way sign at every
end of every OSM piece, two crossing signs at every zebra) and the photo detections (one point per photo series: the same sign several times, metres
off, and the arrows of traffic islands on the verge). Here every sign is only asked for (city.sign, detail_build.mapillary*); flush() decides:
  - give way / stop: one for each road that really ends on a main road; not on service roads, tracks, paths
  - roundabout: one per entry; crossing: only at a zebra the map has, without signals, on a main road, one per direction
  - photo detections: never what a rule puts up anyway; the island arrows, direction and parking plates not at all; the others once per road and direction
    within a distance that suits the sign, on the right side of the traffic, 1.2 m from the kerb, never in a junction
  - no more than four posts within 25 m
"""
import math

import numpy as np

import trackcfg as TC

NO_PHOTO = ("yield", "stop", "r_roundabout", "i_ped", "r_keepright", "r_straight", "r_right", "r_left", "i_dir", "i_interchange", "nostop", "nopark", "i_park", "closed", "i_bus")
GAP = dict(priority=250.0, priority_end=150.0, noovertake=250.0, oneway=60.0, noentry=40.0, r_bike=150.0, r_weight=300.0, r_notruck=300.0, w_children=250.0,
           w_deer=500.0, w_danger=300.0, w_ped=250.0, w_bike=250.0, w_bump=200.0, w_uneven=300.0, w_signals=250.0, w_roundabout=250.0)
MAINCLS = ("motorway", "trunk", "primary", "secondary", "tertiary")
SIDECLS = MAINCLS + ("unclassified", "residential", "primary_link", "secondary_link", "trunk_link", "tertiary_link")


def on():
    return bool(TC.T.get("sign_plan"))


def ask(B, p, face, faces, h_top, size, post, src, info):
    B.__dict__.setdefault("_signs_asked", []).append(dict(p=np.asarray(p, float)[:2].copy(), f=np.asarray(face, float) / max(float(np.linalg.norm(face)), 1e-9), faces=list(faces),
                                                          h=h_top, size=size, post=post, src=src, info=info or {}))


def _key(q):
    k = q["faces"][0].replace("det_sg_", "").replace("det_", "")
    if "r_roundabout" in "".join(q["faces"]):
        return "rb_entry"
    return "crossing" if k == "sign_crossing" else k


def _place(B, q):
    """the right-hand verge of the road the sign belongs to, 1.2 m from its edge; None if there is a junction"""
    import roadnet as NET
    cx, cy, tx, ty, nx, ny, hw = B.road_frame(float(q["p"][0]), float(q["p"][1]))
    d = abs((q["p"][0] - cx) * nx + (q["p"][1] - cy) * ny)
    if d > hw + 12.0:
        return None, None
    t = np.array([tx, ty])
    v = -q["f"]                                            # the way the drivers go who read it
    v = t if float(v @ t) >= 0 else -t
    r = np.array([v[1], -v[0]])
    S = B.S
    for back in (0.0, -5.0, 5.0, -10.0, 10.0, -16.0):
        c = np.array([cx, cy]) + v * back
        p = c + r * (hw + 1.2)
        if S is None or S.get("net") is None:
            return p, -v
        f = NET.field_at(S, np.array([p, p + v * 5.0, p - v * 5.0]))
        if f[0] > 0.6 and f[1] > 0.4 and f[2] > 0.4 and B.road_dist(float(p[0]), float(p[1])) > B.hw + 0.4:
            return p, -v
    return None, None


def flush(B, log=print):
    A = B.__dict__.pop("_signs_asked", None)
    if not A:
        return
    import city as CT
    out, n = [], {}

    def no(why):
        n[why] = n.get(why, 0) + 1

    def near(p, f, key, r, dot=0.5):
        return any(o["key"] == key and float(o["f"] @ f) > dot and math.hypot(*(o["p"] - p)) < r for o in out)

    def crowd(p, r=25.0):
        return sum(1 for o in out if math.hypot(*(o["p"] - p)) < r)
    A = [dict(q, key=_key(q)) for q in A]
    # 1. what the rules ask for, the important first
    order = dict(rb_entry=0, stop=1, crossing=3)
    order["yield"] = 2
    for q in sorted((q for q in A if q["src"] == "rule"), key=lambda q: order.get(q["key"], 5)):
        k, w, m = q["key"], q["info"].get("way"), q["info"].get("main")
        if k in ("yield", "stop") and w is not None:
            if w["cls"] not in SIDECLS or w.get("aux") or w.get("gravel"):
                no("give way on a yard or path"); continue
            if isinstance(m, dict) and m["cls"] not in MAINCLS and not m.get("ring"):
                no("give way where no main road is met"); continue
            if near(q["p"], q["f"], "yield", 22.0) or near(q["p"], q["f"], "stop", 22.0) or near(q["p"], q["f"], "rb_entry", 25.0):
                no("second give way of one entry"); continue
        if k == "rb_entry" and near(q["p"], q["f"], "rb_entry", 12.0):
            no("second sign of one roundabout entry"); continue
        if k == "crossing":
            if q["info"].get("zebra") != "osm" or (w is not None and w["cls"] not in MAINCLS):
                no("crossing not on the map or on a side street"); continue
            if near(q["p"], q["f"], "crossing", 30.0):
                no("second crossing sign"); continue
        if k == "priority":
            if near(q["p"], q["f"], "priority", GAP["priority"]):
                no("priority sign repeated"); continue
        if k not in ("rb_entry", "stop", "yield") and crowd(q["p"]) >= 4:
            no("four posts there already"); continue
        out.append(q)
    n_rule = len(out)
    # 2. the photo detections that add something
    for q in (q for q in A if q["src"] == "photo"):
        k = q["key"]
        if k in NO_PHOTO or k.startswith("chev"):
            no("photo: %s" % k); continue
        p, f = _place(B, q)
        if p is None:
            no("photo: in a junction or off the road"); continue
        kk, way = (None, None)
        if B.sidx is not None:
            kk, d = B.sidx.query(float(p[0]), float(p[1]), 2)
            i, dl = B.nearest(float(p[0]), float(p[1]))
            if kk is not None and d - B.S["shw"][kk] < dl - B.hw_at(i):
                way = B.S["ways"][int(B.S["swid"][kk])]
        cls = way["cls"] if way else "primary"
        if cls not in MAINCLS + ("residential", "unclassified", "primary_link", "secondary_link", "trunk_link"):
            no("photo: beside a path or yard"); continue
        if k in ("priority", "priority_end", "noovertake") and cls not in MAINCLS:
            no("photo: %s on a side street" % k); continue
        if k in ("oneway", "noentry") and not (way and way.get("oneway")):
            no("photo: %s on a two-way street" % k); continue
        if near(p, f, k, GAP.get(k, 150.0)):
            no("photo: the same sign again"); continue
        if any(float(o["f"] @ f) > 0.3 and math.hypot(*(o["p"] - p)) < 14.0 for o in out) or crowd(p) >= 4:
            no("photo: no room beside the others"); continue
        out.append(dict(q, p=p, f=f))
    for q in out:
        CT._sign_draw(B, q["p"], q["f"], q["faces"], q["h"], q["size"], q["post"])
    B.notes["signs_put_up"] = len(out)
    log("[track] signs: %d asked for, %d put up (%d by rule, %d from photos)" % (len(A), len(out), n_rule, len(out) - n_rule))
    for k, v in sorted(n.items(), key=lambda t: -t[1]):
        log("[track]   left out, %s: %d" % (k, v))
