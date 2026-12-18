"""trafi.py (v100) - VEDA gates and roadside speed cameras at the OSM highway=speed_camera nodes.
Shapes as Street View shows them (looked at only): the VEDA gate of road 8 north of Ajka is a portal - a grey post each side
behind the verge, a beam ~6.5 m over the road with small camera boxes under it, a cabinet at a post; on road 83 one post with
a cantilever over both lanes. The TraffiPack cameras (2026) are too new for Street View: a plain grey box on a post (my
guess). No emblems, no lettering.
    build(B, elements, to_local)  -> number built; one region builds only what stands at its own roads (within 15 m)"""
import math

import numpy as np

PORTAL = {3881204288}             # both posts; the other VEDA points: one post and a cantilever
REACH = 15.0
POST, BOX, GLASS = "det_metal", "det_clad_grey", "det_window"


def _road(B, p):
    """nearest carriageway: (foot point, direction, half width, distance) over the main road and the streets"""
    best = None
    lines = [(np.c_[B.cx, B.cy], float(B.hw))]
    for w in (B.S or {}).get("ways", ()) if B.S is not None else ():
        if w["cls"] not in ("cycleway", "service", "pedestrian") and len(w["P"]) > 1:
            lines.append((np.asarray(w["P"], float), float(w["w"]) / 2))
    for P, hw in lines:
        d = np.hypot(P[:, 0] - p[0], P[:, 1] - p[1])
        i = int(d.argmin())
        if d[i] > 60.0 or (best is not None and d[i] > best[3] + 4.0):
            continue
        for j in (i - 1, i):
            if j < 0 or j + 1 >= len(P):
                continue
            e = P[j + 1] - P[j]
            L = float(np.hypot(*e))
            if L < 1e-6:
                continue
            t = min(1.0, max(0.0, float((p - P[j]) @ e) / L ** 2))
            f = P[j] + t * e
            dd = float(np.hypot(*(p - f)))
            if best is None or dd < best[3]:
                best = (f, e / L, hw, dd)
    return best


def _post(B, q, h, r=0.14):
    zg = float(B.ground(float(q[0]), float(q[1])))
    B.g.box("det_concrete", (q[0], q[1], zg - 0.3), (0.7, 0.7, 0.36), group="phys")
    B.g.box(POST, (q[0], q[1], zg), (2 * r, 2 * r, h), group="phys")
    return zg


def _camera(B, q, z, yaw):
    """a small camera box looking along yaw, its window at the front"""
    c, s = math.cos(yaw), math.sin(yaw)
    B.g.box(BOX, (q[0], q[1], z), (0.5, 0.24, 0.24), yaw=yaw, bottom=True)
    B.g.box(GLASS, (q[0] + 0.255 * c, q[1] + 0.255 * s, z + 0.05), (0.02, 0.16, 0.14), yaw=yaw)


def veda(B, f, t, hw, side, portal):
    n = np.array([-t[1], t[0]]) * side
    yaw_r, yaw_n = math.atan2(t[1], t[0]), math.atan2(n[1], n[0])
    a = f + n * (hw + 2.2)                       # behind the verge / guardrail
    b = f - n * (hw + 2.2)
    zr = float(B.ground(float(f[0]), float(f[1])))
    za = _post(B, a, zr + 6.6 - float(B.ground(float(a[0]), float(a[1]))), 0.17)
    if portal:
        _post(B, b, zr + 6.6 - float(B.ground(float(b[0]), float(b[1]))), 0.17)
        e = b
    else:
        e = f - n * (hw - 0.6)
    m, L = (a + e) / 2, float(np.hypot(*(a - e)))
    B.g.box(POST, (m[0], m[1], zr + 6.3), (L + 0.3, 0.26, 0.3), yaw=yaw_n, bottom=True)
    for lane in (-0.5, 0.5):                     # over each lane a pair, one for each driving direction
        q = f + n * lane * hw
        for s_ in (1, -1):
            _camera(B, q + t * 0.35 * s_, zr + 5.98, yaw_r if s_ > 0 else yaw_r + math.pi)
    q = a + n * 0.55
    B.g.box(BOX, (q[0], q[1], za), (0.5, 0.8, 1.5), yaw=yaw_n, group="phys")
    B.g.box(BOX, (a[0], a[1], za + 4.4), (0.5, 0.7, 0.8), yaw=yaw_n, bottom=True)


def roadside(B, f, t, hw, side):
    """a camera housing on a post beside the lane, windows both ways"""
    n = np.array([-t[1], t[0]]) * side
    q = f + n * (hw + 1.6)
    zg = _post(B, q, 2.3, 0.08)
    yaw = math.atan2(t[1], t[0])
    B.g.box(BOX, (q[0], q[1], zg + 2.3), (0.55, 0.42, 0.85), yaw=yaw, bottom=True, group="phys")
    for s_ in (1, -1):
        for dz in (0.14, 0.5):
            c = q + t * 0.28 * s_
            B.g.box(GLASS, (c[0], c[1], zg + 2.3 + dz), (0.02, 0.26, 0.2), yaw=yaw)


def build(B, elements, to_local):
    n, seen = 0, set()
    for e in elements or ():
        t = e.get("tags") or {}
        if e.get("type") != "node" or t.get("highway") != "speed_camera" or e["id"] in seen:
            continue
        seen.add(e["id"])
        x, y = to_local(np.array([e["lon"]]), np.array([e["lat"]]))
        p = np.array([float(np.ravel(x)[0]), float(np.ravel(y)[0])])
        r = _road(B, p)
        if r is None or r[3] > REACH:
            continue
        f, d, hw, _ = r
        # a node beside the road says the side; one on the centre line: the right-hand side seen along the way
        v = float(np.array([-d[1], d[0]]) @ (p - f))
        side = (1.0 if v > 0 else -1.0) if abs(v) > 1.0 else -1.0
        is_veda = "VÉDA" in (t.get("name", "") + t.get("description", "")).upper()
        if is_veda:
            veda(B, f, d, hw, side, e["id"] in PORTAL)
        else:
            roadside(B, f, d, hw, side)
        n += 1
        print("[track] speed camera %d: %s at (%.0f, %.0f)" % (e["id"], "VEDA gate" if is_veda else "roadside", f[0], f[1]))
    B.notes["speed_cameras"] = n
    return n
