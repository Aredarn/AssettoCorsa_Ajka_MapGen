"""v93 road furniture of the open world: bus stops (OSM highway=bus_stop: a sign and, where OSM maps a shelter,
a shelter) and kilometre stones along numbered roads. Called from detail_build after the loop road's own stops."""
import math
import numpy as np

KM_GAP = 1000.0          # m between two stones of one road number
STONE_REF_CLASSES = ("primary", "secondary", "tertiary")


def _tags(el):
    return el.get("tags") or {}


def _is_stop(t):
    return t.get("highway") == "bus_stop" or (t.get("public_transport") == "platform" and t.get("bus") == "yes")


def _is_shelter(t):
    return (t.get("amenity") == "shelter" and t.get("shelter_type") in (None, "public_transport", "bus_stop")) or \
        t.get("bus_stop") == "shelter"


def bus_stops(B, elements, to_local):
    """returns (signs, shelters). Stops already built beside the loop road (B._stops_done) are skipped."""
    done = list(getattr(B, "_stops_done", []))
    stops, shel = [], []
    for el in elements:
        t = _tags(el)
        if el.get("type") != "node" or "lon" not in el:
            continue
        if _is_stop(t):
            x, y = to_local(np.array([el["lon"]]), np.array([el["lat"]]))
            stops.append((float(x[0]), float(y[0]), t.get("shelter") == "yes"))
        elif _is_shelter(t):
            x, y = to_local(np.array([el["lon"]]), np.array([el["lat"]]))
            shel.append((float(x[0]), float(y[0])))
    n = ns = 0
    placed = []
    for px, py, sh in stops:
        if any(math.hypot(px - a, py - b) < 12.0 for a, b in done + placed):
            continue
        if B.road_dist(px, py) - B.hw > 30.0:
            continue
        cx, cy, tx, ty, nx, ny, hw = B.road_frame(px, py)
        d = (px - cx) * nx + (py - cy) * ny
        side = 1.0 if d >= 0 else -1.0
        u = (px - cx) * tx + (py - cy) * ty
        lat = max(hw + 1.6, abs(d)) if abs(d) < hw + 8.0 else hw + 1.6
        qx, qy = cx + tx * u + nx * side * lat, cy + ty * u + ny * side * lat
        qx, qy = B.off_asphalt(qx, qy, 1.2)
        zg = B.ground(qx, qy)
        face = (tx * side, ty * side)
        f = np.array(face)
        r = np.array([-f[1], f[0]])
        c = np.array([qx, qy]) + f * 0.05
        z0 = zg + 1.7
        a, b = c - r * 0.25, c + r * 0.25
        B.g.box("det_metal", (qx, qy, zg - 0.3), (0.07, 0.07, 2.5), uv_full=True)
        B.g.quad("det_busstop", (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z0 + 0.5), (a[0], a[1], z0 + 0.5))
        a2, b2 = a - f * 0.02, b - f * 0.02
        B.g.quad("det_signback", (b2[0], b2[1], z0), (a2[0], a2[1], z0), (a2[0], a2[1], z0 + 0.5), (b2[0], b2[1], z0 + 0.5))
        placed.append((px, py))
        n += 1
        near_sh = sh or any(math.hypot(px - a_, py - b_) < 14.0 for a_, b_ in shel)
        if near_sh:
            yaw = math.atan2(ty, tx)
            lat2 = lat + 2.4
            x0, y0 = cx + tx * (u + 4.0) + nx * side * lat2, cy + ty * (u + 4.0) + ny * side * lat2
            if B.road_dist(x0, y0) - B.hw < 2.0:
                continue
            zs = B.ground(x0, y0)
            ox, oy = nx * side, ny * side
            back = (x0 + ox * 0.7, y0 + oy * 0.7)
            B.g.box("det_concrete", (x0, y0, zs - 0.2), (3.2, 1.6, 0.28), yaw=yaw, tile=2.7)
            B.g.box("det_wood", (back[0], back[1], zs + 0.08), (3.0, 0.1, 2.2), yaw=yaw, tile=1.0)
            for sg in (-1, 1):
                B.g.box("det_wood", (x0 + tx * 1.45 * sg, y0 + ty * 1.45 * sg, zs + 0.08), (0.1, 1.5, 2.2), yaw=yaw, tile=1.0)
            B.g.box("det_roof_iron", (x0, y0, zs + 2.28), (3.4, 1.9, 0.08), yaw=yaw, tile=1.12)
            ns += 1
    B.notes["open_bus_stops"] = n
    B.notes["open_bus_shelters"] = ns
    return n


def km_stones(B):
    """a white stone with a red cap every ~1 km on the right of every numbered main road (outside towns), none where a
    stone of the same road number stands within KM_GAP. Placed on the verge, off the asphalt."""
    S = B.S
    if not S or not S.get("ways"):
        return 0
    stones = {}
    n = 0
    for w in S["ways"]:
        ref = w.get("ref") or ""
        if not ref or w.get("town") or w.get("ring") or w.get("bridge") or w["cls"] not in STONE_REF_CLASSES:
            continue
        if w.get("gravel") or w.get("forest") or w.get("deck"):
            continue
        P = w["P"]
        if len(P) < 2:
            continue
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        if L[-1] < 60.0:
            continue
        key = ref.split(";")[0].strip()
        have = stones.setdefault(key, [])
        # candidate positions every 25 m, taken greedily at KM_GAP spacing from stones of the same road
        for sd in np.arange(15.0, L[-1] - 15.0, 25.0):
            x, y = float(np.interp(sd, L, P[:, 0])), float(np.interp(sd, L, P[:, 1]))
            if any(math.hypot(x - a, y - b) < KM_GAP for a, b in have):
                continue
            i0 = int(np.searchsorted(L, sd))
            i0 = min(max(i0, 1), len(P) - 1)
            t = P[i0] - P[i0 - 1]
            tl = math.hypot(*t) or 1.0
            tx, ty = t[0] / tl, t[1] / tl
            nx, ny = ty, -tx                                   # the right-hand side
            half = w["w"] / 2
            qx, qy = x + nx * (half + 1.3), y + ny * (half + 1.3)
            qx, qy = B.off_asphalt(qx, qy, 1.1)
            if B.road_dist(qx, qy) - B.hw < 0.9:
                continue
            zg = B.ground(qx, qy)
            yaw = math.atan2(ty, tx)
            B.g.box("det_wall_white", (qx, qy, zg - 0.1), (0.22, 0.16, 0.78), yaw=yaw, tile=0.8)
            B.g.box("det_red_brick", (qx, qy, zg + 0.68), (0.23, 0.17, 0.12), yaw=yaw, tile=0.5)
            have.append((x, y))
            n += 1
    B.notes["km_stones"] = n
    return n
