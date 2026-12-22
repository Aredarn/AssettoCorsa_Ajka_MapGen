"""
town_extras.py - what a road through towns and an industrial area needs and the Bakony forest loop never did
(Ajka - Kolontar - Devecser map; switched on with trackcfg "town_extras"):

  * roundabouts (OSM junction=roundabout): the whole ring as drivable asphalt, a kerbed grass island, and the first
    ~90 m of every arm; the ground under them is levelled to one plane (build_track calls roundabout_pads)
  * the main roads that leave ours at junctions (primary / secondary / links) - detail_build only draws the minor ones
  * cycle paths (highway=cycleway) for their whole length
  * high-voltage lines (power=line): lattice towers with three cross arms, six conductors and the earth wire
  * the industrial skyline up to ~750 m from the road: chimneys, storage tanks, silos, water towers, masts, and
    the big buildings (factory halls, housing blocks) the 150 m detail corridor does not reach
  * traffic lights (highway=traffic_signals)
Everything is placed from OpenStreetMap geometry ((c) OpenStreetMap contributors, ODbL); heights come from the
"height" / "building:levels" tags where they exist and from typical values otherwise.
"""
import math

import numpy as np

DRIVE_W = {"trunk": 7.5, "primary": 7.0, "secondary": 6.5, "tertiary": 6.0, "unclassified": 5.0, "residential": 4.5,
           "living_street": 4.0, "service": 3.5, "trunk_link": 5.0, "primary_link": 5.0, "secondary_link": 4.5,
           "tertiary_link": 4.5}
MAIN = ("trunk", "primary", "secondary", "trunk_link", "primary_link", "secondary_link", "tertiary_link")
RING_W = 6.0                 # circulatory carriageway of a single-lane roundabout
PAD_EXTRA = 2.5              # levelled ground beyond the outer edge of the ring
FAR_REACH = 760.0            # skyline objects: up to here from the road (the terrain ends at 800 m)
SKY_REACH = 1100.0           # chimneys, masts, the biggest halls


# ------------------------------------------------------------------------------------------------ helpers
def _line(e, to_local):
    g = [p for p in (e.get("geometry") or []) if p]
    if len(g) < 2:
        return None
    X, Y = to_local(np.array([p["lon"] for p in g]), np.array([p["lat"] for p in g]))
    return np.c_[X, Y]


def _node(e, to_local):
    X, Y = to_local(np.array([e["lon"]]), np.array([e["lat"]]))
    return np.array([float(X[0]), float(Y[0])])


def _num(s, default):
    try:
        return float(str(s).replace(",", ".").split()[0].rstrip("m"))
    except Exception:  # noqa
        return default


ODD = 0.1


def find_roundabouts(elements, to_local, nearest):
    """-> [dict(c=(x, y), R, pts=ring vertices)] for the roundabouts our road passes through"""
    segs = []
    for e in elements:
        t = e.get("tags", {})
        if e["type"] == "way" and t.get("junction") in ("roundabout", "circular") and "highway" in t:
            L = _line(e, to_local)
            if L is not None:
                segs.append(L)
    clusters = []
    for L in segs:
        hit = [k for k, C in enumerate(clusters)
               if np.hypot(C[:, None, 0] - L[None, :, 0], C[:, None, 1] - L[None, :, 1]).min() < 1.5]
        if hit:
            merged = np.vstack([clusters[k] for k in hit] + [L])
            clusters = [C for k, C in enumerate(clusters) if k not in hit] + [merged]
        else:
            clusters.append(L)
    out = []
    for C in clusters:
        if len(C) < 5:
            continue
        m = C.mean(0)
        Q = C - m
        A = np.c_[Q, np.ones(len(Q))]
        sol, *_ = np.linalg.lstsq(A, -(Q ** 2).sum(1), rcond=None)       # x^2 + y^2 + a x + b y + c = 0
        cx, cy = -sol[0] / 2, -sol[1] / 2
        R = math.sqrt(max(cx * cx + cy * cy - sol[2], 0.0))
        if not 6.0 <= R <= 60.0:
            continue
        if min(nearest(float(p[0]), float(p[1]))[1] for p in C) > 10.0:
            continue
        dev = float(np.abs(np.hypot(Q[:, 0] - cx, Q[:, 1] - cy) - R).max())
        # odd: no circle in reality (Palma utca's oval, Veszprem's drop): keeps its own line, built as a street ring
        out.append(dict(c=np.array([cx + m[0], cy + m[1]]), R=float(R), pts=C, dev=dev, odd=dev > ODD * R))
    return out


def _plane(c, R, x, y, z):
    """least-squares plane through the road samples around a roundabout: z = a (x - cx) + b (y - cy) + d"""
    sel = np.hypot(x - c[0], y - c[1]) < R + 18.0
    if sel.sum() < 6:
        k = int(np.argmin(np.hypot(x - c[0], y - c[1])))
        return 0.0, 0.0, float(z[k])
    A = np.c_[x[sel] - c[0], y[sel] - c[1], np.ones(int(sel.sum()))]
    sol, *_ = np.linalg.lstsq(A, z[sel], rcond=None)
    a, b = float(np.clip(sol[0], -0.06, 0.06)), float(np.clip(sol[1], -0.06, 0.06))
    return a, b, float(np.mean(z[sel] - a * (x[sel] - c[0]) - b * (y[sel] - c[1])))


def roundabout_pads(elements, to_local, nearest, x, y, z, hw):
    """terrain points that level the ground under every roundabout: (points (n, 2), heights (n,), [outline polygons])"""
    P, Z, polys = [], [], []
    for rb in find_roundabouts(elements, to_local, nearest):
        c, R = rb["c"], rb["R"]
        a, b, d = _plane(c, R, x, y, z)
        ro = R + RING_W / 2 + PAD_EXTRA
        ang = np.linspace(0, 2 * math.pi, max(24, int(2 * math.pi * ro / 3.0)), endpoint=False)
        ring = np.c_[c[0] + ro * np.cos(ang), c[1] + ro * np.sin(ang)]
        gx, gy = np.meshgrid(np.arange(-ro, ro + 0.1, 3.0), np.arange(-ro, ro + 0.1, 3.0))
        G = np.c_[gx.ravel(), gy.ravel()]
        G = G[np.hypot(G[:, 0], G[:, 1]) < ro - 1.0] + c
        Q = np.vstack([ring, G])
        ok = np.array([nearest(float(q[0]), float(q[1]))[1] > hw + 0.8 for q in Q])
        Q = Q[ok]
        P.append(Q)
        Z.append(a * (Q[:, 0] - c[0]) + b * (Q[:, 1] - c[1]) + d - 0.03)
        polys.append(ring)
    if not P:
        return np.zeros((0, 2)), np.zeros(0), []
    return np.vstack(P), np.concatenate(Z), polys


def cyl(B, mat, c, r0, r1, z0, z1, sides=12, cap=True, tile=4.0, group="vis"):
    """upright (tapered) cylinder, optional flat top"""
    ang = np.linspace(0, 2 * math.pi, sides, endpoint=False)
    V, UV = [], []
    for k in range(sides + 1):
        a = ang[k % sides]
        V += [(c[0] + r0 * math.cos(a), c[1] + r0 * math.sin(a), z0), (c[0] + r1 * math.cos(a), c[1] + r1 * math.sin(a), z1)]
        u = k / sides * max(1.0, round(2 * math.pi * r0 / tile))
        UV += [(u, z0 / tile), (u, z1 / tile)]
    F = []
    for k in range(sides):
        a_, b_, c_, d_ = 2 * k, 2 * k + 2, 2 * k + 3, 2 * k + 1
        F += [[a_, b_, c_], [a_, c_, d_]]
    B.g.add(mat, V, F, UV, group)
    if cap:
        V = [(c[0], c[1], z1)] + [(c[0] + r1 * math.cos(a), c[1] + r1 * math.sin(a), z1) for a in ang]
        F = [[0, 1 + k, 1 + (k + 1) % sides] for k in range(sides)]
        B.g.add(mat, V, F, [(0.5, 0.5)] + [(0.5 + 0.5 * math.cos(a), 0.5 + 0.5 * math.sin(a)) for a in ang], group)


def strip(B, pts, width, zfun, mat="det_asphalt", group="road", tile=(2.52, 12.0), sides=None):
    """flat ribbon along a polyline; zfun(x, y) -> surface height. Pieces over our own carriageway are left out.
    sides: slopes of this width down into the ground on both sides (the ribbon hung 7-8 cm over the grass, open below);
    then pieces beyond the built ground are left out as well"""
    pts = np.asarray(pts, float)
    if len(pts) < 2:
        return 0.0
    d = np.gradient(pts, axis=0)
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
    nrm = np.c_[-d[:, 1], d[:, 0]]
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(pts, axis=0).T))]
    V, UV = [], []
    for k in range(len(pts)):
        for s in (-1, 1):
            q = pts[k] + nrm[k] * (width / 2) * s
            V.append((q[0], q[1], zfun(q[0], q[1])))
            UV.append(((s + 1) / 2 * width / tile[0], L[k] / tile[1]))
    n2 = len(V)
    has = B.c.get("has_ground") if sides else None
    if sides:
        for k in range(len(pts)):
            for s in (-1, 1):
                q = pts[k] + nrm[k] * (width / 2 + sides) * s
                V.append((q[0], q[1], min(B.ground(q[0], q[1]), V[2 * k + (s + 1) // 2][2]) - 0.06))
                UV.append(((width + (s * (width + 2 * sides))) / 2 / tile[0], L[k] / tile[1]))
    F = []
    for k in range(len(pts) - 1):
        m = (pts[k] + pts[k + 1]) / 2
        i, dd = B.nearest(float(m[0]), float(m[1]))
        if dd < B.hw_at(i) - 0.5 or (has is not None and not has(float(m[0]), float(m[1]))):
            continue
        a, b, c, e = 2 * k, 2 * k + 1, 2 * k + 2, 2 * k + 3
        F += [[a, c, e], [a, e, b]]
        if sides:
            for o in (0, 1):
                F += [[n2 + a + o, n2 + c + o, c + o], [n2 + a + o, c + o, a + o]]
    if not F:
        return 0.0
    V, F = np.array(V), np.array(F)
    p0, p1, p2 = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    dn = np.cross(p1 - p0, p2 - p0)[:, 2] < 0
    F[dn] = F[dn][:, [0, 2, 1]]
    B.g.add(mat, V, F, UV, group)
    return float(L[-1])


def _road_z(B, lift=0.05):
    """surface height for roads that join ours: the ground, eased to our road's height within 8 m of its edge"""
    def f(px, py):
        i, dd = B.nearest(float(px), float(py))
        w = float(np.clip(1.0 - (dd - B.hw_at(i)) / 8.0, 0, 1))
        return (B.ground(px, py) + lift) * (1 - w) + (B.cz[i] + 0.02) * w
    return f


def _resample(P, step=2.0):
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    if L[-1] < step:
        return P, L
    s = np.arange(0, L[-1] + 0.01, step)
    return np.c_[np.interp(s, L, P[:, 0]), np.interp(s, L, P[:, 1])], s


# ------------------------------------------------------------------------------------------------ roads
def roundabouts(B, elements, ways, to_local, arms=True):
    rbs = find_roundabouts(elements, to_local, B.nearest)
    zf = _road_z(B, 0.06)
    n_arm = 0
    for rb in rbs:
        c, R = rb["c"], rb["R"]
        a, b, d = _plane(c, R, B.cx, B.cy, B.cz)

        def pz(px, py, lift=0.035):
            return a * (px - c[0]) + b * (py - c[1]) + d + lift
        ri, ro = R - RING_W / 2, R + RING_W / 2
        n = max(32, int(2 * math.pi * ro / 2.0))
        ang = np.linspace(0, 2 * math.pi, n, endpoint=False)
        V, UV, F = [], [], []
        for k in range(n):
            ca, sa = math.cos(ang[k]), math.sin(ang[k])
            for r in (ri, ro):
                px, py = c[0] + r * ca, c[1] + r * sa
                V.append((px, py, pz(px, py)))
                UV.append((px / 4.0, py / 4.0))
        for k in range(n):
            k2 = (k + 1) % n
            am = ang[k] + math.pi / n
            mid = c + R * np.array([math.cos(am), math.sin(am)])
            i, dd = B.nearest(float(mid[0]), float(mid[1]))
            if dd < B.hw_at(i) - 0.6:
                continue                                           # our own carriageway runs here
            F += [[2 * k, 2 * k + 1, 2 * k2 + 1], [2 * k, 2 * k2 + 1, 2 * k2]]
        if F:
            B.g.add("det_asphalt", V, F, UV, "road")
        # island: kerb 0.14 m, lawn domed towards the middle
        if ri > 2.0:
            m = max(20, n // 2)
            an = np.linspace(0, 2 * math.pi, m, endpoint=False)
            base = [(c[0] + ri * math.cos(q), c[1] + ri * math.sin(q)) for q in an]
            for k in range(m):
                p0, p1 = base[k], base[(k + 1) % m]
                z0, z1 = pz(*p0, lift=-0.05), pz(*p1, lift=-0.05)
                B.g.quad("det_concrete", (p1[0], p1[1], z1), (p0[0], p0[1], z0), (p0[0], p0[1], z0 + 0.24),
                         (p1[0], p1[1], z1 + 0.24), uv=((0, 0), (1, 0), (1, 0.2), (0, 0.2)))
            rings = [(ri, 0.19), (ri - 0.35, 0.19), (ri * 0.55, 0.19 + min(0.9, ri * 0.06)), (0.0, 0.19 + min(1.2, ri * 0.08))]
            Vt, UVt, Ft = [], [], []
            for r, h in rings[:-1]:
                for q in an:
                    px, py = c[0] + r * math.cos(q), c[1] + r * math.sin(q)
                    Vt.append((px, py, pz(px, py, 0.0) + h))
                    UVt.append((px / 3.0, py / 3.0))
            Vt.append((c[0], c[1], pz(c[0], c[1], 0.0) + rings[-1][1]))
            UVt.append((c[0] / 3.0, c[1] / 3.0))
            for j in range(len(rings) - 2):
                for k in range(m):
                    a0, a1 = j * m + k, j * m + (k + 1) % m
                    b0, b1 = a0 + m, a1 + m
                    Ft += [[a0, a1, b1], [a0, b1, b0]]
            top = len(Vt) - 1
            j = len(rings) - 2
            for k in range(m):
                Ft.append([j * m + k, j * m + (k + 1) % m, top])
            # the kerb-top strip (first band) is concrete, the rest lawn
            Ft = np.array(Ft)
            B.g.add("det_concrete", Vt, Ft[:2 * m], UVt)
            B.g.add("det_lawn", Vt, Ft[2 * m:], UVt)
        # arms: every other road that ends on the ring
        for w in (ways if arms else ()):
            t = w["tags"]
            if t.get("highway") not in DRIVE_W or t.get("junction") in ("roundabout", "circular"):
                continue
            P = w["line"]
            for end in (0, -1):
                if np.hypot(rb["pts"][:, 0] - P[end, 0], rb["pts"][:, 1] - P[end, 1]).min() > 2.0:
                    continue
                seq = P if end == 0 else P[::-1]
                Q, s = _resample(seq)
                Q = Q[s <= 90.0]
                if len(Q) < 3:
                    continue
                width = DRIVE_W[t["highway"]] * (0.75 if t.get("oneway") == "yes" else 1.0)
                if strip(B, Q, max(3.8, width), zf) > 0:
                    n_arm += 1
    B.notes["roundabouts"] = len(rbs)
    B.notes["roundabout_arms"] = n_arm
    return rbs


def main_arms(B, ways, rbs):
    """primary / secondary roads and slip roads that branch off ours: from where they leave our carriageway, 120 m"""
    zf = _road_z(B, 0.06)
    n = 0
    for w in ways:
        t = w["tags"]
        if t.get("highway") not in MAIN or t.get("junction") in ("roundabout", "circular"):
            continue
        P = w["line"]
        if any(np.hypot(rb["pts"][:, 0] - P[e, 0], rb["pts"][:, 1] - P[e, 1]).min() < 2.0 for rb in rbs for e in (0, -1)):
            continue                                               # a roundabout arm, drawn there
        Q, s = _resample(P)
        if len(Q) < 4:
            continue
        nr = [B.nearest(float(q[0]), float(q[1])) for q in Q]
        dist = np.array([d_ for _, d_ in nr])
        on = dist < np.array([B.hw_at(i_) for i_, _ in nr]) - 0.2
        if dist.min() > 9.0:
            continue
        width = DRIVE_W[t["highway"]] * (0.75 if t.get("oneway") == "yes" else 1.0)
        k = 0
        while k < len(Q):
            if on[k]:
                k += 1
                continue
            j = k
            while j + 1 < len(Q) and not on[j + 1]:
                j += 1
            run = np.arange(k, j + 1)
            touches_start = k > 0 or dist[k] < 9.0
            touches_end = j < len(Q) - 1 or dist[j] < 9.0
            if len(run) >= 4 and (touches_start or touches_end):
                if touches_start and touches_end and (s[j] - s[k]) < 260.0:
                    sel = run                                       # leaves and comes back (a parallel carriageway)
                elif touches_start:
                    sel = run[s[run] - s[k] <= 120.0]
                else:
                    sel = run[s[j] - s[run] <= 120.0]
                if strip(B, Q[sel], max(3.8, width), zf) > 0:
                    n += 1
            k = j + 1
    B.notes["main_road_arms"] = n


def cycleways(B, elements, to_local):
    n_m = 0.0
    in_net = {w["id"] for w in B.S["ways"] if w["cls"] == "cycleway"} if B.S is not None and B.S.get("net") is not None else set()
    for e in elements:
        t = e.get("tags", {})
        if e["type"] != "way" or not (t.get("highway") == "cycleway" or
                                      (t.get("highway") == "path" and t.get("bicycle") == "designated")):
            continue
        if int(e["id"]) in in_net:
            continue                                   # part of the one-piece road network (roadnet.py)
        P = _line(e, to_local)
        if P is None:
            continue
        Q, _ = _resample(P, 3.0)
        n_m += strip(B, Q, 2.6, lambda px, py: B.ground(px, py) + (-0.15 if B.over_road(float(px), float(py)) else 0.07), group="vis", tile=(2.6, 8.0), sides=0.2)
    B.notes["cycleway_m"] = int(n_m)


def farm_tracks(B, ways):
    """unpaved tracks (highway=track) for their whole length, as pale gravel - the service tracks along the
    red-mud reservoir dams and between the fields are in view from the road for hundreds of metres"""
    n_m = 0.0
    for w in ways:
        if w["tags"].get("highway") != "track":
            continue
        Q, _ = _resample(w["line"], 3.0)
        n_m += strip(B, Q, 3.0, lambda px, py: B.ground(px, py) + (-0.15 if B.over_road(float(px), float(py)) else 0.08), mat="det_gravel", group="vis", tile=(3.0, 6.0), sides=0.35)
    B.notes["farm_track_m"] = int(n_m)


def ditch_blockers(B, ways, elements, to_local):
    """(sample index, side) pairs where another road runs right beside ours: no ditch there"""
    out = []
    for w in ways:
        if w["tags"].get("highway") not in DRIVE_W:
            continue
        Q, _ = _resample(w["line"], 4.0)
        for q in Q:
            i, d = B.nearest(float(q[0]), float(q[1]))
            if B.hw - 0.5 < d < B.hw + 8.0:
                out.append((i, B.side_of_road(i, q[0], q[1])))
    for rb in find_roundabouts(elements, to_local, B.nearest):
        reach = rb["R"] + RING_W / 2 + PAD_EXTRA + 6.0
        for i in np.nonzero(np.hypot(B.cx - rb["c"][0], B.cy - rb["c"][1]) < reach)[0]:
            out += [(int(i), -1.0), (int(i), 1.0)]
    return out


# ------------------------------------------------------------------------------------------------ street furniture
def _signal(B, x, y, face):
    """one traffic-light post at (x, y); face = unit vector the lamps look along"""
    import city as CT_                                       # (v101: the same head as the streets' junctions)
    if hasattr(B, "off_asphalt"):
        x, y = B.off_asphalt(float(x), float(y), 0.6)
    zg = B.ground(x, y)
    B.g.box("det_metal", (x, y, zg - 0.3), (0.13, 0.13, 3.75), uv_full=True)
    CT_._signal_head(B, np.array([x, y], float), zg + 2.35, np.asarray(face, float))


def traffic_lights(B, elements, to_local, mly_local=()):
    """signal posts where Mapillary detected traffic lights (their real positions beside the road); where OSM has a
    signalled junction and Mapillary nothing, one post per direction at the stop line"""
    step = B.c["step"]
    placed = []
    # v101: where city.signals builds the junction (the streets' approaches), no second set of posts from here
    city_ = []
    S_ = getattr(B, "S", None)
    if S_ is not None and S_.get("net") is not None:
        try:
            import junctions as JN_
            city_ = [ap["node"] for ap in JN_.signal_approaches(S_)]
        except Exception:  # noqa
            city_ = []

    def by_city(a, b):
        return any(math.hypot(a - p[0], b - p[1]) < 45.0 for p in city_)
    for v, a, b in mly_local or ():
        if not v or not v.startswith("object--traffic-light"):
            continue
        i, d = B.nearest(a, b)
        if d > 16.0 or any(math.hypot(a - p[0], b - p[1]) < 5.0 for p in placed) or by_city(a, b):
            continue
        side = B.side_of_road(i, a, b)
        off = max(d, B.hw_at(i) + 1.1)                             # never on the carriageway
        x, y = B.cx[i] + B.nx[i] * side * off, B.cy[i] + B.ny[i] * side * off
        _signal(B, x, y, (B.tx[i] * side, B.ty[i] * side))          # right-hand side faces us, left side faces back
        placed.append((x, y))
    n_osm = 0
    for e in elements:
        if e["type"] != "node" or e.get("tags", {}).get("highway") != "traffic_signals":
            continue
        p = _node(e, to_local)
        i, d = B.nearest(*p)
        if d > 12.0 or any(math.hypot(B.cx[i] - q[0], B.cy[i] - q[1]) < 30.0 for q in placed) or by_city(*p):
            continue
        for back, side in ((-int(4.0 / step), -1.0), (int(4.0 / step), 1.0)):
            k = (i + back) % B.N
            off = B.hw_at(k) + 1.3
            x, y = B.cx[k] + B.nx[k] * side * off, B.cy[k] + B.ny[k] * side * off
            _signal(B, x, y, (B.tx[k] * side, B.ty[k] * side))
            placed.append((x, y))
        n_osm += 1
    B.notes["traffic_light_posts"] = len(placed)


def surveyed_guardrails(B, runs):
    """guardrails seen in the Street View survey (trackcfg "guardrails": (km from, km to, 'L' | 'R' | 'B'))"""
    step = B.c["step"]
    m = 0.0
    for km0, km1, side in runs or ():
        i0, i1 = int(km0 * 1000.0 / step) % B.N, int(km1 * 1000.0 / step) % B.N
        for sd in ((1.0, -1.0) if side == "B" else ((1.0,) if side == "L" else (-1.0,))):
            m += B.guardrail(i0, i1, sd) or 0.0
            B.survey_rails = getattr(B, "survey_rails", []) + [(i0, i1, sd)]
    B.notes["guardrail_survey_m"] = int(m)


# ------------------------------------------------------------------------------------------------ skyline
def pylon(B, p, yaw, h=27.0):
    x, y = p
    zg = B.ground(x, y) - 0.3
    ca, sa = math.cos(yaw), math.sin(yaw)                   # yaw = direction of the line; arms are across it

    def W(u, v, z):                                         # u along the line, v across
        return (x + u * ca - v * sa, y + u * sa + v * ca, zg + z)
    b, tp = 2.6, 0.45
    waist = 0.62 * h
    for su in (-1, 1):
        for sv in (-1, 1):
            B.g.tube("det_metal", [W(su * b, sv * b, 0), W(su * tp * 1.6, sv * tp * 1.6, waist), W(su * tp, sv * tp, h)], 0.09)
    # bracing: a zigzag on each of the four faces
    lv = np.linspace(0, waist, 5)
    for face in range(4):
        pts = []
        for k, z in enumerate(lv):
            f = z / waist
            half = b + (tp * 1.6 - b) * f
            s = 1 if k % 2 == 0 else -1
            u, v = ((s * half, half), (half, -s * half), (-s * half, -half), (-half, s * half))[face]
            pts.append(W(u, v, z))
        B.g.tube("det_metal", pts, 0.05, sides=3)
    arms = []
    for z, half in ((waist + 0.5, 4.6), (waist + (h - waist) * 0.5, 6.2), (h - 0.6, 4.2)):
        B.g.tube("det_metal", [W(0, -half, z), W(0, 0, z + 0.9), W(0, half, z)], 0.07, sides=3)
        B.g.tube("det_metal", [W(0, -half, z), W(0, half, z)], 0.07, sides=3)
        arms += [(-half, z - 1.6), (half, z - 1.6)]         # conductors hang 1.6 m under the arm tips
    return [W(0, v, z) for v, z in arms] + [W(0, 0, h + 1.2)]


class _NoDraw:
    """a geometry sink: a tower's arm ends computed without drawing it (v101, spans over a region seam)"""
    far = False

    def __getattr__(self, name):
        return lambda *a, **k: None


def portal(B, p, yaw, h=12.0, half=5.5):
    """a substation's line portal (OSM power=portal): two lattice legs across the line, a beam on top"""
    x, y = p
    zg = B.ground(x, y) - 0.3
    ca, sa = math.cos(yaw), math.sin(yaw)

    def W(u, v, z):
        return (x + u * ca - v * sa, y + u * sa + v * ca, zg + z)
    for sv in (-1, 1):
        for su in (-1, 1):
            B.g.tube("det_metal", [W(su * 0.7, sv * half - 0.0, 0), W(su * 0.35, sv * half, h)], 0.07, sides=4)
        B.g.tube("det_metal", [W(-0.6, sv * half, 0.3), W(0.5, sv * half, h * 0.33), W(-0.45, sv * half, h * 0.66),
                               W(0.35, sv * half, h - 0.2)], 0.045, sides=3)
    for dz in (0.0, -0.9):
        B.g.tube("det_metal", [W(0, -half - 0.3, h + dz), W(0, half + 0.3, h + dz)], 0.08, sides=4)
    B.g.tube("det_metal", [W(0, -half, h), W(0, -half * 0.5, h - 0.9), W(0, 0, h), W(0, half * 0.5, h - 0.9), W(0, half, h)], 0.04, sides=3)
    ends = []
    for v in (-3.2, 0.0, 3.2):                                # the insulator strings under the beam
        B.g.box("det_concrete", W(0, v, h - 2.6), (0.28, 0.28, 1.7), yaw=yaw)
        ends.append(W(0, v, h - 2.6))
    return ends + [W(0, 0, h + 0.1)]


def bus_support(B, p, yaw, h=7.0):
    """a point of a substation's wiring with no tower (OSM: an untagged node inside power=substation): three insulator
    posts on a low steel frame"""
    x, y = p
    zg = B.ground(x, y) - 0.2
    ca, sa = math.cos(yaw), math.sin(yaw)

    def W(u, v, z):
        return (x + u * ca - v * sa, y + u * sa + v * ca, zg + z)
    ends = []
    for v in (-2.6, 0.0, 2.6):
        B.g.box("det_metal", W(0, v, 0), (0.3, 0.3, h - 1.8), yaw=yaw, tile=2.0)
        B.g.box("det_concrete", W(0, v, h - 1.8), (0.22, 0.22, 1.6), yaw=yaw)
        ends.append(W(0, v, h - 0.2))
    B.g.box("det_metal", W(0, 0, h - 2.2), (0.2, 5.6, 0.25), yaw=yaw)
    return ends + [W(0, 0, h - 0.2)]


def transformer(B, p, yaw):
    """a main transformer (OSM power=transformer): tank, radiators, conservator, three bushings, a concrete pad"""
    x, y = p
    zg = B.ground(x, y)
    ca, sa = math.cos(yaw), math.sin(yaw)

    def W(u, v, z):
        return (x + u * ca - v * sa, y + u * sa + v * ca, zg + z)
    B.g.box("det_concrete", W(0, 0, -0.3), (9.0, 7.0, 0.5), yaw=yaw, group="phys")
    B.g.box("det_clad_grey", W(0, 0, 0.2), (5.2, 3.2, 3.6), yaw=yaw, group="phys")
    for sv in (-1, 1):
        for k in range(5):
            B.g.box("det_clad_grey", W(-2.0 + k * 1.0, sv * 2.25, 0.6), (0.12, 1.3, 2.8), yaw=yaw)
    B.g.box("det_clad_grey", W(-1.6, 0, 4.2), (1.0, 3.0, 0.9), yaw=yaw)
    ends = []
    for v in (-1.0, 0.0, 1.0):
        B.g.box("det_concrete", W(1.2, v, 3.8), (0.25, 0.25, 1.9), yaw=yaw)
        ends.append(W(1.2, v, 5.6))
    return ends + [W(1.2, 0, 5.6)]


def power_lines(B, area_elements, to_local):
    n_t = n_s = 0
    _PYL = {}                                                 # (x, y) rounded -> the tower's wire ends
    has_g = B.c.get("has_ground") if isinstance(getattr(B, "c", None), dict) else None
    # v101 (the plant by Gyar utca): inside a substation OSM draws the wiring as short ways between portals,
    # transformers and untagged points - each of those got a 27 m lattice tower; now a portal is a portal, a
    # transformer a transformer, and an untagged point there a low insulator frame
    import detail_build as DB
    ntag = {e["id"]: e["tags"] for e in area_elements if e["type"] == "node" and e.get("tags", {}).get("power")}
    subs = []
    for e in area_elements:
        if e["type"] == "way" and e.get("tags", {}).get("power") == "substation":
            Q = _line(e, to_local)
            if Q is not None and len(Q) >= 4:
                subs.append(Q)
    n_kind = dict(portal=0, transformer=0, bus=0)

    def in_sub(q):
        return any(DB.point_in_poly(float(q[0]), float(q[1]), Q) for Q in subs if (Q.min(0) - 3 <= q).all() and (q <= Q.max(0) + 3).all())
    for e in area_elements:
        t = e.get("tags", {})
        if e["type"] != "way" or t.get("power") != "line":
            continue
        P = _line(e, to_local)
        if P is None:
            continue
        ids = list(e.get("nodes") or ())
        if len(ids) != len(P):
            ids = [None] * len(P)
        # v101 (the driver: "the poles are not joined up"): a tower by the road is moved off it (it was left out, and the
        # line broke at every road it crossed); on this region's own ground every tower stands, however far from the
        # loop (the terrain is no longer 800 m wide); a tower two OSM ways share is built once; spans up to 700 m.
        att = []
        P0 = P.copy()
        P = P.copy()
        seam_done = set()
        for k in range(len(P)):
            key = (int(round(P[k, 0])), int(round(P[k, 1])))
            if key in _PYL:
                att.append(_PYL[key])
                continue
            i, d = B.nearest(float(P[k, 0]), float(P[k, 1]))
            if has_g is not None:
                if not has_g(float(P[k, 0]), float(P[k, 1])):
                    att.append(None)
                    continue
            elif d > FAR_REACH:
                att.append(None)
                continue
            if d < B.hw + 6.0:
                sd = 1.0 if (P[k, 0] - B.cx[i]) * B.nx[i] + (P[k, 1] - B.cy[i]) * B.ny[i] >= 0 else -1.0
                P[k] = (B.cx[i] + B.nx[i] * sd * (B.hw_at(i) + 6.5), B.cy[i] + B.ny[i] * sd * (B.hw_at(i) + 6.5))
            if hasattr(B, "off_asphalt"):
                P[k] = B.off_asphalt(float(P[k, 0]), float(P[k, 1]), 4.0)
            a_, b_ = P[max(k - 1, 0)], P[min(k + 1, len(P) - 1)]
            yaw_ = math.atan2(b_[1] - a_[1], b_[0] - a_[0])
            pk_ = ntag.get(ids[k], {}).get("power")
            B.g.far = True
            if pk_ == "portal":
                _PYL[key] = portal(B, P[k], yaw_)
                n_kind["portal"] += 1
            elif pk_ == "transformer":
                _PYL[key] = transformer(B, P[k], yaw_)
                n_kind["transformer"] += 1
            elif pk_ != "tower" and subs and in_sub(P[k]):
                _PYL[key] = bus_support(B, P[k], yaw_)
                n_kind["bus"] += 1
            else:
                _PYL[key] = pylon(B, P[k], yaw_)
                n_t += 1
            att.append(_PYL[key])
            B.g.far = False
        for k in range(len(P) - 1):
            if (att[k] is None) != (att[k + 1] is None) and has_g is not None:
                # v101: the span over a region seam was left out by both regions (a line ended in the air at the
                # seam); the region with the smaller tower key builds it, to where the other region's tower's arms are
                # (that tower computed here without drawing it; not if that region moves it off a road)
                mine_k, other_k = (k, k + 1) if att[k] is not None else (k + 1, k)
                key_m = (int(round(P0[mine_k, 0])), int(round(P0[mine_k, 1])))
                key_o = (int(round(P0[other_k, 0])), int(round(P0[other_k, 1])))
                i_, d_ = B.nearest(float(P0[other_k, 0]), float(P0[other_k, 1]))
                if key_m < key_o and d_ >= B.hw + 6.0 and not other_k in seam_done:
                    a_, b_ = P0[max(other_k - 1, 0)], P0[min(other_k + 1, len(P0) - 1)]
                    yaw_ = math.atan2(b_[1] - a_[1], b_[0] - a_[0])
                    g_ = B.g
                    B.g = _NoDraw()
                    try:
                        pk_ = ntag.get(ids[other_k], {}).get("power")
                        att[other_k] = (portal if pk_ == "portal" else pylon)(B, P0[other_k], yaw_)
                    finally:
                        B.g = g_
                    seam_done.add(other_k)
                    B.notes["hv_spans_over_a_seam"] = B.notes.get("hv_spans_over_a_seam", 0) + 1
            if att[k] is None or att[k + 1] is None:
                continue
            span = float(np.hypot(*(P[k + 1] - P[k])))
            if span > 700.0:
                continue
            A, C = att[k], att[k + 1]
            # v101: the conductors at least 7 m over every road (a road raised on its bank under the line: 1.2 m were left): pulled
            # tighter where they hang too low
            pull = 1.0
            if hasattr(B, "wire_blocked") and A and C:
                low_ = [(a_, min(C, key=lambda q: (q[0] - a_[0] - (P[k + 1, 0] - P[k, 0])) ** 2 + (q[1] - a_[1] - (P[k + 1, 1] - P[k, 1])) ** 2
                                 + 25.0 * (q[2] - a_[2]) ** 2)) for a_ in sorted(A, key=lambda q: q[2])[:3]]
                ff_ = np.linspace(0, 1, int(span / 1.3) + 2)           # (a cycle path is 3 m wide)

                def hangs_low(over):
                    return any(B.wire_blocked([(a_[0] + (c_[0] - a_[0]) * f, a_[1] + (c_[1] - a_[1]) * f,
                                                a_[2] + (c_[2] - a_[2]) * f - 4 * 0.028 * pull * span * f * (1 - f)) for f in ff_], over=over)
                               for a_, c_ in low_)
                for pull in (1.0, 0.8, 0.6, 0.45, 0.3, 0.2):
                    if not hangs_low(7.0):
                        break
                else:
                    B.notes["hv_spans_low_over_a_road"] = B.notes.get("hv_spans_low_over_a_road", 0) + 1
                    if hangs_low(4.6):                                 # (still in a car's way: not strung)
                        B.notes["hv_spans_in_a_road_dropped"] = B.notes.get("hv_spans_in_a_road_dropped", 0) + 1
                        continue
                if pull < 1.0:
                    B.notes["hv_spans_pulled_up"] = B.notes.get("hv_spans_pulled_up", 0) + 1
            # the two towers may list their arm ends mirrored: pair each end with the nearer one
            for j, a in enumerate(A):
                c = min(C, key=lambda q: (q[0] - a[0] - (P[k + 1, 0] - P[k, 0])) ** 2 + (q[1] - a[1] - (P[k + 1, 1] - P[k, 1])) ** 2
                        + 25.0 * (q[2] - a[2]) ** 2) if j < len(A) - 1 else C[-1]
                sag = 0.028 * span * pull * (0.6 if j == len(A) - 1 else 1.0)
                pts = [(a[0] + (c[0] - a[0]) * f, a[1] + (c[1] - a[1]) * f, a[2] + (c[2] - a[2]) * f - 4 * sag * f * (1 - f))
                       for f in np.linspace(0, 1, 9)]
                B.g.tube("det_wire", pts, 0.03, sides=3)
            n_s += 1
    B.notes["pylons"] = n_t
    B.notes["hv_spans"] = n_s
    for k_, v_ in n_kind.items():
        B.notes["substation_" + k_] = v_


def _far_ok(B, c, reach=FAR_REACH):
    i, d = B.nearest(float(c[0]), float(c[1]))
    return B.hw + 8.0 < d < reach


# chimneys OSM has but the place has not (the user, v99: none in the middle of Papa)
# (aerial photo, bridges/v100/chim.jpg: 173671055 / 173671021 are rows of small tanks, at the others nothing stands any more)
NO_CHIMNEY = {1247821433, 2092322806, 173671055, 173671021, 173679396, 174633212, 9370966432, 2973687829}
# heights found by looking (Street View / aerial shadow), m; everything else without a height tag is a low boiler house stack
# Ajka from the shadow and the lean of one photo, +-15 %: the power plant's two, the glass works' one
CHIMNEY_H = {7057243985: 50.0, 11265001812: 25.0, 3762192095: 25.0, 320532071: 100.0, 320532069: 100.0, 173672829: 95.0,
             173665855: 26.0, 8555092173: 35.0, 8555092174: 35.0, 3052372923: 35.0, 2973688243: 30.0, 9231262591: 12.0, 13931621317: 10.0}
COOLING = {173665855}                                        # an open round tower as wide as its outline, no chimney
CHIMNEY_DEFAULT = 18.0


def lookout(B, c, h):
    """a wooden lookout tower: four legs, a platform every ~4 m, a railing and a tent roof"""
    zg, s = B.ground(*c) - 0.4, max(1.2, h * 0.13)
    top, n_p = zg + h - 2.6, max(1, int((h - 2.6) // 4.0))
    for a in (-1, 1):
        for b in (-1, 1):
            B.g.tube("det_wood", [(c[0] + a * s, c[1] + b * s, zg), (c[0] + a * s * 0.75, c[1] + b * s * 0.75, zg + h - 0.5)], 0.13)
    for k in range(1, n_p + 1):
        f = 1.0 - 0.25 * k / n_p
        B.g.box("det_wood", (c[0], c[1], zg + (top - zg) * k / n_p), (2 * s * f + 0.4, 2 * s * f + 0.4, 0.14), bottom=True)
    w = s * 0.75 + 0.2
    for a, b, l, d in ((0, -w, 2 * w, 0.08), (0, w, 2 * w, 0.08), (-w, 0, 0.08, 2 * w), (w, 0, 0.08, 2 * w)):
        B.g.box("det_wood", (c[0] + a, c[1] + b, top + 0.14), (l, d, 1.0), bottom=True)
    cyl(B, "det_roof_grey", c, (w + 0.4) * 1.41, 0.05, zg + h - 0.6, zg + h + 0.9, sides=4, cap=False)


def skyline(B, area_elements, known_ids, to_local):
    """chimneys, tanks, silos, water towers, masts and the large buildings beyond the detail corridor"""
    import detail_build as DB
    import landmarks as LM
    n = dict(lookout=0, chimney=0, tank=0, water_tower=0, mast=0, far_buildings=0)
    for e in area_elements:
        t = e.get("tags", {})
        mm = t.get("man_made")
        if e["type"] == "node":
            P, c = None, _node(e, to_local)
        elif e["type"] == "way":
            P = _line(e, to_local)
            if P is None:
                continue
            c = P.mean(0)
        else:
            continue
        # chimneys, masts and the biggest factory halls stand out over everything: keep them up to 1100 m away
        # (beyond the terrain they stand at the height of the nearest road point; their feet are out of sight)
        tall = mm in ("chimney", "mast", "tower", "water_tower", "silo") or (
            "building" in t and P is not None and len(P) >= 4 and abs(DB.poly_area(P[:-1])) > 3500.0)
        if not _far_ok(B, c, SKY_REACH if tall else FAR_REACH):
            continue
        if mm == "chimney":
            if e["id"] in NO_CHIMNEY:
                continue
            h = CHIMNEY_H.get(e["id"], _num(t.get("height"), CHIMNEY_DEFAULT))
            r = min(3.4, h * 0.045) if P is None else max(0.5, min(6.0, h * 0.06, float(np.abs(P - c).max())))
            zg = B.ground(*c) - 0.5
            if e["id"] in COOLING and P is not None:
                r = float(np.hypot(*(P - c).T).mean())
                cyl(B, "det_concrete", c, r, r * 0.92, zg, zg + h, sides=20, cap=False, tile=6.0)
                n["chimney"] += 1
                continue
            if h < 60.0:                                        # no aviation bands on a low one
                cyl(B, "det_concrete", c, r, r * 0.75, zg, zg + h, sides=12, cap=True, tile=6.0)
                n["chimney"] += 1
                continue
            cyl(B, "det_concrete", c, r, r * 0.62, zg, zg + h * 0.82, sides=14, cap=False, tile=6.0)
            for k in range(4):                                  # red / white aviation bands on the top fifth
                z0, z1 = zg + h * (0.82 + 0.045 * k), zg + h * (0.82 + 0.045 * (k + 1))
                f0, f1 = 0.62 - 0.02 * k, 0.62 - 0.02 * (k + 1)
                cyl(B, "det_clad_red" if k % 2 == 0 else "det_wall_white", c, r * f0, r * f1, z0, z1, sides=14,
                    cap=(k == 3), tile=6.0)
            n["chimney"] += 1
        elif mm in ("storage_tank", "tank", "silo", "gasometer") and P is not None and len(P) >= 4:
            _, ha, hb, _ = DB.min_rect(P)
            r = (ha + hb) / 2
            if r < 1.5 or r > 40:
                continue
            h = _num(t.get("height"), (min(30.0, 6.0 + r * 1.8) if mm == "silo" else min(16.0, 4.0 + r * 0.9)))
            zg = B.ground(*c) - 0.4
            cyl(B, "det_wall_white" if mm != "silo" else "det_clad_grey", c, r, r, zg, zg + h, sides=16, cap=False, tile=5.0)
            cyl(B, "det_roof_grey", c, r, r * 0.15, zg + h, zg + h + r * 0.18, sides=16, cap=True, tile=5.0)
            n["tank"] += 1
        elif mm == "water_tower":
            zg = B.ground(*c) - 0.4
            h = _num(t.get("height"), 32.0)
            cyl(B, "det_wall_white", c, 1.1, 0.8, zg, zg + h - 7.0, sides=10, cap=False)
            cyl(B, "det_clad_blue", c, 0.8, 4.6, zg + h - 7.0, zg + h - 3.4, sides=14, cap=False)      # the "hydroglobus"
            cyl(B, "det_wall_white", c, 4.6, 4.6, zg + h - 3.4, zg + h - 2.4, sides=14, cap=False)
            cyl(B, "det_clad_blue", c, 4.6, 0.6, zg + h - 2.4, zg + h, sides=14, cap=True)
            n["water_tower"] += 1
        elif mm in ("mast", "tower") and (t.get("tower:type") in ("observation", "watchtower", "defensive", "overflow", "lighting",
                                                                   "bell_tower", "campanile", "radar", "communication")
                                          or t.get("communication:mobile_phone")
                                          or (mm == "mast" and e["type"] == "node")) \
                and not (e["type"] == "way" and t.get("tower:type") in ("communication", "radar")):
            # (the radio masts are towers.py's; the others are no 42 m lattice masts: lookouts, range towers, floodlights)
            if t.get("tower:type") == "lighting":
                zg = B.ground(*c) - 0.4
                cyl(B, "det_concrete", c, 0.2, 0.12, zg, zg + _num(t.get("height"), 16.0), sides=6, cap=True)
                n["mast"] += 1
            elif t.get("tower:type") in ("observation", "watchtower"):
                lookout(B, c, _num(t.get("height"), 14.0 if t.get("tower:type") == "observation" else 6.0))
                n["lookout"] += 1
        elif mm in ("mast", "tower"):
            zg = B.ground(*c) - 0.4
            h = _num(t.get("height"), 25.0)
            for k in range(6):                                  # red / white lattice mast
                z0, z1 = zg + h * k / 6, zg + h * (k + 1) / 6
                cyl(B, "det_clad_red" if k % 2 == 0 else "det_wall_white", c, 0.75 - 0.08 * k, 0.75 - 0.08 * (k + 1), z0, z1,
                    sides=4, cap=(k == 5))
            n["mast"] += 1
        elif "building" in t and e["type"] == "way" and e["id"] not in known_ids and P is not None and len(P) >= 4:
            if not np.allclose(P[0], P[-1]):
                continue
            F = P[:-1]
            area = abs(DB.poly_area(F))
            kind = t.get("building")
            lv = _num(t.get("building:levels"), 0.0)
            if area < 220.0 and lv < 4:
                continue                                        # small houses far away: hidden behind the trees anyway
            if lv:
                h = lv * 2.95 + 0.6
            elif kind == "apartments":
                h = 4 * 2.95 + 0.6 if area > 420.0 else 10 * 2.8
            elif kind in ("industrial", "warehouse", "manufacture"):
                h = float(np.clip(6.0 + math.sqrt(area) * 0.09, 7.0, 22.0))
            elif kind in ("retail", "commercial", "supermarket", "school", "hospital", "public", "office", "civic"):
                h = 7.5
            else:
                h = 5.5 if area < 600 else 8.0
            h = _num(t.get("height"), h)
            wall = {"industrial": "det_clad_grey", "warehouse": "det_clad_grey", "manufacture": "det_clad_grey",
                    "apartments": "det_wall_beige", "school": "det_wall_yellow", "hospital": "det_wall_white"}.get(kind, "det_wall_white")
            try:
                LM.box_building(B, LM._ccw(F), h, wall, "det_roof_grey", "vis", tile=3.0)
                n["far_buildings"] += 1
            except Exception:  # noqa
                pass
    for k, v in n.items():
        B.notes[k if k == "far_buildings" else "sky_" + k] = v


def build(B, elements, ways, area_elements, to_local, mly_local=(), cfg=None, open_streets=False):
    if not open_streets:                     # with open streets every branching road is drawn whole (streets.py)
        rbs = roundabouts(B, elements, ways, to_local, arms=True)
        main_arms(B, ways, rbs)
    # (open streets: the rings are streets, their islands, entry markings and signs come from city.py)
    cycleways(B, elements, to_local)
    farm_tracks(B, ways)
    traffic_lights(B, elements, to_local, mly_local)
    surveyed_guardrails(B, (cfg or {}).get("guardrails"))
    if area_elements:
        known = {e["id"] for e in elements if e["type"] == "way" and "building" in e.get("tags", {})}
        power_lines(B, area_elements, to_local)
        B.g.far = True
        skyline(B, area_elements, known, to_local)
        B.g.far = False
