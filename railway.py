"""
railway.py - the railways near the loop from OpenStreetMap (cache/railway_osm.json): line 11 Gyor - Veszprem
through Zirc and Veszpremvarsany, the line past Papateszer / Csot. Not electrified (no catenary).

  prepare()          rail polylines within reach of the road, every 2 m, with a smooth bed height (railways have
                     gentle grades: the 30 m elevation data is smoothed hard, and at a level crossing the rail is
                     pinned to the road surface)
  terrain_points()   points for the terrain triangulation: the formation level beside the ballast, so the ground
                     makes the cuts and embankments
  pin_streets()      rail tops flush with the streets they cross (not under a street bridge)
  mesh_points(), apply_surface()   the crossings in the street mesh: the rise to the rail tops, the flangeways
  build()            ballast (sleepers in the texture), two rails at 1435 mm gauge, station platforms, and the level
                     crossings - on the loop road and on every street, each where it is: panels over the rails, St
                     Andrew's crosses (light signals, half barriers or STOP as OSM has them), stop lines, warnings
"""
import math
import numpy as np

GAUGE = 1.435
RAIL_REACH = 650.0       # m from the road centre line: rails further away are not built


def _smooth(z, s, sigma):
    """gaussian smoothing over arc length s (irregular is fine, samples are ~2 m)"""
    n = len(z)
    if n < 3:
        return z.copy()
    k = int(3 * sigma / 2.0)
    w = np.exp(-0.5 * (np.arange(-k, k + 1) * 2.0 / sigma) ** 2)
    zp = np.r_[np.full(k, z[0]), z, np.full(k, z[-1])]
    num = np.convolve(zp, w, mode="same")[k:-k]
    return num / w.sum()


def prepare(data, to_local, near, dem_at, road_z_at, hw, log=print, inside=None):
    """data: Overpass JSON. near(P) -> (idx, dist) to the road centre line; dem_at(x, y) absolute ground height;
    road_z_at(idx) absolute road height. Returns dict(tracks=[dict(P, z)], crossings=[(x, y, tags)], platforms=[...])"""
    tracks, crossings, platforms = [], [], []
    for e in data.get("elements", []):
        t = e.get("tags", {})
        if e["type"] == "node" and t.get("railway") == "level_crossing":
            X, Y = to_local(np.array([e["lon"]]), np.array([e["lat"]]))
            crossings.append((float(X[0]), float(Y[0]), t))
        if e["type"] != "way" or not e.get("geometry"):
            continue
        g = [p for p in e["geometry"] if p]
        X, Y = to_local(np.array([p["lon"] for p in g]), np.array([p["lat"] for p in g]))
        L = np.c_[X, Y]
        if t.get("railway") == "platform":
            platforms.append(L)
            continue
        if t.get("railway") not in ("rail", "disused") or t.get("service") in ("yard", "siding") and len(L) < 3:
            continue
        disused = t.get("railway") == "disused"
        lifted = t.get("bridge") not in (None, "no") or t.get("tunnel") not in (None, "no")
        seg = np.r_[0, np.cumsum(np.hypot(*np.diff(L, axis=0).T))]
        if seg[-1] < 4:
            continue
        s = np.arange(0, seg[-1] + 0.01, 2.0)
        P = np.c_[np.interp(s, seg, L[:, 0]), np.interp(s, seg, L[:, 1])]
        idx, d = near(P)
        on_map = d < RAIL_REACH
        if inside is not None:                         # the open-world town areas: the works' spurs and the branch line too
            on_map |= np.asarray(inside(P), bool)
        if not on_map.any():
            continue
        # runs of samples within reach
        k = 0
        while k < len(P):
            if not on_map[k]:
                k += 1
                continue
            j = k
            while j + 1 < len(P) and on_map[j + 1]:
                j += 1
            if j - k >= 4:
                Pr, sr = P[k:j + 1], s[k:j + 1]
                z = dem_at(Pr[:, 0], Pr[:, 1])
                z = _smooth(_smooth(z, sr, 90.0), sr, 90.0)
                # level crossing with the loop road: pin to the road (+-) and ease in over 80 m
                ir, dr = near(Pr)
                on = (dr < hw + 1.0) & (not lifted)
                if on.any():
                    pins = np.nonzero(on)[0]
                    for pk in pins:
                        target = road_z_at(ir[pk])
                        w = np.clip(1.0 - np.abs(sr - sr[pk]) / 80.0, 0, 1) ** 1.5
                        z = z * (1 - w) + target * w
                tracks.append(dict(P=Pr, z=z, s=sr, crossing=on, xloop=on.copy(), disused=disused, lifted=lifted,
                                   way=e["id"], rail_bridge=t.get("bridge") not in (None, "no"), usage=t.get("usage") or t.get("service") or "",
                                   electrified=t.get("electrified") == "contact_line"))
            k = j + 1
    log("railway: %d track pieces, %.1f km within %d m of the road, %d level crossings in the data" % (
        len(tracks), sum(t["s"][-1] - t["s"][0] for t in tracks) / 1000, RAIL_REACH, len(crossings)))
    return dict(tracks=tracks, crossings=crossings, platforms=platforms)


def pin_streets(rail, field, surface, log=print, S=None):
    """where a track crosses a street: rail top flush with the asphalt, eased in over 50 m either side (the tracks
    followed the elevation data and stood over or under the streets of the works). Not where the street is a bridge
    or the track runs on one (Csingeri ut goes over the main line: the rails were pulled up onto its deck)"""
    n = 0
    for t in rail["tracks"]:
        P, z, s = t["P"], t["z"].copy(), t["s"]
        if t.get("lifted"):
            continue
        on = field(P) < 0.6
        if on.any() and S is not None:
            import roadnet as NET
            k = np.nonzero(on)[0]
            own, _ = NET._owner(S, P[k])
            br = np.array([o >= 0 and S["ways"][int(o)].get("bridge") for o in own], bool)
            on[k[br]] = False
            if br.any():
                # under a street bridge: the line runs in a cutting, 6.9 m under the deck (the contact wire stood
                # 1.6 m over Csingeri ut's bridge)
                for pk in k[br]:
                    tgt = float(surface(P[pk:pk + 1])[0]) - 6.9
                    if np.isfinite(tgt) and z[pk] > tgt:
                        w = np.clip(1.0 - np.abs(s - s[pk]) / 120.0, 0, 1) ** 1.5
                        z = np.minimum(z, z * (1 - w) + tgt * w)
                t["z"] = z
        if not on.any():
            continue
        zt = surface(P[on])
        ks = np.nonzero(on)[0]
        for pk, target in zip(ks, zt):
            if not np.isfinite(target):
                continue
            w = np.clip(1.0 - np.abs(s - s[pk]) / 50.0, 0, 1) ** 1.5
            z = z * (1 - w) + target * w
        z[ks] = np.where(np.isfinite(zt), zt, z[ks])
        t["z"] = z
        t["crossing"] = t["crossing"] | on
        t["xstreet"] = on
        n += int(on.sum() > 0)
    log("railway: %d tracks levelled with the streets they cross" % n)


# ------------------------------------------------------------------ the crossing in the road surface
XING_REACH = 4.3       # m either side of the track's centre line: the road rises to the crossing
XING_FLAT = 2.0        # ... and is level with the rail tops within this
XING_RISE = 0.035      # m the crossing stands over the road's own profile
GROOVE = 0.012         # m, the flangeway inside each rail head
# offsets across the track (m from its centre line) of the extra road-mesh rows: panels, flangeway, rail head, the
# joint between the panels and the asphalt, the ramp
XING_U = (0.0, 0.33, 0.62, 0.665, 0.712, 0.75, 0.80, 0.92, 1.35, 1.78, 1.86, 1.94, 2.45, 3.1, 3.75)
XING_DS = 0.6          # m between the rows' points along the track


def lines(rail):
    """the tracks that can cross a street at grade (for the road mesh), [(n, 2) polyline]"""
    return [t["P"] for t in (rail or {}).get("tracks", ()) if not t.get("lifted")]


def profile(u):
    """height of the crossing over the road's own surface at u m from the track's centre line"""
    u = np.abs(np.asarray(u, float))
    t = np.clip((XING_REACH - u) / (XING_REACH - XING_FLAT), 0, 1)
    h = XING_RISE * t * t * (3 - 2 * t)
    h = h - GROOVE * ((u > 0.655) & (u < 0.716))
    h = h - 0.006 * ((u > 1.82) & (u < 1.90))
    return h


def _resampled(S):
    """the tracks every XING_DS m: centre points, unit normals, track index (cached in S)"""
    if "_rail_rs" in S:
        return S["_rail_rs"]
    C, N, K = [], [], []
    for k, P in enumerate(S.get("rail_lines") or ()):
        P = np.asarray(P, float)
        seg = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        if seg[-1] < 2.0:
            continue
        s = np.arange(0, seg[-1] + 1e-6, XING_DS)
        Q = np.c_[np.interp(s, seg, P[:, 0]), np.interp(s, seg, P[:, 1])]
        d = np.gradient(Q, axis=0)
        d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
        C.append(Q)
        N.append(np.c_[-d[:, 1], d[:, 0]])
        K.append(np.full(len(Q), k))
    S["_rail_rs"] = (np.vstack(C), np.vstack(N), np.concatenate(K)) if C else (np.zeros((0, 2)), np.zeros((0, 2)), np.zeros(0, int))
    return S["_rail_rs"]


def mesh_points(S, x0, y0, x1, y1):
    """road-mesh points of the level crossings in this box: rows along every track at the XING_U offsets. Returns
    (points, centre samples) - the lattice keeps clear of the centre samples (roadnet.prepare)"""
    C, N, _ = _resampled(S)
    if not len(C):
        return np.zeros((0, 2)), np.zeros((0, 2))
    r = XING_REACH + 0.5
    m = (C[:, 0] > x0 - r) & (C[:, 0] < x1 + r) & (C[:, 1] > y0 - r) & (C[:, 1] < y1 + r)
    if not m.any():
        return np.zeros((0, 2)), np.zeros((0, 2))
    c, n, kk = C[m], N[m], _[m]
    U = np.array(sorted({u * sg for u in XING_U for sg in (-1.0, 1.0)}))
    pts = (c[:, None, :] + n[:, None, :] * U[None, :, None]).reshape(-1, 2)
    own = np.repeat(kk, len(U))
    inb = (pts[:, 0] > x0 + 0.05) & (pts[:, 0] < x1 - 0.05) & (pts[:, 1] > y0 + 0.05) & (pts[:, 1] < y1 - 0.05)
    pts, own = pts[inb], own[inb]
    if len(np.unique(kk)) > 1 and len(pts):
        # tracks side by side: each keeps the rows on its own side of the line half way between them (the rows of
        # two tracks 4.5 m apart fell on top of each other)
        keep = np.zeros(len(pts), bool)
        for a in range(0, len(pts), 1500):
            D = np.hypot(*(pts[a:a + 1500, None, :] - c[None, :, :]).transpose(2, 0, 1))
            sm = own[a:a + 1500, None] == kk[None, :]
            keep[a:a + 1500] = np.where(sm, D, np.inf).min(1) < np.where(~sm, D, np.inf).min(1) - 0.2
        pts = pts[keep]
    return pts, c


def apply_surface(S, V, A, field, log=print):
    """the crossings in the settled street surface A (per network vertex V): the rise to the rail tops, the
    flangeways, the panel joints - where a track's centre line is on the asphalt and the street is no bridge"""
    C, N, K = _resampled(S)
    if not len(C) or not len(V):
        return A, 0
    on = field(C) < 0.0
    if not on.any():
        return A, 0
    Cn, Nn = C[on], N[on]
    from mathutils import kdtree
    kd = kdtree.KDTree(len(Cn))
    for i, (a, b) in enumerate(Cn):
        kd.insert((float(a), float(b), 0.0), i)
    kd.balance()
    g = 6.0
    keys = set(map(tuple, np.floor(Cn / g).astype(np.int64).tolist()))
    near = {(a + i, b + j) for a, b in keys for i in (-1, 0, 1) for j in (-1, 0, 1)}
    kv = np.floor(V / g).astype(np.int64)
    cand = np.nonzero(np.fromiter(((a, b) in near for a, b in kv.tolist()), bool, len(kv)))[0]
    if not len(cand):
        return A, 0
    import roadnet as NET
    own, _ = NET._owner(S, V[cand])
    A = A.copy()
    n = 0
    for q, o in zip(cand, own):
        if o >= 0 and S["ways"][int(o)].get("bridge"):
            continue
        _, j, d = kd.find((float(V[q, 0]), float(V[q, 1]), 0.0))
        if d > XING_REACH + XING_DS:
            continue
        u = abs(float((V[q] - Cn[j]) @ Nn[j]))
        if u < XING_REACH:
            A[q] += float(profile(u))
            n += 1
    log("railway: level crossings pressed into the street surface (%d vertices)" % n)
    return A, n


def terrain_points(rail, near, hw):
    """formation level beside the ballast (+-2.4 m, 0.45 m under the rail top), every 6 m, not on the road"""
    pts, zs = [], []
    for t in rail["tracks"]:
        if t.get("rail_bridge") and t.get("over"):           # a bridge over a street: no embankment across it
            continue
        P, z = t["P"], t["z"]
        d = np.gradient(P, axis=0)
        d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)
        n = np.c_[-d[:, 1], d[:, 0]]
        sel = np.arange(0, len(P), 3)
        for off in (-2.4, 2.4, -4.2, 4.2):
            Q = P[sel] + n[sel] * off
            pts.append(Q)
            zs.append(z[sel] - (0.45 if abs(off) < 3 else 0.75))
    if not pts:
        return np.zeros((0, 2)), np.zeros(0)
    pts, zs = np.vstack(pts), np.concatenate(zs)
    _, d = near(pts)
    ok = d > hw + 2.0
    return pts[ok], zs[ok]


def clear_bed(rail, pts, zp, free=None, log=print):
    """v101: no ground over the bed: the formation's points come every 6 m, 2.4 m either side, and a point of the land
    between them stayed at the height of the cutting's top - a green pyramid across the rails (Varoslod, under road 8).
    free(points) -> True where a street has its own ground. Returns zp"""
    zp = np.asarray(zp, float).copy()
    n_, mx = 0, 0.0
    for t in rail["tracks"]:
        if t.get("rail_bridge") and t.get("over"):
            continue
        P, z = np.asarray(t["P"], float), np.asarray(t["z"], float)
        if len(P) < 2:
            continue
        c = np.nonzero(((pts > P.min(0) - 5) & (pts < P.max(0) + 5)).all(1))[0]
        a, v = P[:-1], P[1:] - P[:-1]
        vv = np.maximum((v ** 2).sum(1), 1e-9)
        for q0 in range(0, len(c), 2000):
            k = c[q0:q0 + 2000]
            w = pts[k][:, None] - a[None]
            u = np.clip((w * v[None]).sum(2) / vv[None], 0.0, 1.0)
            d = np.hypot(w[..., 0] - u * v[None, :, 0], w[..., 1] - u * v[None, :, 1])
            j = d.argmin(1)
            r = np.arange(len(k))
            dm, zt = d[r, j], z[j] + u[r, j] * (z[j + 1] - z[j])
            top = zt - np.where(dm < 3.0, 0.45, 0.75)
            hi = (dm < 4.25) & (zp[k] > top + 0.05)
            if hi.any() and free is not None:
                hi[hi] = ~np.asarray(free(pts[k[hi]]), bool)
            if hi.any():
                n_ += int(hi.sum())
                mx = max(mx, float((zp[k] - top)[hi].max()))
                zp[k[hi]] = top[hi]
    log("railway: %d ground points on the bed brought down to it (up to %.1f m)" % (n_, mx))
    return zp


def near_rail_mask(rail, px, py, dist=5.0):
    """True where (px, py) is within dist of a track (for keeping trees off the line)"""
    if not rail or not rail["tracks"]:
        return np.zeros(len(px), bool)
    from mathutils import kdtree
    A = np.vstack([t["P"] for t in rail["tracks"]])
    kd = kdtree.KDTree(len(A))
    for k, (a, b) in enumerate(A):
        kd.insert((float(a), float(b), 0.0), k)
    kd.balance()
    return np.array([kd.find((float(a), float(b), 0.0))[2] < dist for a, b in zip(px, py)])


# ------------------------------------------------------------------ geometry
def build(B, rail, base):
    """B: detail_build.DetailBuilder (its Geo, road frame, board()). base: elevation base removed from Z"""
    g = B.g
    n_rail_m = 0.0
    for t in rail["tracks"]:
        P, z = t["P"], t["z"] - base
        d = np.gradient(P, axis=0)
        d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)
        n = np.c_[-d[:, 1], d[:, 0]]
        s = t["s"] - t["s"][0]
        m = len(P)
        # ballast: top 2.9 m wide (sleeper texture), shoulders down to 4.2 m at the toe
        prof = [(-2.1, -0.62), (-1.45, -0.17), (1.45, -0.17), (2.1, -0.62)]
        V = np.zeros((m, 4, 3))
        for j, (o, dz) in enumerate(prof):
            V[:, j, :2] = P + n * o
            V[:, j, 2] = z + dz
        # where the track crosses the road the bed would stick up out of the asphalt: sink it there
        if t["crossing"].any():
            sink = np.zeros(m)
            for pk in np.nonzero(t["crossing"])[0]:
                sink = np.maximum(sink, np.clip(1.0 - np.abs(s - s[pk]) / 6.0, 0, 1))
            V[:, :, 2] -= sink[:, None] * 0.6
        Vf = V.reshape(-1, 3)
        UV = np.zeros((m, 4, 2))
        UV[:, :, 1] = (s / 6.0)[:, None]
        UV[:, 0, 0], UV[:, 1, 0], UV[:, 2, 0], UV[:, 3, 0] = -0.3, 0.0, 1.0, 1.3
        F = []
        for i in range(m - 1):
            for j in range(3):
                a, b2, c, dd = i * 4 + j, i * 4 + j + 1, (i + 1) * 4 + j + 1, (i + 1) * 4 + j
                F += [(a, b2, c), (a, c, dd)]
        F = np.array(F, np.int64)
        P3 = Vf[F]
        cz = (P3[:, 1, 0] - P3[:, 0, 0]) * (P3[:, 2, 1] - P3[:, 0, 1]) - (P3[:, 2, 0] - P3[:, 0, 0]) * (P3[:, 1, 1] - P3[:, 0, 1])
        F[cz < 0] = F[cz < 0][:, [0, 2, 1]]
        g.add("det_ballast_old" if t.get("disused") else "det_ballast", Vf, F, UV.reshape(-1, 2), "vis")
        rail_mat = "det_rail_rust" if t.get("disused") else "det_rail"
        # rails: head 0.07 wide, top 0.0 (rail top = z), web down to the sleepers; quads every 4 m
        for side in (-1, 1):
            c0 = side * GAUGE / 2 + side * 0.035
            for i in range(0, m - 2, 2):
                j = min(i + 2, m - 1)
                pa, pb = P[i] + n[i] * c0, P[j] + n[j] * c0
                za, zb = z[i], z[j]
                if t["crossing"][i] or t["crossing"][j]:
                    za, zb = za + 0.008, zb + 0.008               # flush with the asphalt in the crossing
                for (o1, o2, h1, h2) in ((-0.035, 0.035, 0.0, 0.0), (-0.035, -0.035, -0.16, 0.0), (0.035, 0.035, 0.0, -0.16)):
                    q = [(pa[0] + n[i, 0] * o1, pa[1] + n[i, 1] * o1, za + h1), (pb[0] + n[j, 0] * o1, pb[1] + n[j, 1] * o1, zb + h1),
                         (pb[0] + n[j, 0] * o2, pb[1] + n[j, 1] * o2, zb + h2), (pa[0] + n[i, 0] * o2, pa[1] + n[i, 1] * o2, za + h2)]
                    g.quad(rail_mat, *q, uv=((0, 0), (1, 0), (1, 1), (0, 1)), double=True)
        n_rail_m += s[-1]
        if t.get("electrified"):
            B.notes["catenary_masts"] = B.notes.get("catenary_masts", 0) + catenary(B, P, n, z, s, t["crossing"])
    B.notes["railway_m"] = int(n_rail_m)
    try:
        level_crossings(B, rail)
    except Exception as e:  # noqa
        import traceback
        print("[track] level crossings failed:", e)
        traceback.print_exc()
    platforms(B, rail["platforms"])


def catenary(B, P, n, z, s, crossing):
    """overhead line of an electrified track (OSM electrified=contact_line): a steel mast every 60 m with a
    cantilever, the contact wire 5.6 m above the rail and the messenger wire sagging between the masts"""
    g = B.g
    tops = []
    for v in np.arange(12.0, s[-1] - 4.0, 60.0):
        i = int(min(np.searchsorted(s, v), len(s) - 1))
        if crossing[max(0, i - 4):i + 5].any():
            continue                                               # no mast in the level crossing
        m = P[i] + n[i] * 3.1
        yaw = math.atan2(n[i, 1], n[i, 0])
        g.box("det_metal", (m[0], m[1], z[i] - 0.9), (0.24, 0.2, 8.4), yaw=yaw, uv_full=True)
        g.tube("det_metal", [(m[0], m[1], z[i] + 7.0), (P[i, 0], P[i, 1], z[i] + 6.95)], 0.04, sides=3)
        g.tube("det_metal", [(m[0], m[1], z[i] + 5.1), (P[i, 0], P[i, 1], z[i] + 5.7)], 0.04, sides=3)
        tops.append(i)
    for a, b in zip(tops[:-1], tops[1:]):
        if s[b] - s[a] > 130.0:
            continue
        ks = np.linspace(a, b, 7).astype(int)
        f = np.linspace(0, 1, 7)
        g.tube("det_wire", [(P[k, 0], P[k, 1], z[k] + 5.6) for k in ks], 0.02, sides=3)
        g.tube("det_wire", [(P[k, 0], P[k, 1], z[k] + 6.95 - 4 * 0.9 * ff * (1 - ff)) for k, ff in zip(ks, f)], 0.02, sides=3)
    return len(tops)


def _road_at(B, c):
    """the road a track crosses at c: ("loop", sample) or ("way", street index), or None"""
    i, d = B.nearest(float(c[0]), float(c[1]))
    if d < B.hw_at(i) + 1.0:
        return ("loop", i)
    S = B.S
    if S is not None and S.get("net") is not None:
        import roadnet as NET
        if NET.field_at(S, np.asarray(c, float)[None])[0] < 0.6:
            own, _ = NET._owner(S, np.asarray(c, float)[None])
            if own[0] >= 0:
                w = S["ways"][int(own[0])]
                if not w.get("bridge") and w["cls"] not in ("cycleway", "footway", "path", "pedestrian"):
                    return ("way", int(own[0]))
    return None


def _ends(S):
    if "_rx_ends" not in S:
        ok = np.array([len(w["P"]) >= 2 and w["cls"] not in ("cycleway", "footway", "path", "pedestrian", "steps")
                       for w in S["ways"]], bool)
        E0 = np.array([w["P"][0] for w in S["ways"]], float)
        E1 = np.array([w["P"][-1] for w in S["ways"]], float)
        S["_rx_ends"] = (ok, E0, E1)
    return S["_rx_ends"]


def _resample(P, ds=1.0):
    P = np.asarray(P, float)
    seg = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    if seg[-1] < 1e-6:
        return P[:1], np.zeros(1)
    s = np.arange(0, seg[-1] + 1e-6, ds)
    return np.c_[np.interp(s, seg, P[:, 0]), np.interp(s, seg, P[:, 1])], s


def _path(B, road, c, t0, sgn, length):
    """the road's centre line from the crossing (projection of c) outwards in direction sgn * t0, every 1 m, up to
    length m (on along the streets that continue it). -> (Q (m, 2), T (m, 2) unit tangents pointing away)"""
    if road[0] == "loop":
        i0 = road[1]
        st = B.c["step"]
        k = int(math.ceil(length / st)) + 2
        tl = np.array([B.tx[i0], B.ty[i0]])
        dirn = 1 if tl @ t0 * sgn > 0 else -1
        ii = (i0 + dirn * np.arange(k)) % B.N
        P = np.c_[B.cx[ii], B.cy[ii]]
        cpr = np.array([B.cx[i0], B.cy[i0]]) + tl * float((np.asarray(c) - [B.cx[i0], B.cy[i0]]) @ tl)
        P = np.vstack([cpr, P[1:]])
    else:
        S = B.S
        n = road[1]
        P0 = np.asarray(S["ways"][n]["P"], float)
        # projection of c onto the way
        a, b = P0[:-1], P0[1:]
        ab = b - a
        tt = np.clip(np.einsum("ij,ij->i", np.asarray(c) - a, ab) / np.maximum(np.einsum("ij,ij->i", ab, ab), 1e-9), 0, 1)
        q = a + ab * tt[:, None]
        j = int(np.argmin(np.hypot(*(q - c).T)))
        tw = ab[j] / max(np.linalg.norm(ab[j]), 1e-9)
        fwd = (tw @ t0) * sgn > 0
        P = np.vstack([q[j], P0[j + 1:]]) if fwd else np.vstack([q[j], P0[j::-1]])
        ok, E0, E1 = _ends(S)
        used = {n}
        tot = float(np.hypot(*np.diff(P, axis=0).T).sum()) if len(P) > 1 else 0.0
        for _ in range(5):
            if tot >= length or len(P) < 2:
                break
            e = P[-1]
            de = P[-1] - P[-2]
            de /= max(np.linalg.norm(de), 1e-9)
            best, bs = None, 0.6
            for m in np.nonzero(ok & ((np.hypot(*(E0 - e).T) < 2.5) | (np.hypot(*(E1 - e).T) < 2.5)))[0]:
                if m in used:
                    continue
                Pm = np.asarray(S["ways"][m]["P"], float)
                if np.hypot(*(Pm[-1] - e)) < np.hypot(*(Pm[0] - e)):
                    Pm = Pm[::-1]
                dm = Pm[min(2, len(Pm) - 1)] - Pm[0]
                dm /= max(np.linalg.norm(dm), 1e-9)
                if dm @ de > bs:
                    best, bs = Pm, float(dm @ de)
                    bm = m
            if best is None:
                break
            used.add(bm)
            P = np.vstack([P, best[1:]])
            tot += float(np.hypot(*np.diff(best, axis=0).T).sum())
    Q, s = _resample(P, 1.0)
    Q = Q[s <= length + 1e-6]
    if len(Q) < 2:
        return Q, np.tile(t0 * sgn, (len(Q), 1))
    T = np.gradient(Q, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
    return Q, T


def _surface_z(B, Q):
    """scene height of the asphalt at Q (the street network's settled surface, else the loop road's)"""
    Q = np.asarray(Q, float).reshape(-1, 2)
    S = B.S
    if S is not None and S.get("net") is not None and "A" in S["net"]:
        import roadnet as NET
        f = NET.field_at(S, Q)
        z = np.full(len(Q), np.nan)
        on = f < 0.4
        if on.any():
            z[on] = NET.height(B, S, Q[on])
        rest = ~on
    else:
        z = np.full(len(Q), np.nan)
        rest = np.ones(len(Q), bool)
    for q in np.nonzero(rest)[0]:
        px, py = Q[q]
        i, _ = B.nearest(float(px), float(py))
        tl = np.array([B.tx[i], B.ty[i]])
        a = float((Q[q] - [B.cx[i], B.cy[i]]) @ tl) / B.c["step"]
        j = (i + (1 if a >= 0 else -1)) % B.N
        f_ = min(abs(a), 1.0)
        z[q] = B.cz[i] * (1 - f_) + B.cz[j] * f_
    return z


def _rect(B, p, face, mat, w, h, zb, post=True, post_top=None):
    """a w x h board facing `face` (towards the drivers who read it), bottom zb m over the ground, on a post"""
    zg = B.ground(float(p[0]), float(p[1]))
    f = np.asarray(face, float)
    f = f / max(np.linalg.norm(f), 1e-9)
    r = np.array([-f[1], f[0]])
    c = np.asarray(p, float) + f * 0.05
    z0 = zg + zb
    a, b = c + r * w / 2, c - r * w / 2                        # a on the reader's left
    B.g.quad(mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z0 + h), (a[0], a[1], z0 + h))
    a2, b2 = a - f * 0.02, b - f * 0.02
    B.g.quad("det_signback", (b2[0], b2[1], z0), (a2[0], a2[1], z0), (a2[0], a2[1], z0 + h), (b2[0], b2[1], z0 + h))
    if post:
        top = zb + h if post_top is None else post_top
        B.g.box("det_metal", (p[0] - f[0] * 0.03, p[1] - f[1] * 0.03, zg - 0.3), (0.07, 0.07, top + 0.3),
                yaw=math.atan2(f[1], f[0]), uv_full=True)


def _arm(B, c, f, ang, half_len, width, mat="det_andrew"):
    """one board of a St Andrew's cross: centre c (x, y, z), facing f, at ang to the horizontal"""
    r = np.array([-f[1], f[0]])
    ux, uz = math.cos(ang), math.sin(ang)
    a = (c[0] + r[0] * ux * half_len, c[1] + r[1] * ux * half_len, c[2] - uz * half_len)
    b = (c[0] - r[0] * ux * half_len, c[1] - r[1] * ux * half_len, c[2] + uz * half_len)
    wx, wy, wz = r[0] * uz * width / 2, r[1] * uz * width / 2, ux * width / 2
    q = [(a[0] - wx, a[1] - wy, a[2] - wz), (b[0] - wx, b[1] - wy, b[2] - wz),
         (b[0] + wx, b[1] + wy, b[2] + wz), (a[0] + wx, a[1] + wy, a[2] + wz)]
    # front faces +f: counter-clockwise seen from the front
    n_ = np.cross(np.subtract(q[1], q[0]), np.subtract(q[2], q[0]))
    if n_[0] * f[0] + n_[1] * f[1] < 0:
        q = q[::-1]
    B.g.quad(mat, *q, uv=((0, 0), (1, 0), (1, 1), (0, 1)))
    qb = [(p[0] - f[0] * 0.015, p[1] - f[1] * 0.015, p[2]) for p in q[::-1]]
    B.g.quad("det_signback", *qb)


def _crossing_post(B, p, face, kind, tracks, half):
    """St Andrew's cross on its post at p (facing the traffic), with the light signal (two red lamps, the white one
    under them, hoods, black backplate) or a STOP sign under it; a half barrier (drive, raised boom) beside it"""
    zg = B.ground(float(p[0]), float(p[1]))
    f = np.asarray(face, float)
    f = f / max(np.linalg.norm(f), 1e-9)
    r = np.array([-f[1], f[0]])                                 # the reader's left
    yaw_r = math.atan2(r[1], r[0])
    light, barrier = kind["light"], kind["barrier"]
    zc = zg + (3.35 if light else 2.6)                          # centre of the cross
    B.g.box("det_metal", (p[0], p[1], zg - 0.4), (0.11, 0.11, zc - zg + 0.85), yaw=yaw_r, uv_full=True)
    c = (p[0] + f[0] * 0.08, p[1] + f[1] * 0.08, zc)
    for ang in (math.radians(32), math.radians(-32)):
        _arm(B, c, f, ang, 0.62, 0.17)
    if tracks >= 2:                                             # more than one track: the lower half cross
        c2 = np.array([c[0], c[1], zc - 0.62])
        for sg in (1, -1):
            ang = math.radians(32) * sg
            cc = c2 + np.r_[r * sg * 0.26, -0.0]
            _arm(B, cc, f, ang, 0.3, 0.17)
    if light:
        zl = zc - 1.25
        B.g.box("det_xing_black", (p[0] + f[0] * 0.05, p[1] + f[1] * 0.05, zl), (1.05, 0.05, 0.62), yaw=yaw_r, uv_full=True)
        for o, dz, mat in ((-0.31, 0.36, "det_xing_red"), (0.31, 0.36, "det_xing_red"), (0.0, 0.07, "det_xing_white")):
            lx, ly = p[0] + r[0] * o + f[0] * 0.09, p[1] + r[1] * o + f[1] * 0.09
            B.g.box(mat, (lx, ly, zl + dz), (0.21, 0.03, 0.21), yaw=yaw_r, uv_full=True)
            hx, hy = p[0] + r[0] * o + f[0] * 0.18, p[1] + r[1] * o + f[1] * 0.18
            B.g.box("det_xing_black", (hx, hy, zl + dz + 0.21), (0.25, 0.2, 0.025), yaw=yaw_r, uv_full=True)
    elif not barrier:
        import city as CT
        CT.sign(B, np.asarray(p, float) + f * 0.04, f, ["det_sg_stop"], h_top=zc - zg - (0.95 if tracks >= 2 else 0.75),
                size=0.7, post=False)
    if barrier:
        q = np.asarray(p, float) - r * 0.65                     # the drive: on the far side of the post from the road
        B.g.box("det_xing_yellow", (q[0], q[1], zg - 0.1), (0.42, 0.36, 1.15), yaw=yaw_r, tile=1.0)
        L = max(half + 0.2, 3.0)
        B.g.box("det_rail_x", (q[0] + f[0] * 0.25, q[1] + f[1] * 0.25, zg + 0.85), (0.09, 0.09, L), yaw=yaw_r, uv_full=True)


def _paint_strip(B, a, b, width, zfn):
    """a painted bar from a to b (centre line of the bar), width m wide, following the surface"""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = float(np.hypot(*(b - a)))
    if L < 0.3:
        return
    t = (b - a) / L
    n = np.array([-t[1], t[0]])
    k = max(1, int(math.ceil(L / 0.6)))
    s = np.linspace(0, L, k + 1)
    P0 = a + t * s[:, None] - n * width / 2
    P1 = a + t * s[:, None] + n * width / 2
    z0, z1 = zfn(P0), zfn(P1)
    V = np.r_[np.c_[P0, z0], np.c_[P1, z1]]
    F = []
    for i in range(k):
        F += [(i, i + 1, k + 2 + i), (i, k + 2 + i, k + 1 + i)]
    F = np.array(F, np.int64)
    d = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])[:, 2] < 0
    F[d] = F[d][:, [0, 2, 1]]
    UV = np.r_[np.c_[s / 2.0, np.zeros(k + 1)], np.c_[s / 2.0, np.ones(k + 1)]]
    B.g.add("det_paint", V, F, UV, "vis")


def _in_road(B, C, road):
    """which points C are on the road surface (0.5 m beyond its edge counts: the panels reach past it)"""
    if road[0] == "loop":
        return np.array([B.nearest(float(a), float(b))[1] < B.hw_at(B.nearest(float(a), float(b))[0]) + 0.5
                         for a, b in C], bool)
    import roadnet as NET
    return NET.field_at(B.S, C) < 0.5


def _panels(B, P, N, s, on, road):
    """the crossing panels over one track where it is on the road: rubber/concrete panels, the flangeways, the
    panel joints - a decal 4 mm over the asphalt (which has the same rows: railway.apply_surface)"""
    U = np.array(sorted({u * sg for u in XING_U if u <= 1.94 for sg in (-1.0, 1.0)}))
    k = np.nonzero(on)[0]
    if len(k) < 1:
        return 0
    # the run, three samples further each way, at XING_DS, trimmed to the road
    a, b = max(k[0] - 3, 0), min(k[-1] + 3, len(P) - 1)
    ss = np.arange(s[a], s[b] + 1e-6, XING_DS)
    if len(ss) < 2:
        return 0
    C = np.c_[np.interp(ss, s, P[:, 0]), np.interp(ss, s, P[:, 1])]
    inr = np.nonzero(_in_road(B, C, road))[0]
    if len(inr) < 2:
        return 0
    ss, C = ss[inr[0]:inr[-1] + 1], C[inr[0]:inr[-1] + 1]
    Nn = np.c_[np.interp(ss, s, N[:, 0]), np.interp(ss, s, N[:, 1])]
    Nn /= np.maximum(np.linalg.norm(Nn, axis=1, keepdims=True), 1e-9)
    G = C[:, None, :] + Nn[:, None, :] * U[None, :, None]
    m, n = G.shape[:2]
    Q = G.reshape(-1, 2)
    z = _surface_z(B, Q) + 0.004
    V = np.c_[Q, z]
    UV = np.c_[np.tile((U + 1.95) / 3.9, m), np.repeat((ss - ss[0]) / 2.4, n)]
    F = []
    for i in range(m - 1):
        for j in range(n - 1):
            a0 = i * n + j
            F += [(a0, a0 + n, a0 + n + 1), (a0, a0 + n + 1, a0 + 1)]
    F = np.array(F, np.int64)
    d = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])[:, 2] < 0
    F[d] = F[d][:, [0, 2, 1]]
    B.g.add("det_xing_panel", V, F, UV, "vis")
    return 1


def _kind(rail, cs, tracks):
    """equipment of a crossing from the OSM level_crossing nodes within 25 m (crossing:light / crossing:barrier);
    unmapped: the main line has light signals, the branch lines and the works' spurs crosses and a STOP sign"""
    light = barrier = False
    found = False
    for cx_, cy_, tg in rail["crossings"]:
        if min(math.hypot(cx_ - c[0], cy_ - c[1]) for c in cs) < 25.0:
            found = True
            light |= tg.get("crossing:light") == "yes" or tg.get("crossing") == "traffic_signals"
            barrier |= tg.get("crossing:barrier") in ("half", "full", "yes", "double_half")
    if not found:
        light = any(t.get("usage") == "main" for t in tracks)
    return dict(light=light, barrier=barrier)


def level_crossings(B, rail):
    """every place a track crosses a road at grade - the loop road or any street of the town - built where it is:
    the crossing panels over the rails, and on both approaches, on the right, a St Andrew's cross (with the light
    signal, a half barrier or a STOP sign as OSM has it), the stop line, and the warning ahead (in town the triangle
    50 m before; outside, the triangle with the 3-2-1 countdown boards at 240, 160 and 80 m).
    (Before, every street crossing in the works was signposted on the nearest point of the loop road - Petofi
    utca, 700 m away - and nothing stood at the works.)"""
    ev = []
    n_pan = 0
    for ti, t in enumerate(rail["tracks"]):
        if t.get("lifted"):
            continue
        P, s = t["P"], t["s"]
        d = np.gradient(P, axis=0)
        d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
        N = np.c_[-d[:, 1], d[:, 0]]
        on = np.asarray(t["crossing"], bool)
        e_ = np.diff(np.r_[0, on.astype(int), 0])
        for a, b in zip(np.nonzero(e_ == 1)[0], np.nonzero(e_ == -1)[0]):
            m = (a + b - 1) // 2
            road = _road_at(B, P[m])
            if road is None:
                continue
            run = np.zeros(len(P), bool)
            run[a:b] = True
            n_pan += _panels(B, P, N, s, run, road)
            ev.append(dict(c=P[m].copy(), rd=d[m].copy(), road=road, t=t))
    # one crossing per place: the tracks within 30 m of each other on the same road
    groups = []
    for e in ev:
        for g in groups:
            if g[0]["road"][0] == e["road"][0] and min(np.hypot(*(x["c"] - e["c"])) for x in g) < 30.0:
                g.append(e)
                break
        else:
            groups.append([e])
    n = n_sig = 0
    S = B.S
    for g in groups:
        tracks = [x["t"] for x in g]
        if all(t.get("disused") for t in tracks):
            n += 1
            continue                                            # out of use: the rails in the road, nothing else
        road = g[0]["road"]
        c0 = np.mean([x["c"] for x in g], axis=0)
        if road[0] == "loop":
            i0 = road[1]
            t0 = np.array([B.tx[i0], B.ty[i0]])
            half = B.hw_at(i0)
            vill = getattr(B, "inside_village", None)
            town = bool(vill[i0 % B.N]) if vill is not None else False
        else:
            w = S["ways"][road[1]]
            P0 = np.asarray(w["P"], float)
            j = int(np.argmin(np.hypot(*(P0 - c0).T)))
            t0 = P0[min(j + 1, len(P0) - 1)] - P0[max(j - 1, 0)]
            t0 = t0 / max(np.linalg.norm(t0), 1e-9)
            half = w["w"] / 2
            town = bool(w.get("town")) or w["cls"] in ("residential", "living_street", "service")
        kind = _kind(rail, [x["c"] for x in g], tracks)
        ntr = len({id(x["t"]) for x in g})
        zfn = lambda Q_: _surface_z(B, Q_) + 0.012
        for sgn in (1.0, -1.0):
            # how far the panels reach on this side of c0, along the road
            ext = 0.0
            for x in g:
                sn = abs(float(x["rd"] @ t0))
                sn = math.sqrt(max(1.0 - sn * sn, 0.12))         # sine of the crossing angle
                ext = max(ext, sgn * float((x["c"] - c0) @ t0) + 1.95 / sn)
            reach = 250.0 if not town else 60.0
            Q, T = _path(B, road, c0, t0, sgn, ext + reach)
            if len(Q) < 3:
                continue
            sp = int(min(round(ext + 2.2), len(Q) - 1))
            fwd = T[sp]                                         # pointing away from the crossing = towards the drivers
            rgt = np.array([-fwd[1], fwd[0]])                   # the approaching driver's right (they drive along -fwd)
            off = half + (0.85 if town else 1.35)
            p = Q[sp] + rgt * off
            if S is not None and S.get("net") is not None:
                import roadnet as NET
                for extra in (0.0, 0.8, 1.6, 2.4):
                    if NET.field_at(S, (Q[sp] + rgt * (off + extra))[None])[0] > 0.25:
                        p = Q[sp] + rgt * (off + extra)
                        break
            _crossing_post(B, p, fwd, kind, ntr, half)
            n_sig += 1
            if kind["light"] or not kind["barrier"]:
                # stop line across the approaching lane, level with the post
                sl = Q[min(sp + 1, len(Q) - 1)]
                lane = half > 2.6
                _paint_strip(B, sl - rgt * (0.05 if lane else -(-half + 0.3)), sl + rgt * (half - 0.3), 0.4, zfn)
            # the warning ahead (not in the works' yards)
            tri = "det_sign_rail" if kind["barrier"] else "det_sign_rail_nb"
            if road[0] == "way" and S["ways"][road[1]]["cls"] == "service":
                pass
            elif town:
                k = int(min(round(ext + 50.0), len(Q) - 1))
                if k > sp + 15:
                    pp = Q[k] + np.array([-T[k][1], T[k][0]]) * (half + 0.9)
                    _rect(B, pp, T[k], tri, 0.9, 0.8, 1.6)
            else:
                for dist, cd in ((240.0, "det_rail_cd3"), (160.0, "det_rail_cd2"), (80.0, "det_rail_cd1")):
                    k = int(round(ext + dist))
                    if k >= len(Q):
                        continue
                    lat = np.array([-T[k][1], T[k][0]]) * (half + 1.5)
                    pp = Q[k] + lat
                    _rect(B, pp, T[k], cd, 0.45, 1.4, 0.55, post_top=2.9 if dist == 240.0 else 1.95 + 0.0)
                    if dist == 240.0:
                        _rect(B, pp, T[k], tri, 0.9, 0.8, 2.05, post=False)
        n += 1
    B.notes["level_crossings"] = n
    B.notes["level_crossing_posts"] = n_sig
    B.notes["level_crossing_panels"] = n_pan


def make_textures(tex_dir):
    """the St Andrew's cross (white, red border), crossing panels, the lamps, the warning signs and countdown boards"""
    import os
    from PIL import Image, ImageDraw
    rng = np.random.default_rng(7)
    im = Image.new("RGB", (256, 48), (246, 246, 242))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 255, 47), outline=(206, 18, 28), width=7)
    im.save(os.path.join(tex_dir, "det_andrew_diff.png"))
    # crossing panels: across = u from -1.95 to 1.95 m, along = 2.4 m (a joint every 1.2 m)
    W, H = 512, 256
    u = (np.arange(W) + 0.5) / W * 3.9 - 1.95
    v = (np.arange(H) + 0.5) / H * 2.4
    g = rng.normal(0, 1, (H // 4, W // 4))
    g = np.asarray(Image.fromarray(((g - g.min()) / (g.max() - g.min()) * 255).astype(np.uint8)).resize((W, H)), np.float32) / 255.0
    A = np.dstack([104 + 26 * g, 102 + 25 * g, 98 + 24 * g]) * (0.88 + 0.24 * rng.random((H, W)))[..., None]
    au = np.abs(u)[None, :] * np.ones((H, 1))
    dark = lambda m, col: A.__setitem__(m, np.array(col, np.float32) * (0.85 + 0.3 * rng.random((int(m.sum()), 1))))
    dark((au > 0.62) & (au < 0.7175), (34, 32, 30))                       # flangeway
    dark((au >= 0.7175) & (au < 0.7875), (128, 124, 118))                 # rail head (worn bright)
    dark((au >= 0.7875) & (au < 0.81), (40, 38, 36))
    dark((au > 1.84) & (au < 1.9), (30, 30, 30))                          # sealed joint to the asphalt
    jn = (np.abs(((v / 1.2) % 1.0) - 0.0) < 0.012)[:, None] | (np.abs(((v / 1.2) % 1.0) - 1.0) < 0.012)[:, None]
    jm = jn & (au < 1.84) & ~((au > 0.62) & (au < 0.81))
    dark(jm, (52, 50, 48))
    tyre = np.exp(-((au - 1.25) / 0.25) ** 2) * 0.12                       # tyres polish the outer panels
    A *= (1.0 - tyre)[..., None]
    Image.fromarray(np.clip(A, 0, 255).astype(np.uint8)).save(os.path.join(tex_dir, "det_xing_panel_diff.png"))
    Image.new("RGB", (8, 8), (78, 10, 8)).save(os.path.join(tex_dir, "det_xing_red_diff.png"))
    Image.new("RGB", (8, 8), (250, 250, 240)).save(os.path.join(tex_dir, "det_xing_white_diff.png"))
    Image.new("RGB", (8, 8), (18, 18, 18)).save(os.path.join(tex_dir, "det_xing_black_diff.png"))
    Image.new("RGB", (8, 8), (214, 170, 30)).save(os.path.join(tex_dir, "det_xing_yellow_diff.png"))
    # warning sign, level crossing without barrier: a steam engine in the red triangle
    S_ = 256
    im = Image.new("RGB", (S_, S_), (167, 167, 167))
    d = ImageDraw.Draw(im)
    d.polygon([(S_ / 2, 12), (S_ - 8, S_ - 22), (8, S_ - 22)], fill=(200, 20, 30))
    d.polygon([(S_ / 2, 52), (S_ - 46, S_ - 44), (46, S_ - 44)], fill=(245, 245, 245))
    k = (15, 15, 15)
    d.rectangle((84, 150, 168, 182), fill=k)                              # boiler
    d.rectangle((150, 128, 176, 182), fill=k)                             # cab
    d.rectangle((146, 122, 180, 128), fill=k)
    d.rectangle((92, 132, 102, 150), fill=k)                              # chimney
    d.polygon([(76, 192), (84, 178), (84, 192)], fill=k)                  # cow catcher
    for cx in (100, 128, 160):
        d.ellipse((cx - 10, 180, cx + 10, 200), fill=k)
    d.rectangle((76, 192, 182, 196), fill=k)
    im.save(os.path.join(tex_dir, "det_sign_rail_nb_diff.png"))
    # countdown boards (3, 2, 1 red oblique stripes on white)
    for nst in (1, 2, 3):
        im = Image.new("RGB", (64, 200), (246, 246, 242))
        d = ImageDraw.Draw(im)
        for q in range(nst):
            y0 = 100 + (q - (nst - 1) / 2.0) * 52
            d.polygon([(0, y0 + 2), (64, y0 - 22), (64, y0 + 2), (0, y0 + 26)], fill=(206, 18, 28))
        d.rectangle((0, 0, 63, 199), outline=(60, 60, 60), width=2)
        im.save(os.path.join(tex_dir, "det_rail_cd%d_diff.png" % nst))


def platforms(B, plats):
    n = 0
    for L in plats:
        L = np.asarray(L, float)
        closed = len(L) >= 4 and np.allclose(L[0], L[-1])
        if not closed:                                   # a line: 3 m wide strip
            seg = np.r_[0, np.cumsum(np.hypot(*np.diff(L, axis=0).T))]
            if seg[-1] < 5:
                continue
            s = np.arange(0, seg[-1] + 0.1, 4.0)
            Pl = np.c_[np.interp(s, seg, L[:, 0]), np.interp(s, seg, L[:, 1])]
            d = np.gradient(Pl, axis=0)
            d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)
            nn = np.c_[-d[:, 1], d[:, 0]]
            poly = np.vstack([Pl + nn * 1.5, (Pl - nn * 1.5)[::-1]])
        else:
            poly = L[:-1]
        import landmarks as LM
        poly = LM._ccw(poly)
        zg = np.array([B.ground(px, py) for px, py in poly])
        top = float(np.median(zg)) + 0.55
        for k in range(len(poly)):
            LM.wall(B, poly[k], poly[(k + 1) % len(poly)], float(zg.min()) - 0.3, top, "det_concrete", 2.0)
        LM.flat_cap(B, poly, top, "det_concrete")
        n += 1
    B.notes["platforms"] = n
