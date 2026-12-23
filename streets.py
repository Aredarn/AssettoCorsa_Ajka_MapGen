"""
streets.py - the town and village streets around the loop as drivable roads ("open world", trackcfg "open_streets").

Every OSM street (primary ... residential, living streets, service roads and alleys) within the terrain area becomes
its own asphalt ribbon, with the ground under it flattened across and solid (collision), so the side streets of
Ajka, Tosok, Kolontar, Devecser and Bakonygyepes can be driven, not just looked at.

  prepare()          street centre lines from OSM, cut where they run on the loop road or past the terrain edge
  terrain_rows()     terrain points along each street: flat across, following the ground along it
  near_mask()        terrain triangles near a street (made collision geometry)
  build()            the asphalt ribbons (detail_build Geo, group "road" = drivable), trimmed at junctions
(c) OpenStreetMap contributors, ODbL.
"""
import math

import numpy as np

# carriageway width (m) and junction priority by OSM class (higher priority = drawn through the junction)
CLASS = {
    "primary": (7.0, 7), "primary_link": (5.0, 6), "secondary": (6.5, 6), "secondary_link": (4.5, 5),
    "tertiary": (6.0, 5), "tertiary_link": (4.5, 4), "unclassified": (5.0, 4), "residential": (5.0, 3),
    "living_street": (4.0, 2), "service": (3.6, 1), "pedestrian": (4.0, 1),
}
PAVED = ("asphalt", "chipseal", "concrete", "concrete:plates", "concrete:lanes", "paved", "paving_stones", "sett")   # tracks to drive on
CYCLE_W = 2.4                  # cycle paths (cls "cycleway"): part of the road surface, no cars, no priority
SERVICE_NO = ("driveway", "emergency_access")      # every other service road (alleys, yards, works roads) is drivable
STEP = 3.0                     # m between street samples
LOOP_PRIO = 9                  # the loop road outranks every street
RING_W, RING_PRIO = 7.0, 8     # roundabout circulatory carriageway: width, priority over all arms
MARKED = ("primary", "secondary", "tertiary", "primary_link", "secondary_link", "tertiary_link")
FADE = 3.0                     # m beyond a street's edge over which a joining street blends into its surface
END_E = 12.0                   # within this distance of a way's terminating end it counts as "ending here"


def _resample(P, step=STEP):
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    if L[-1] < 1e-6:
        return P[:1], np.zeros(1)
    s = np.linspace(0, L[-1], max(2, int(round(L[-1] / step)) + 1))
    return np.c_[np.interp(s, L, P[:, 0]), np.interp(s, L, P[:, 1])], s


AERIAL_SIGMA = 14.0           # m: reach of one measured centre-line offset in the displacement field
AERIAL_MAX = 5.0              # m: larger offsets measured on the aerial photo are not trusted


AERIAL_WEIGHT = dict(motorway=30.0, trunk=30.0, primary=30.0, secondary=20.0, tertiary=12.0, unclassified=4.0, residential=2.0)


def _aerial_trend(geo, data, to_local, log=print):
    """v103 (the user: "random S bends in straights"): the offset measured on the aerial photo jumps about by 2-3 m along a road (tree shadows, verges, parked
    cars), and laid on the line point by point it bent straight roads. Only its slow part counts: whole roads strung together, features shorter than some
    400 m left out; where nothing was measured it fades out over hundreds of metres. -> (points, shifts, weights)"""
    import dual as DU
    import road_heights as RH
    W = {}
    for i, e in geo.items():
        t = e.get("tags") or {}
        g = [p for p in e.get("geometry") or [] if p]
        if t.get("highway") in CLASS and t.get("junction") not in ("roundabout", "circular") and len(g) >= 2:
            X, Y = to_local(np.array([p["lon"] for p in g]), np.array([p["lat"] for p in g]))
            P = np.c_[X, Y]
            if np.hypot(*np.diff(P, axis=0).T).sum() > 1.0:
                W[i] = (t, P)
    MP, MD, MW, raw, left = [], [], [], [], []
    for seq in RH._chains(W):
        Ls, off, wgt, S0, a = [], [], [], [], 0.0
        for i, r in seq:
            P = W[i][1]
            l_ = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
            m = data.get(str(i))
            if m and m.get("prof"):
                R = np.array(m["prof"], float)
                if len(R) >= 3:
                    o = R[:, 2]
                    om = np.array([np.median(o[max(0, k - 2):k + 3]) for k in range(len(o))])
                    ok = (np.abs(o - om) < 1.5) & (np.abs(om) <= AERIAL_MAX)
                    s = R[ok, 0]
                    S0.append(a + (l_[-1] - s if r else s))
                    off.append(-om[ok] if r else om[ok])
            Ls.append(P[::-1] if r else P)
            a += l_[-1]
        P = np.vstack(Ls)
        P = P[np.r_[True, np.hypot(*np.diff(P, axis=0).T) > 0.05]]
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        if not S0 or not sum(len(q) for q in S0) or L[-1] < 5.0:
            continue
        s, o = np.concatenate(S0), np.concatenate(off)
        g = np.linspace(0, L[-1], max(3, int(L[-1] / 8.0) + 1))
        ds = g[1] - g[0]
        k = np.clip(np.round(s / ds).astype(int), 0, len(g) - 1)
        y, w = np.zeros(len(g)), np.full(len(g), 0.02)
        for q in np.unique(k):
            y[q], w[q] = np.median(o[k == q]), 1.0
        if L[-1] < 220.0 or len(g) < 8:
            x = np.full(len(g), float(np.median(o)) * min(1.0, len(o) / 5.0))
        else:
            x = DU._smooth(y, w, 75.0, ds=ds)
            for _ in range(4):
                x = DU._smooth(y, w / (1.0 + ((y - x) / 0.8) ** 2), 75.0, ds=ds)
        x = np.clip(x, -AERIAL_MAX, AERIAL_MAX)
        Q = np.c_[np.interp(g, L, P[:, 0]), np.interp(g, L, P[:, 1])]
        T = np.c_[np.interp(g + 6, L, P[:, 0]) - np.interp(g - 6, L, P[:, 0]), np.interp(g + 6, L, P[:, 1]) - np.interp(g - 6, L, P[:, 1])]
        T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
        MP.append(Q)
        MD.append(np.c_[-T[:, 1], T[:, 0]] * x[:, None])
        MW.append(np.full(len(g), AERIAL_WEIGHT.get(W[seq[0][0]][0]["highway"].replace("_link", ""), 1.0)))
        raw.append(np.abs(o)); left.append(np.abs(x))
    if not MP:
        return None
    log("open streets: aerial photo offsets as whole roads: %d roads, measured median %.1f m, used median %.1f m, at most %.1f m" % (
        len(MP), float(np.median(np.concatenate(raw))), float(np.median(np.concatenate(left))), max(float(q.max()) for q in left)))
    return np.vstack(MP), np.vstack(MD), np.concatenate(MW)


def _aerial_fix(elements, to_local, log=print):
    """the street centre lines and carriageway widths measured on aerial photos (road_widths.py ->
    road_widths.json): the OSM lines lie up to 5 m beside the asphalt in places while the OSM houses fit the photo
    (Tosokberend, by the school). -> (displace(P (n,2)) -> (n,2) shift, widths {way id: m}) or (None, {})"""
    import os, json
    import trackcfg as TC_
    fn = os.path.join(TC_.CACHE, "road_widths.json")
    if not TC_.T.get("aerial_streets", True) or not os.path.exists(fn):
        return None, {}
    data = json.load(open(fn)).get("ways", {})
    geo = {e["id"]: e for e in elements if e.get("type") == "way" and str(e["id"]) in data}
    MP, MD, widths = [], [], {}
    for sid, r in data.items():
        e = geo.get(int(sid))
        if e is None or not r.get("prof"):
            continue
        if r["n"] >= 4 and r["iqr"] <= 1.6 and r["n"] >= 0.35 * max(r.get("tries", r["n"]), 1):
            widths[int(sid)] = float(r["w"])
        g = [p for p in e.get("geometry") or [] if p]
        if len(g) < 2:
            continue
        X, Y = to_local(np.array([p["lon"] for p in g]), np.array([p["lat"] for p in g]))
        P = np.c_[X, Y]
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        R = np.array(r["prof"], float)
        if len(R) < 3:
            continue
        o = R[:, 2]
        om = np.array([np.median(o[max(0, i - 2):i + 3]) for i in range(len(o))])
        ok = (np.abs(o - om) < 1.5) & (np.abs(om) <= AERIAL_MAX)
        if ok.sum() < 3:
            continue
        s = R[ok, 0]
        Q = np.c_[np.interp(s, L, P[:, 0]), np.interp(s, L, P[:, 1])]
        T = np.c_[np.interp(s + 2, L, P[:, 0]) - np.interp(s - 2, L, P[:, 0]),
                  np.interp(s + 2, L, P[:, 1]) - np.interp(s - 2, L, P[:, 1])]
        T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
        MP.append(Q)
        MD.append(np.c_[-T[:, 1], T[:, 0]] * om[ok][:, None])
    if not MP:
        return None, widths
    MP, MD = np.vstack(MP), np.vstack(MD)
    MW = np.ones(len(MP))
    import mainroads as MR_
    if MR_.on():
        hw_ = {e["id"]: e for e in elements if e.get("type") == "way" and (e.get("tags") or {}).get("highway")}
        r_ = _aerial_trend(hw_, data, to_local, log=log)
        if r_ is None:
            return None, widths
        MP, MD, MW = r_
    cell = AERIAL_SIGMA * 2
    G = {}
    for k, (a, b) in enumerate(MP):
        G.setdefault((int(a // cell), int(b // cell)), []).append(k)

    def displace(P):
        out = np.zeros_like(P, dtype=float)
        for j, p in enumerate(P):
            ks = [k for dx in (-1, 0, 1) for dy in (-1, 0, 1) for k in G.get((int(p[0] // cell) + dx, int(p[1] // cell) + dy), ())]
            if not ks:
                continue
            ks = np.array(ks)
            r2 = ((MP[ks] - p) ** 2).sum(1)
            w = np.exp(-0.5 * r2 / AERIAL_SIGMA ** 2) * MW[ks]
            out[j] = (w[:, None] * MD[ks]).sum(0) / (w.sum() + 0.35)
        return out
    log("open streets: aerial photo fix - %d centre-line offsets (median |%.1f| m), %d measured widths" % (
        len(MP), float(np.median(np.hypot(*MD.T))), len(widths)))
    return displace, widths


SIDE_GAP = 3.0                # m: a cycle path whose edge stays this close to a carriageway's edge runs beside it


def _split_side_paths(ways, near_loop, hw_loop):
    """-> (ways without the cycle paths that run beside a carriageway, those cycle paths)"""
    car = [w for w in ways if w["cls"] != "cycleway"]
    if not car or not any(w["cls"] == "cycleway" for w in ways):
        return ways, []
    import bridges_auto as BA_
    dks = [w for w in car if w.get("deck")]
    CP = np.vstack([w["P"] for w in car])
    CW = np.concatenate([np.full(len(w["P"]), w["w"] / 2) for w in car])
    G = {}
    for k, (a, b) in enumerate(CP):
        G.setdefault((int(a // 15), int(b // 15)), []).append(k)
    keep, side = [], []
    for w in ways:
        if w["cls"] != "cycleway":
            keep.append(w)
            continue
        if any(BA_._segx(d["P"], w["P"]) for d in dks):
            keep.append(w)                                 # (v101: under a road's bridge, not beside the road)
            continue
        gaps = np.full(len(w["P"]), 99.0)
        for j, q in enumerate(w["P"]):
            ks = [k for dx in (-1, 0, 1) for dy in (-1, 0, 1) for k in G.get((int(q[0] // 15) + dx, int(q[1] // 15) + dy), ())]
            if ks:
                ks = np.array(ks)
                gaps[j] = float((np.hypot(CP[ks, 0] - q[0], CP[ks, 1] - q[1]) - CW[ks]).min()) - w["w"] / 2
        _, dl = near_loop(w["P"])
        gaps = np.minimum(gaps, np.asarray(dl, float) - hw_loop - w["w"] / 2)
        if (gaps < SIDE_GAP).mean() > 0.5:
            side.append(dict(P=w["P"], w=w["w"], id=w["id"]))
        else:
            keep.append(w)
    return keep, side


def side_paths(B, S, near_loop, kerb=0.12, strip=0.6):
    """the cycle paths beside the carriageways: their own asphalt strip behind a kerb (at least `strip` m of verge
    from the road's edge), kerb high above the road beside them, never below the ground"""
    import roadnet as NET
    side = S.get("side_paths") or ()
    if not side:
        return
    idx = Index(S, cell=15.0)
    km = 0.0
    for sp in side:
        P = np.asarray(sp["P"], float)
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        if L[-1] < 6.0:
            continue
        s = np.arange(0.0, L[-1] + 1e-6, 1.0)
        C = np.c_[np.interp(s, L, P[:, 0]), np.interp(s, L, P[:, 1])]
        hw = sp["w"] / 2
        Q = C.copy()
        zr = np.full(len(C), np.nan)
        for j, p in enumerate(C):
            k, d = idx.query(float(p[0]), float(p[1]), rad=1)
            i_, dl = B.nearest(float(p[0]), float(p[1]))
            cand = []
            if k is not None:
                cand.append((d - float(S["shw"][k]), np.array([S["sx"][k], S["sy"][k]]), float(S["shw"][k])))
            if dl < 40.0:
                cand.append((dl - B.hw_at(i_), np.array([B.cx[i_ % B.N], B.cy[i_ % B.N]]), B.hw_at(i_)))
            if not cand:
                continue
            gap, c, rhw = min(cand, key=lambda r: r[0])
            v = p - c
            dv = float(np.hypot(*v))
            if dv < 1e-6:
                continue
            v /= dv
            need = rhw + strip + hw
            Q[j] = c + v * max(dv, need)
            zr[j] = float(NET.height(B, S, (c + v * (rhw - 0.3))[None])[0])
        ok = np.isfinite(zr)
        if ok.sum() < 6:
            continue
        # smooth the pushed-out line and its heights along the path
        ker = np.exp(-0.5 * (np.arange(-6, 7) / 3.0) ** 2)
        ker /= ker.sum()
        Qs = np.c_[np.convolve(np.pad(Q[:, 0], 6, mode="edge"), ker, "valid"), np.convolve(np.pad(Q[:, 1], 6, mode="edge"), ker, "valid")]
        zi = np.interp(np.arange(len(zr)), np.nonzero(ok)[0], zr[ok])
        zs = np.convolve(np.pad(zi, 6, mode="edge"), ker, "valid")
        T = np.gradient(Qs, axis=0)
        T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
        N = np.c_[-T[:, 1], T[:, 0]]
        A_, B_ = Qs + N * hw, Qs - N * hw
        zg = np.array([max(B.ground(float(a[0]), float(a[1])), B.ground(float(b[0]), float(b[1]))) for a, b in zip(A_, B_)])
        # v103: over a smoothed upper line of the ground, not its every bump: the paths looked like a washboard (Veszprem, by the arena)
        zg = np.max([np.pad(zg, 3, mode="edge")[k_:k_ + len(zg)] for k_ in range(7)], axis=0)
        zg = np.convolve(np.pad(zg, 6, mode="edge"), ker, "valid")
        z = np.minimum(np.maximum(zs + kerb, zg + 0.03), zg + 0.2)      # (v101: not on a hump above the verge)
        z = np.convolve(np.pad(z, 6, mode="edge"), ker, "valid")
        # gaps where the path crosses a street or the loop road (the crossing is the road itself)
        on_road = (NET.field_at(S, Qs) < 0.3) | (np.array([B.nearest(float(a), float(b))[1] for a, b in Qs]) < B.hw + 0.3)
        keep = ~on_road
        # v103: det_asphalt's picture is 1 x 4 (2 m wide, 8 m long); laid 2 m long its light and dark patches were stripes across the path
        V, F, UV = [], [], []
        for j in range(len(Qs) - 1):
            if not (keep[j] and keep[j + 1]):
                continue
            b0 = len(V)
            for jj in (j, j + 1):
                for e, (pt) in enumerate((A_[jj], B_[jj])):
                    V.append((pt[0], pt[1], z[jj]))
                    UV.append((e * sp["w"] / 2.0, s[jj] / 8.0))
                for pt in (A_[jj], B_[jj]):                          # skirt down to the ground
                    V.append((pt[0], pt[1], z[jj] - kerb - 0.25))
                    UV.append((0.0, s[jj] / 8.0))
                for pt in (A_[jj], B_[jj]):                          # (its upper edge has points of its own: the surface is not shaded round the corner)
                    V.append((pt[0], pt[1], z[jj]))
                    UV.append((0.0, s[jj] / 8.0 + 0.05))
            # top: 0,1 (j) 6,7 (j+1); skirts: 2,3 (j) 8,9 (j+1) below, 4,5 (j) 10,11 (j+1) above
            F += [(b0, b0 + 1, b0 + 7), (b0, b0 + 7, b0 + 6)]
            for f_ in ((b0 + 4, b0 + 10, b0 + 8), (b0 + 4, b0 + 8, b0 + 2), (b0 + 5, b0 + 3, b0 + 9), (b0 + 5, b0 + 9, b0 + 11)):
                F += [f_, (f_[0], f_[2], f_[1])]                   # the kerb faces: both sides
            km += float(s[j + 1] - s[j])
        if F:
            V, F = np.array(V, float), np.array(F, np.int64)
            p0, p1, p2 = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
            nz = np.cross(p1 - p0, p2 - p0)
            top = np.abs(nz[:, 2]) > 1e-9
            dn = top & (nz[:, 2] < 0)
            F[dn] = F[dn][:, [0, 2, 1]]
            B.g.add("det_asphalt", V, F, np.array(UV, float), "road")
    B.notes["side_paths_m"] = int(km)


def underpass_pins(S, mask, z, log=print):
    """the street under a road bridge (trackcfg "underpasses": bridge way, road way, depth m, reach m) sinks into a
    cutting: `depth` m lower where the deck crosses it, easing back over `reach` m either way. -> (mask, z) pins"""
    decks = S.get("decks") or ()
    if not decks:
        return mask, z
    ways = S["ways"]
    off = np.cumsum([0] + [len(w["P"]) for w in ways])
    zb = np.where(mask, z, np.concatenate([np.asarray(w["z"], float) for w in ways]))
    mask, z = mask.copy(), z.copy()
    for d in decks:
        if "ids" in d:                                     # (bridges_auto.pins)
            continue
        D = np.asarray(d["P"], float)
        mid = D[len(D) // 2] if len(D) > 2 else D.mean(0)
        depth, reach = float(d.get("depth", 5.5)), float(d.get("reach", 70.0))
        n = 0
        roads_ = set(int(r_) for r_ in (d.get("roads") or [d.get("road", -1)]))
        if d.get("auto"):                                  # every street the deck crosses (Herend: both carriageways
            for w in ways:                                 # of road 8 and its slip roads)
                Pw = np.asarray(w["P"], float)
                if w["id"] == d["id"] or len(Pw) < 2:
                    continue
                for j in range(len(D) - 1):
                    a0, a1 = D[j], D[j + 1]
                    b0, b1 = Pw[:-1], Pw[1:]
                    da, db = a1 - a0, b1 - b0
                    den = da[0] * db[:, 1] - da[1] * db[:, 0]
                    with np.errstate(divide="ignore", invalid="ignore"):
                        ta = ((b0[:, 0] - a0[0]) * db[:, 1] - (b0[:, 1] - a0[1]) * db[:, 0]) / den
                        tb = ((b0[:, 0] - a0[0]) * da[1] - (b0[:, 1] - a0[1]) * da[0]) / den
                    if ((ta >= 0) & (ta <= 1) & (tb >= 0) & (tb <= 1)).any():
                        roads_.add(int(w["id"]))
                        break
        if d.get("raise"):
            # the bridge's own road climbs over the road below on embankments (Herend: road 8 stays at grade, 73115
            # rises over it - the driver, v80): the streets that end at the deck are lifted towards it, the deck
            # stands `clearance` m over the ground of the road it crosses
            ends = (D[0], D[-1])
            appr = set()
            for w in ways:
                Pw = np.asarray(w["P"], float)
                if len(Pw) >= 2 and min(np.hypot(*(Pw[[0, -1]] - e_).T).min() for e_ in ends) < 10.0:
                    appr.add(int(w["id"]))
            under = roads_ - appr - {-1}
            zu = []
            for k, w in enumerate(ways):
                if w["id"] in under:
                    P = np.asarray(w["P"], float)
                    r = np.hypot(*(P - mid).T)
                    if (r < 25.0).any():
                        zu.append(np.median(zb[off[k]:off[k + 1]][r < 25.0]))
            if not zu:
                log("bridge %s: no road found under it, left as it is" % d["id"])
                d["z_under"] = None
                continue
            z_top = float(np.median(zu)) + float(d.get("clearance", 7.0))
            reach = float(d.get("reach", 160.0))
            n = 0
            for k, w in enumerate(ways):
                if w["id"] not in appr:
                    continue
                P = np.asarray(w["P"], float)
                r = np.hypot(*(P - mid).T)
                t = np.clip(1.0 - r / reach, 0.0, 1.0)
                wgt = t * t * (3 - 2 * t)
                sel = r < reach
                if not sel.any():
                    continue
                idx = off[k] + np.nonzero(sel)[0]
                mask[idx] = True
                z[idx] = zb[idx] * (1 - wgt[sel]) + z_top * wgt[sel]
                n += int(sel.sum())
            d["z_under"] = float(np.median(zu))
            log("bridge %s: its approaches %s lifted to %.1f m, %.1f m over the road(s) %s below (%d samples pinned)" % (
                d["id"], sorted(appr), z_top, float(d.get("clearance", 7.0)), sorted(under), n))
            continue
        for k, w in enumerate(ways):
            if w["id"] not in roads_:
                continue
            P = np.asarray(w["P"], float)
            r = np.hypot(*(P - mid).T)
            t = np.clip(1.0 - r / reach, 0.0, 1.0)
            bump = depth * t * t * (3 - 2 * t)
            sel = r < reach
            if not sel.any():
                continue
            idx = off[k] + np.nonzero(sel)[0]
            mask[idx] = True
            z[idx] = zb[idx] - bump[sel]
            n += int(sel.sum())
        d["z_under"] = None
        log("underpass: street(s) %s %.1f m lower under bridge %s (%d samples pinned)" % (sorted(roads_), depth, d["id"], n))
    return mask, z


def deck(B, S, near_loop):
    """the road bridges of trackcfg "underpasses": a concrete deck at the height of the street's two ends, parapets,
    abutment walls down to the street in the cutting"""
    import roadnet as NET
    for d in S.get("decks") or ():
        if "ids" in d:                                     # (bridges_auto.build)
            continue
        D = np.asarray(d["P"], float)
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(D, axis=0).T))]
        # extend 3 m at both ends so the deck sits on the approaches
        t0 = (D[0] - D[1]) / max(np.hypot(*(D[0] - D[1])), 1e-9)
        t1 = (D[-1] - D[-2]) / max(np.hypot(*(D[-1] - D[-2])), 1e-9)
        D = np.vstack([D[0] + t0 * 3.0, D, D[-1] + t1 * 3.0])
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(D, axis=0).T))]
        za = float(NET.height(B, S, (D[0] + t0 * 2.0)[None])[0])
        zc = float(NET.height(B, S, (D[-1] + t1 * 2.0)[None])[0])
        s = np.linspace(0, L[-1], max(4, int(L[-1] / 1.0)))
        C = np.c_[np.interp(s, L, D[:, 0]), np.interp(s, L, D[:, 1])]
        zs = za + (zc - za) * s / L[-1]
        T = np.gradient(C, axis=0)
        T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
        N = np.c_[-T[:, 1], T[:, 0]]
        hw = float(d.get("w", 4.5)) / 2 + 0.6
        V, F, UV = [], [], []
        for j in range(len(C) - 1):
            b0 = len(V)
            for jj in (j, j + 1):
                for sg in (1, -1):
                    p = C[jj] + N[jj] * sg * hw
                    V.append((p[0], p[1], zs[jj] - 0.01))
                    UV.append((sg * hw / 3.0, s[jj] / 3.0))
            F += [(b0, b0 + 1, b0 + 3), (b0, b0 + 3, b0 + 2)]
        V, F = np.array(V), np.array(F, np.int64)
        nz = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])[:, 2]
        F[nz < 0] = F[nz < 0][:, [0, 2, 1]]
        B.g.add("det_asphalt", V, F, np.array(UV), "road")
        # slab sides and underside, parapets
        for sg in (1, -1):
            for j in range(len(C) - 1):
                a, b = C[j] + N[j] * sg * hw, C[j + 1] + N[j + 1] * sg * hw
                B.g.quad("det_concrete", (a[0], a[1], zs[j] - 0.9), (b[0], b[1], zs[j + 1] - 0.9),
                         (b[0], b[1], zs[j + 1] + 0.05), (a[0], a[1], zs[j] + 0.05), double=True, group="phys")
                ai, bi = C[j] + N[j] * sg * (hw - 0.25), C[j + 1] + N[j + 1] * sg * (hw - 0.25)
                B.g.quad("det_concrete", (ai[0], ai[1], zs[j]), (bi[0], bi[1], zs[j + 1]),
                         (bi[0], bi[1], zs[j + 1] + 1.0), (ai[0], ai[1], zs[j] + 1.0), double=True, group="phys")
            for j in range(0, len(C), 2):
                p = C[j] + N[j] * sg * (hw - 0.12)
                B.g.tube("det_metal", [(p[0], p[1], zs[j] + 1.0), (p[0], p[1], zs[j] + 1.15)], 0.05, sides=4)
            p0, p1 = C[0] + N[0] * sg * (hw - 0.12), C[-1] + N[-1] * sg * (hw - 0.12)
            B.g.tube("det_metal", [(C[j][0] + N[j][0] * sg * (hw - 0.12), C[j][1] + N[j][1] * sg * (hw - 0.12), zs[j] + 1.15)
                                   for j in range(len(C))], 0.04, sides=4)
        for j in range(len(C) - 1):                          # underside
            a1, b1 = C[j] + N[j] * hw, C[j + 1] + N[j + 1] * hw
            a2, b2 = C[j] - N[j] * hw, C[j + 1] - N[j + 1] * hw
            B.g.quad("det_concrete", (a1[0], a1[1], zs[j] - 0.9), (a2[0], a2[1], zs[j] - 0.9),
                     (b2[0], b2[1], zs[j + 1] - 0.9), (b1[0], b1[1], zs[j + 1] - 0.9), double=True)
        # abutments: walls across the street's cutting under both deck ends, down to the ground
        for j in (2, len(C) - 3):
            for sg in (1, -1):
                pass
            a, b = C[j] + N[j] * hw, C[j] - N[j] * hw
            zg = min(B.ground(float(a[0]), float(a[1])), B.ground(float(b[0]), float(b[1])), zs[j] - 6.0)
            B.g.box("det_concrete", ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, zg - 0.5), (1.0, 2 * hw, zs[j] - 0.9 - zg + 0.5),
                    yaw=float(np.arctan2(T[j][1], T[j][0])), group="phys")
        B.notes["road_bridges"] = B.notes.get("road_bridges", 0) + 1


def _lanes(t):
    try:
        return max(0, int(float(str(t.get("lanes", "")).split(";")[0])))
    except (TypeError, ValueError):
        return 0


def _int(v):
    try:
        return max(0, int(float(str(v).split(";")[0])))
    except (TypeError, ValueError):
        return 0


def _split_at(w):
    """v102: where the line between the two directions lies on a two-way carriageway, -1 (right edge) .. +1 (left edge)"""
    n_ = int(w.get("lanes") or 0)
    f_, b_ = int(w.get("lanes_f") or 0), int(w.get("lanes_b") or 0)
    if n_ < 3:
        return 0.0
    if f_ and not b_:
        b_ = n_ - f_
    if b_ and not f_:
        f_ = n_ - b_
    if not f_ or not b_ or f_ + b_ != n_:
        return 0.0 if n_ % 2 == 0 else 1.0 / 3.0
    return -1.0 + 2.0 * f_ / n_


def _width(t, cls):
    w = CLASS[cls][0]
    try:
        w = float(str(t.get("width", "")).replace(",", ".").split()[0])
    except (ValueError, IndexError):
        n_ = _lanes(t)
        if n_:
            # 3.5 m lanes on the main roads (road 8's 2x2 / 2+1 sections, Herend), 3.0 m elsewhere (the driver, v79:
            # "everything is two lanes")
            w = max(w, n_ * (3.5 if cls in ("primary", "trunk", "primary_link", "trunk_link") else 3.1) + 0.4)
    if t.get("oneway") == "yes" and "lanes" not in t:
        w = min(w, 4.5)
    return float(np.clip(w, 3.0, 15.0))


PHOTO_LIDAR = 0.6               # m: how far the photos may move a street from the LiDAR terrain model
PHOTO_SPREAD = 45.0            # m over which a photo-measured error of the elevation data reaches to other streets
SMOOTH_IT, SMOOTH_MAX = 8, 0.9      # street centre lines: smoothing passes, largest shift (m)


RING_GAP = 2.0                  # grass between a roundabout's outer edge and a cycle path that runs round it (m)


def _paths_round_rings(ways, elements, to_local, log=print):
    """a cycle path mapped right along a roundabout is moved out behind a strip of grass (it lay on the ring's edge and melted
    into it: a straight side instead of the round one). Its ends (crossings, other paths) stay where they are"""
    import town_extras as TE_
    n_ = 0
    for rb in TE_.find_roundabouts(elements, to_local, lambda a_, b_: (0, 0.0)):
        if rb["odd"]:
            continue
        R = rb["R"]
        r_out = R + (3.5 if R >= 10.0 else 3.0)                # (roundabouts.registry's ring width)
        for w in ways:
            P = w["P"]
            if w["cls"] != "cycleway" or len(P) < 4:
                continue
            D = P - rb["c"]
            d = np.hypot(D[:, 0], D[:, 1])
            lim = r_out + RING_GAP + w["w"] / 2
            if d.min() > lim or d.min() < R or (d < lim).sum() < 3:
                continue
            s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
            t = np.clip(np.minimum(s, s[-1] - s) / 6.0, 0.0, 1.0)
            k = 1.5                                            # smooth maximum of the path's own distance and the limit
            dn = k * np.logaddexp(d / k, lim / k)
            dn = np.where(d > lim + 4 * k, d, dn)
            w["P"] = rb["c"] + D * ((d + (dn - d) * t * t * (3 - 2 * t)) / d)[:, None]
            n_ += 1
    if n_:
        log("cycle paths moved out round a roundabout: %d" % n_)


def _odd_rings(ways, elements, to_local, log=print):
    """rings that are no circle in reality keep their own line, eased into a curve, at a ring's full width"""
    import town_extras as TE_
    for rb in TE_.find_roundabouts(elements, to_local, lambda a_, b_: (0, 0.0)):
        if not rb["odd"]:
            continue
        for w in ways:
            P = w["P"]
            if not w.get("ring") or len(P) < 4 or \
                    np.hypot(P[:, None, 0] - rb["pts"][None, :, 0], P[:, None, 1] - rb["pts"][None, :, 1]).min(1).max() > 8.0:
                continue
            w["w"] = max(w["w"], 6.0)
            s_ = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
            q_ = np.linspace(0.0, s_[-1], max(5, int(round(s_[-1] / 2.0)) + 1))
            P = np.c_[np.interp(q_, s_, P[:, 0]), np.interp(q_, s_, P[:, 1])]
            closed = np.hypot(*(P[0] - P[-1])) < 0.5
            for sgn in [0.6, -0.62] * 25:                     # (there and back: rounds the corners, does not shrink the ring)
                if closed:
                    K = P[:-1]
                    K = K + sgn * (0.5 * (np.roll(K, 1, 0) + np.roll(K, -1, 0)) - K)
                    P = np.vstack([K, K[:1]])
                else:
                    P[1:-1] = P[1:-1] + sgn * (0.5 * (P[:-2] + P[2:]) - P[1:-1])
            w["P"] = P
            log("odd ring at (%.0f, %.0f): way %d on its own line, %.1f m wide" % (rb["c"][0], rb["c"][1], w["id"], w["w"]))


def _smooth_lines(ways):
    """OSM streets are polylines with a corner at every node; drawn as they are, kerbs turn in angles. Every centre
    line is eased into a curve (8 passes over the 3 m samples, ~10-15 m long, shifted at most 0.9 m), through the
    points where OSM splits a street in two as well. Free ends (junctions, dead ends) stay where they are, and so
    do roundabout rings."""
    P0 = [w["P"].copy() for w in ways]
    ends = {}
    for n, w in enumerate(ways):
        if len(w["P"]) >= 3 and not w.get("ring") and not _closed(w["P"]):
            for e in (0, 1):
                p = w["P"][0 if e == 0 else -1]
                ends.setdefault((round(float(p[0]), 1), round(float(p[1]), 1)), []).append((n, e))
    joint = []                                         # (way, end, way, end): one street split in two, nothing else
    for v in ends.values():
        if len(v) != 2 or v[0][0] == v[1][0]:
            continue
        (a, ea), (b, eb) = v
        Pa, Pb = ways[a]["P"], ways[b]["P"]
        da = (Pa[1] - Pa[0]) if ea == 0 else (Pa[-2] - Pa[-1])
        db = (Pb[1] - Pb[0]) if eb == 0 else (Pb[-2] - Pb[-1])
        if float(da @ db) < -0.5 * float(np.linalg.norm(da) * np.linalg.norm(db)):
            joint.append((a, ea, b, eb))
    for _ in range(SMOOTH_IT):
        new = []
        for w in ways:
            P = w["P"]
            if len(P) < 3 or w.get("ring"):
                new.append(P)
                continue
            Q = P.copy()
            Q[1:-1] = 0.5 * P[1:-1] + 0.25 * (P[:-2] + P[2:])
            new.append(Q)
        for a, ea, b, eb in joint:
            Pa, Pb = ways[a]["P"], ways[b]["P"]
            q = 0.5 * Pa[0 if ea == 0 else -1] + 0.25 * (Pa[1 if ea == 0 else -2] + Pb[1 if eb == 0 else -2])
            new[a][0 if ea == 0 else -1] = q
            new[b][0 if eb == 0 else -1] = q
        for w, Q, p0 in zip(ways, new, P0):
            d = Q - p0
            L = np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-9)
            w["P"] = p0 + d * np.minimum(1.0, SMOOTH_MAX / L)[:, None]


def prepare(elements, to_local, near_loop, hw, reach, log=print, roundabouts=(), inside=None):
    """near_loop(P (n, 2)) -> (index, distance) to the loop centre line. reach: streets end this far from the loop
    (inside the terrain), unless inside(P) (the open-world town areas) says the point is in the terrain anyway.
    Returns dict(ways=[dict(P, w, prio, id, cls)], samples...)"""
    ways = []
    n_m = 0.0
    seen = set()
    import trackcfg as TC_
    forest = set(TC_.T.get("forest_roads") or ())
    way_w_ = {int(k): float(v) for k, v in (TC_.T.get("way_widths") or {}).items()}
    gravel_ids_ = set(TC_.T.get("gravel_ways") or ())
    displace, aw = _aerial_fix(elements, to_local, log=log)
    # road bridges over another street (trackcfg "underpasses"): the deck is built on its own (deck()), the street
    # under it runs in a cutting (underpass_pins())
    decks_ = {int(u["bridge"]): dict(u) for u in (TC_.T.get("underpasses") or ())}
    deck_ways = []
    import bridges_auto as BA_
    auto_ = BA_.specs(elements, log=log) if TC_.T.get("auto_bridges", True) else {}
    auto_ = {k: v for k, v in auto_.items() if k not in decks_}
    touge_ids = set((TC_.T.get("touge") or {}).get("ways") or ())
    n_fix, mv = 0, []
    n_pt = 0
    for e in elements:
        t = e.get("tags", {})
        cls = t.get("highway")
        if e["type"] == "way" and (cls == "cycleway" or (cls == "path" and t.get("bicycle") == "designated")):
            cls = "cycleway"
        if cls == "track" and e["id"] in forest:
            cls = "unclassified"                       # an asphalt forestry road of the map's own (trackcfg forest_roads)
        elif cls == "track" and t.get("surface") in PAVED and t.get("access") not in ("no",) and \
                e["type"] == "way" and TC_.T.get("paved_tracks", True):
            # v98: OSM calls many paved works and farm roads "track" (155338924 behind the Poppe + Potthoff works): they
            # were dropped with the mud tracks
            cls = "service"
            n_pt += 1
        if e["type"] != "way" or (cls not in CLASS and cls != "cycleway"):
            continue
        ring = t.get("junction") in ("roundabout", "circular")
        if e["id"] in seen:
            continue
        seen.add(e["id"])
        if e["id"] in decks_ and e["type"] == "way":
            g_ = [p for p in (e.get("geometry") or []) if p]
            if len(g_) >= 2:
                Xd_, Yd_ = to_local(np.array([p["lon"] for p in g_]), np.array([p["lat"] for p in g_]))
                import mainroads as MR_
                if displace is not None and MR_.on():          # v103: the deck moves with the road it carries (it stood beside its line)
                    Pd_ = np.c_[Xd_, Yd_]
                    fd_ = np.clip((np.asarray(near_loop(Pd_)[1], float) - hw - 6.0) / 20.0, 0.0, 1.0)
                    Pd_ = Pd_ + displace(Pd_) * (fd_ * fd_ * (3 - 2 * fd_))[:, None]
                    Xd_, Yd_ = Pd_[:, 0], Pd_[:, 1]
                deck_ways.append(dict(P=np.c_[Xd_, Yd_], id=int(e["id"]), w=_width(t, cls) if cls in CLASS else 4.5,
                                      **decks_[e["id"]]))
            continue
        if cls == "service" and t.get("service") in SERVICE_NO:
            continue
        if t.get("area") == "yes" or t.get("tunnel") == "yes":
            continue
        g = [p for p in (e.get("geometry") or []) if p]
        if len(g) < 2:
            continue
        X, Y = to_local(np.array([p["lon"] for p in g]), np.array([p["lat"] for p in g]))
        P, _ = _resample(np.c_[X, Y])
        if len(P) < 2:
            continue
        w, prio = (CYCLE_W, 0) if cls == "cycleway" else (_width(t, cls), CLASS[cls][1])
        if displace is not None and e["id"] not in touge_ids and not t.get("bakony:fuel"):
            # onto the asphalt of the aerial photo; the loop road keeps its own line, so the shift fades out near it
            _, dl0 = near_loop(P)
            fade = np.clip((np.asarray(dl0, float) - hw - 6.0) / 20.0, 0.0, 1.0)
            dP = displace(P) * (fade * fade * (3 - 2 * fade))[:, None]
            P = P + dP
            mv.append(float(np.abs(dP).max()))
        if e["id"] in aw and cls != "cycleway" and not t.get("width"):
            w0 = w
            w = float(np.clip(aw[e["id"]], max(3.0, 0.7 * w0), min(9.0, 1.4 * w0)))
            n_fix += 1
        if e["id"] in forest and e["id"] not in aw and not t.get("width") and e["id"] not in touge_ids:
            w = min(w, 3.6)                           # a forestry road outside the touge: 3-3.5 m, unmarked (survey v83)
        if e["id"] in way_w_:                         # the map's own widths (trackcfg way_widths: narrow tracks)
            w = float(way_w_[e["id"]])
        if cls != "cycleway":
            w = float(w) * float(TC_.T.get("width_scale", 1.0))     # wider roads (the driver, v84)
        if ring:
            # a roundabout's circulatory carriageway: one wide lane, and it has priority over every arm
            w, prio = RING_W * float(TC_.T.get("width_scale", 1.0)), RING_PRIO
        _, d = near_loop(P)
        on_loop = d < hw * 0.8                         # this piece IS the loop road
        if int(e["id"]) in auto_ and on_loop.any() and on_loop.mean() < 0.5:
            # v101: a bridge OVER the loop road (road 8 over 8313 past Marko, Veszprem's loop): the samples above the loop
            # are not the loop - the way stays whole and becomes its deck (it was cut there: no deck, a level crossing)
            on_loop = np.zeros(len(P), bool)
        far = d > reach
        if inside is not None:
            far &= ~inside(P)
        bad = on_loop | far
        k = 0
        while k < len(P):                              # runs of usable samples
            if bad[k]:
                k += 1
                continue
            j = k
            while j + 1 < len(P) and not bad[j + 1]:
                j += 1
            # keep one sample into the loop road at either end so the street reaches its edge
            a, b = max(0, k - 1), min(len(P) - 1, j + 1)
            if b - a >= 1:
                Q = P[a:b + 1]
                if not (on_loop[a:b + 1].all()):
                    gravel_ = t.get("surface") in ("gravel", "fine_gravel", "compacted", "ground", "dirt", "unpaved") or \
                        (t.get("highway") == "track" and t.get("surface") not in PAVED and
                         t.get("tracktype") in ("grade2", "grade3", "grade4", "grade5")) or e["id"] in gravel_ids_
                    ways.append(dict(P=Q, w=w, prio=prio, id=int(e["id"]), cls=cls, ring=ring, gravel=bool(gravel_),
                                     forest=bool(e["id"] in forest and e["id"] not in touge_ids),
                                     lanes=_lanes(t) if cls in MARKED else 0, lanes_f=_int(t.get("lanes:forward")), lanes_b=_int(t.get("lanes:backward")), vmax=_int(t.get("maxspeed")),
                                     oneway=t.get("oneway") == "yes" or ring, name=t.get("name", ""),
                                     service=t.get("service", "") if cls == "service" else "",
                                     bridge=t.get("bridge") not in (None, "no"),
                                     ref=str(t.get("ref", "")), ovt=str(t.get("overtaking", "")),
                                     paint=str(t.get("lane_markings", "")), smooth=str(t.get("smoothness", "")), lanes_t=_int(t.get("lanes")),      # v103: paint_plan.py
                                     deck=auto_.get(int(e["id"])) if len(Q) >= len(P) - 1 else None))
                    n_m += float(np.hypot(*np.diff(Q, axis=0).T).sum())
            k = j + 1
    if displace is not None or aw:
        log("open streets: aerial photo fix applied - %d ways with measured widths, centre lines moved up to %.1f m "
            "(median %.1f m)" % (n_fix, max(mv) if mv else 0.0, float(np.median(mv)) if mv else 0.0))
    # cycle paths right beside a carriageway are paths of their own behind a kerb (7309 at the alumina works: the
    # cycle path made one 10.5 m sheet of asphalt with the 7 m road): out of the network, built by side_paths()
    ways, side = _split_side_paths(ways, near_loop, hw)
    if side:
        log("open streets: %d cycle paths beside a carriageway (%.1f km) kept off the road surface" % (
            len(side), sum(float(np.hypot(*np.diff(s["P"], axis=0).T).sum()) for s in side) / 1000))
    _odd_rings(ways, elements, to_local, log)
    _paths_round_rings(ways, elements, to_local, log)
    _smooth_lines(ways)
    import dual as DU_
    import mainroads as MR_
    MR_.sections(ways, log=log)                        # v102: one cross-section along a main road
    lanes0_ = {w["id"]: int(w.get("lanes") or 0) for w in ways}
    DU_.apply(ways, log=log)                           # dual carriageways: both sides on one smooth axis
    ways += MR_.extra_lanes(ways, lanes0_, log=log)
    ways, da_ = BA_.split(ways, log=log)               # bridges over roads / rails: decks of their own
    deck_ways += da_
    log("bridges: %d decks from OSM (%s)" % (len(da_), ", ".join("%s over %s" % ("+".join(map(str, d_["ids"])), "/".join(d_["over"])) for d_ in da_)))
    # sample table for distance queries
    xs, ys, hws, prio, wid = [], [], [], [], []
    for n, w in enumerate(ways):
        xs.append(w["P"][:, 0]); ys.append(w["P"][:, 1])
        hws.append(np.full(len(w["P"]), w["w"] / 2)); prio.append(np.full(len(w["P"]), w["prio"]))
        wid.append(np.full(len(w["P"]), n))
    # rb: areas no street may be drawn into. Roundabout rings are streets themselves now, so nothing is blocked;
    # rb_all keeps the loop's roundabouts for their levelled planes (heights).
    S = dict(ways=ways, rb=[], rb_all=[(np.asarray(r["c"]), float(r["R"])) for r in roundabouts], side_paths=side,
             decks=deck_ways)
    if ways:
        S.update(sx=np.concatenate(xs), sy=np.concatenate(ys), shw=np.concatenate(hws),
                 sprio=np.concatenate(prio), swid=np.concatenate(wid))
    log("open streets: %d pieces, %.1f km of drivable town streets (%d paved tracks)" % (len(ways), n_m / 1000, n_pt))
    return S


class Index:
    """grid hash over the street samples: nearest street sample / distance to the nearest street edge"""

    def __init__(self, S, cell=25.0):
        self.S = S
        self.cell = cell
        self.g = {}
        if "sx" in S:
            for k, (a, b) in enumerate(zip(S["sx"], S["sy"])):
                self.g.setdefault((int(a // cell), int(b // cell)), []).append(k)

    def query(self, px, py, rad=1):
        cx, cy = int(px // self.cell), int(py // self.cell)
        ks = [k for dx in range(-rad, rad + 1) for dy in range(-rad, rad + 1) for k in self.g.get((cx + dx, cy + dy), ())]
        if not ks:
            return None, 1e9
        ks = np.array(ks)
        d = np.hypot(self.S["sx"][ks] - px, self.S["sy"][ks] - py)
        j = int(np.argmin(d))
        return int(ks[j]), float(d[j])

    def edge_dist(self, px, py):
        """distance from (px, py) to the nearest street EDGE (negative = on the street)"""
        k, d = self.query(px, py)
        if k is None:
            return 1e9
        return d - float(self.S["shw"][k])

    def dist_many(self, P, rad=1):
        return np.array([self.query(float(a), float(b), rad)[1] for a, b in P])


def zline(S, zfun, sigma_m=8.0):
    """street centre heights: the terrain (DEM blended to the loop road) along each street, smoothed along it"""
    for w in S["ways"]:
        z = zfun(w["P"])
        if len(z) > 3:
            k = max(1, int(round(sigma_m / STEP)))
            ker = np.exp(-0.5 * (np.arange(-3 * k, 3 * k + 1) / k) ** 2)
            ker /= ker.sum()
            zp = np.r_[np.full(3 * k, z[0]), z, np.full(3 * k, z[-1])]
            z = np.convolve(zp, ker, mode="valid")
        w["z"] = z
    if S["ways"]:
        S["sz"] = np.concatenate([w["z"] for w in S["ways"]])


def level_paths(S, near_loop, z_loop, hw, log=print):
    """a cycle path beside the main road keeps to that road's height (v99, road 82: it climbed two humps of 2 m with bare
    sides, 7 m from the carriageway): within 18 m of the edge at most 0.15 m + 8 % of the gap above / below it"""
    k0 = n = 0
    ker = np.hanning(15)[1:-1]
    ker /= ker.sum()
    for w in S["ways"]:
        m = len(w["P"])
        if w["cls"] == "cycleway" and not w.get("bridge") and m > 3:
            i, d = near_loop(w["P"])
            gap = np.maximum(0.0, np.asarray(d, float) - hw - w["w"] / 2)
            zl, z = np.asarray(z_loop, float)[i], np.array(w["z"], float)
            room = np.where(gap < 18.0, 0.15 + 0.08 * gap, 1e9)
            q = np.clip(z, zl - room, zl + room)
            if np.abs(q - z).max() > 0.05:
                c = np.r_[np.full(6, (q - z)[0]), q - z, np.full(6, (q - z)[-1])]       # the correction eased in over ~20 m
                z2 = z + np.convolve(c, ker, mode="valid")
                n += int((np.abs(z2 - z) > 0.05).sum())
                w["z"] = z2
                S["sz"][k0:k0 + m] = z2
        k0 += m
    log("cycle paths: %d samples brought to the height of the main road beside them" % n)


def solve_heights(S, zfun, near_loop, hw_loop, lam=400.0, log=print, planes=(), obs=None, w_obs=4.0, pins=None):
    """street heights for the whole network at once, smooth enough to drive.

    The 30 m radar elevation data under a town is lumpy (roofs, garden trees, interpolation kinks), and smoothing
    each street on its own leaves steps where streets meet. Here every street sample gets one height from a single
    least-squares fit:
      - close to the elevation data (robust: points the data puts ABOVE the fit - roofs, tree crowns - count little),
      - small second differences along every street (lam; ~80 m and shorter undulations are removed),
      - equal heights where streets meet or overlap (a junction is one surface),
      - pinned to the loop road where a street joins it.
    Solved with Jacobi-preconditioned conjugate gradients (no scipy in Blender's Python)."""
    ways = S["ways"]
    if not ways:
        return
    off = np.cumsum([0] + [len(w["P"]) for w in ways])
    n = int(off[-1])
    P = np.vstack([w["P"] for w in ways])
    d = np.asarray(zfun(P), float)
    _, dl = near_loop(P)
    import os as _os
    if _os.environ.get("STREET_DUMP"):                 # solver inputs for offline testing (then the build stops)
        import pickle
        with open(_os.environ["STREET_DUMP"], "wb") as f_:
            pickle.dump(dict(ways=[{k: w.get(k) for k in ("P", "w", "prio", "id", "cls", "ring", "oneway", "name",
                                                          "bridge")} for w in ways],
                             d=d.copy(), dl=np.asarray(dl, float), hw_loop=hw_loop, lam=lam, planes=list(planes),
                             obs=obs, w_obs=w_obs), f_)
        raise SystemExit("street solver inputs dumped")
    anchor = dl < hw_loop + 1.0
    # car parks are one smooth surface (roadnet.fit_lots): their aisles lie on it
    if pins is not None:
        d[pins[0]] = pins[1][pins[0]]
        anchor |= pins[0]
    # roundabouts on the loop are levelled planes: the street arms meet the ring at that height
    for (c, R, a, b, z0) in planes:
        on = np.hypot(P[:, 0] - c[0], P[:, 1] - c[1]) < R + 4.0
        d[on] = a * (P[on, 0] - c[0]) + b * (P[on, 1] - c[1]) + z0
        anchor |= on
    # measured heights along the streets (Mapillary photo GPS altitudes, put on a datum by mly_alt.py): each photo
    # counts for its nearest street sample (within 6 m / inside the carriageway + 2 m)
    o_sum, o_n = np.zeros(n), np.zeros(n)
    if obs is not None and len(obs[0]):
        idx0 = Index(S, cell=12.0)
        for (px, py), zo in zip(obs[0], obs[1]):
            k, dd = idx0.query(float(px), float(py))
            if k is not None and dd < min(6.0, S["shw"][k] + 2.0) and \
                    ways[int(S["swid"][k])]["cls"] not in ("service", "living_street", "pedestrian", "cycleway"):
                # (car parks, yards and alleys: photos taken on foot / on another level made bumps there)
                o_sum[k] += zo
                o_n[k] += 1
    # one stray photo is not a measurement: keep a sample's photos only if another sample within +-8 (24 m) along the
    # same street has photos too (a drive past, not one photo from a side yard)
    keep_o = np.zeros(n, bool)
    for k, w in enumerate(ways):
        h = (o_n[off[k]:off[k + 1]] > 0).astype(float)
        if h.sum() >= 2:
            keep_o[off[k]:off[k + 1]] = (np.convolve(h, np.ones(17))[8:8 + len(h)] >= 2) & (h > 0)
    o_sum = np.where(keep_o, o_sum, 0.0)
    o_n = np.where(keep_o, o_n, 0.0)
    has_o = o_n > 0
    o_mean = np.where(has_o, o_sum / np.maximum(o_n, 1), 0.0)
    w_o = np.where(has_o, w_obs * np.sqrt(o_n), 0.0)
    # v98: on a LiDAR terrain model (trackcfg "dem_lidar") the ground is good to some decimetres, the photos' phone GPS
    # heights are not: they pulled whole streets 4-10 m off it and spread that to the streets next door (a correction
    # meant for the radar data). They may now only shape the street within PHOTO_LIDAR m of the model.
    import trackcfg as TCo_
    lidar_ = bool(TCo_.T.get("dem_lidar"))
    if lidar_ and has_o.any():
        off_ = np.abs(o_mean - d)[has_o]
        log("street heights: photo heights held within %.1f m of the LiDAR model (%d of %d samples were further off, at most %.1f m)" % (
            PHOTO_LIDAR, int((off_ > PHOTO_LIDAR).sum()), int(has_o.sum()), float(off_.max())))
        o_mean = np.where(has_o, d + np.clip(o_mean - d, -PHOTO_LIDAR, PHOTO_LIDAR), o_mean)
    # the error of the elevation data is the same for the streets next door (the 30 m radar data counts a housing
    # estate's blocks and tree crowns as ground): where photos measure it, streets without photos nearby are corrected
    # by it too, fading out over ~PHOTO_SPREAD m. Before, they stood 3-5 m over the measured ones (Jubileumi park: a
    # car park between them sloped 20 %)
    if has_o.any() and PHOTO_SPREAD > 0.0 and not lidar_:
        jo = np.nonzero(has_o)[0]
        bo = np.clip(o_mean[jo] - d[jo], -8.0, 8.0)
        wj = np.minimum(np.sqrt(o_n[jo]), 2.0)
        Pj = P[jo]
        key_ = np.floor(Pj / (3 * PHOTO_SPREAD)).astype(int)
        cells_ = {}
        for q_, (a_, b_) in enumerate(key_):
            cells_.setdefault((a_, b_), []).append(q_)
        kn_ = np.floor(P / (3 * PHOTO_SPREAD)).astype(int)
        corr = np.zeros(n)
        u_, inv_ = np.unique(kn_, axis=0, return_inverse=True)
        inv_ = inv_.ravel()
        for ui, (a_, b_) in enumerate(u_):
            js_ = [q_ for dx in (-1, 0, 1) for dy in (-1, 0, 1) for q_ in cells_.get((a_ + dx, b_ + dy), ())]
            if not js_:
                continue
            js_ = np.array(js_)
            sel_ = np.nonzero(inv_ == ui)[0]
            for c0 in range(0, len(sel_), 2000):
                kk = sel_[c0:c0 + 2000]
                r2 = ((P[kk, None, 0] - Pj[None, js_, 0]) ** 2 + (P[kk, None, 1] - Pj[None, js_, 1]) ** 2) / PHOTO_SPREAD ** 2
                wr = np.exp(-r2) * wj[js_][None]
                corr[kk] = (wr * bo[js_][None]).sum(1) / (wr.sum(1) + 0.7)
        # (beside the loop road the ground is already put on its measured profile)
        corr = np.where(anchor, 0.0, corr) * np.clip((np.asarray(dl, float) - hw_loop) / 25.0, 0.0, 1.0)
        d = d + corr
        log("street heights: elevation data corrected by the photos next door at %d samples (RMS %.2f m)" % (
            int((np.abs(corr) > 0.1).sum()), float(np.sqrt(np.mean(corr[np.abs(corr) > 0.1] ** 2))) if (np.abs(corr) > 0.1).any() else 0.0))
    # where photos measure the street (within +-15 m along it), the elevation data counts little
    near_o = np.zeros(n, bool)
    for k, w in enumerate(ways):
        h = has_o[off[k]:off[k + 1]].astype(float)
        if h.any():
            near_o[off[k]:off[k + 1]] = np.convolve(h, np.ones(11))[5:5 + len(h)] > 0
    wd_base = np.where(near_o, 0.08, 1.0)
    # bridges span the valley: the elevation data under them is the stream bed, not the deck
    for k, w in enumerate(ways):
        if w.get("bridge"):
            wd_base[off[k]:off[k + 1]] = 0.05
    # second differences along each street. Main roads are engineered smooth (long vertical curves): they are much
    # stiffer than residential streets, so noisy photo GPS heights and elevation-data lumps set their level over
    # 100+ m, never 30-60 m humps ("the climb is steady, not bumpy")
    i0, i1, i2, lw = [], [], [], []
    for k, w in enumerate(ways):
        m = len(w["P"])
        if m >= 3:
            a = np.arange(off[k], off[k] + m - 2)
            i0.append(a); i1.append(a + 1); i2.append(a + 2)
            mult = 6.0 if w.get("touge") else 8.0 if (w["cls"] in MARKED or w.get("ring")) else 3.0 if w["cls"] in ("unclassified", "residential") else 1.0
            if w.get("bridge"):
                mult *= 4.0
            lw.append(np.full(m - 2, lam * mult))
    i0 = np.concatenate(i0) if i0 else np.zeros(0, int)
    i1 = np.concatenate(i1) if i1 else np.zeros(0, int)
    i2 = np.concatenate(i2) if i2 else np.zeros(0, int)
    lw = np.concatenate(lw) if lw else np.zeros(0)
    # ties: every sample lying on (or within FADE m of) a dominating street's carriageway - higher class, or the
    # street running through where this one ends, as in surface_z - follows that street's surface: its height at the
    # projection (flat across), full weight on the carriageway, fading out over FADE m beyond its edge. So a side
    # street is flat where it crosses into the junction and its own smoothness spreads the change of grade over its
    # approach (a short blend in the mesh alone put 1-3 g kinks into steep side streets). One-way: the through
    # street keeps its own profile. A street meeting itself (a loop round a block, a hairpin) ties both ways.
    tables(S)
    G = _grid(S)
    q_all = np.c_[S["sx"], S["sy"]]
    ti, tk, tt, tw, tn, tx_ = [], [], [], [], [], []
    swid, shw, spr, ss, sL = S["swid"], S["shw"], S["sprio"], S["ss"], S["sL"]
    st0, st1 = S["st0"], S["st1"]
    own_term = (st0 & (ss < END_E)) | (st1 & (ss > sL - END_E))
    own_key = ((~own_term) * 16.0 + spr) * 1e6 + S["schain"]   # the street running through first, then class
    # ways that run on as each other (OSM split points) are joined symmetrically below, never by the one-way ties
    # (a one-way tie plus the smoothness across the joint fed back on itself and blew short bridge pieces up)
    nW = len(ways)
    partner = np.array(sorted({int(a) * nW + int(b) for a, _, b, _ in S.get("cont", ())} |
                              {int(b) * nW + int(a) for a, _, b, _ in S.get("cont", ())}), np.int64)
    si, sk, st_, sw = [], [], [], []
    for c0 in range(0, n, 50000):
        q = q_all[c0:c0 + 50000]
        qi, gi = _pairs(G, q)
        if not len(qi):
            continue
        k = G["seg"][gi]
        ax, ay = S["sx"][k], S["sy"][k]
        abx, aby = S["sx"][k + 1] - ax, S["sy"][k + 1] - ay
        L2 = np.maximum(abx * abx + aby * aby, 1e-9)
        tr = ((q[qi, 0] - ax) * abx + (q[qi, 1] - ay) * aby) / L2
        tc = np.clip(tr, 0.0, 1.0)
        dd = np.hypot(ax + tc * abx - q[qi, 0], ay + tc * aby - q[qi, 1])
        bey = (G["f"][gi] & (tr < -0.02)) | (G["l"][gi] & (tr > 1.02))
        gi_ = qi + c0
        same = swid[k] == swid[gi_]
        ok = (dd < shw[k] + FADE) & ~bey
        ok &= ~same | ((np.abs(k - gi_) > 5) & (np.abs(k + 1 - gi_) > 5) & (dd < np.maximum(2.0, shw[k] + 0.5)))
        sp = ss[k] + tc * np.sqrt(L2)
        o_term = (st0[k] & (sp < END_E)) | (st1[k] & (sp > sL[k] - END_E))
        o_key = ((~o_term) * 16.0 + spr[k]) * 1e6 + S["schain"][k]
        # two ways lying side by side over each other (a street mapped twice, a parking lane drawn as its own way):
        # one surface - tied both ways, whichever ranks higher
        par = ~same & (np.abs(S["stx"][gi_] * abx + S["sty"][gi_] * aby) / np.sqrt(L2) > 0.85) & (dd < shw[gi_] + shw[k])
        ok &= same | par | (o_key > own_key[gi_])
        if len(partner):
            ok &= ~np.isin(swid[gi_].astype(np.int64) * nW + swid[k], partner)
        if not ok.any():
            continue
        nlat = ((q[qi, 0] - ax) * -aby + (q[qi, 1] - ay) * abx) / np.sqrt(L2)     # left of the other street's axis
        cross = ~own_term[gi_] & ~o_term                   # two streets running through each other
        qi2, k2, tc2, dd2, hw2, sm2 = gi_[ok], k[ok], tc[ok], dd[ok], shw[k][ok], same[ok]
        nl2, cr2, pa2 = nlat[ok], cross[ok], par[ok]
        w2 = swid[k2]
        o = np.lexsort((dd2, w2, qi2))                     # per sample, the nearest segment of each other street
        qi2, k2, tc2, dd2, hw2, w2, sm2, nl2, cr2, pa2 = (a[o] for a in (qi2, k2, tc2, dd2, hw2, w2, sm2, nl2, cr2, pa2))
        u = np.r_[True, (qi2[1:] != qi2[:-1]) | (w2[1:] != w2[:-1])]
        e = np.clip((dd2[u] - hw2[u]) / FADE, 0.0, 1.0)
        wt = 1.0 - e * e * (3.0 - 2.0 * e)
        lag = ~sm2[u] & ~pa2[u]
        ti.append(qi2[u][lag]); tk.append(k2[u][lag]); tt.append(tc2[u][lag]); tw.append(wt[lag])
        tn.append(nl2[u][lag]); tx_.append(cr2[u][lag])
        si.append(qi2[u][~lag]); sk.append(k2[u][~lag]); st_.append(tc2[u][~lag]); sw.append(wt[~lag])
    ti = np.concatenate(ti) if ti else np.zeros(0, int)
    tk = np.concatenate(tk) if tk else np.zeros(0, int)
    tt = np.concatenate(tt) if tt else np.zeros(0)
    tw = np.concatenate(tw) if tw else np.zeros(0)
    tn = np.concatenate(tn) if tn else np.zeros(0)
    tx_ = np.concatenate(tx_) if tx_ else np.zeros(0, bool)
    keep_t = tw > 1e-3
    ti, tk, tt, tw, tn, tx_ = ti[keep_t], tk[keep_t], tt[keep_t], tw[keep_t], tn[keep_t], tx_[keep_t]
    tk1 = tk + 1
    # symmetric ties: a street meeting itself (a loop round a block, a hairpin), and the joint where one way runs on
    # as the next (end sample = end sample)
    si = list(np.concatenate(si)) if si else []
    sk = list(np.concatenate(sk)) if sk else []
    st_ = list(np.concatenate(st_)) if st_ else []
    sw = list(np.concatenate(sw)) if sw else []
    for (n1, e1, n2, e2) in S.get("cont", ()):
        if n1 < n2 and len(ways[n1]["P"]) >= 2 and len(ways[n2]["P"]) >= 2:
            a_end = off[n1] + (0 if e1 == 0 else len(ways[n1]["P"]) - 1)
            b_end = off[n2] + (0 if e2 == 0 else len(ways[n2]["P"]) - 1)
            b_seg = b_end if e2 == 0 else b_end - 1        # a segment of n2 starting / ending at its end sample
            si.append(a_end); sk.append(b_seg); st_.append(0.0 if e2 == 0 else 1.0); sw.append(1.0)
    # every street ending on another one is joined to it. The one-way ties above leave an end loose where it outranks
    # the street it ends on (both within END_E of their own ends): the loose end drifted metres off (Jubileumi park)
    e_ix = np.array([off[k] + (0 if e == 0 else len(w["P"]) - 1) for k, w in enumerate(ways) if len(w["P"]) >= 2
                     for e in (0, 1) if w.get("term", [False, False])[e]], np.int64)
    e_ix = e_ix[~np.isin(e_ix, ti) & ~np.isin(e_ix, np.array(si, np.int64)) & ~anchor[e_ix]] if len(e_ix) else e_ix
    n_loose = 0
    if len(e_ix):
        q = q_all[e_ix]
        qi, gi = _pairs(G, q)
        if len(qi):
            k = G["seg"][gi]
            ax, ay = S["sx"][k], S["sy"][k]
            abx, aby = S["sx"][k + 1] - ax, S["sy"][k + 1] - ay
            L2 = np.maximum(abx * abx + aby * aby, 1e-9)
            tc = np.clip(((q[qi, 0] - ax) * abx + (q[qi, 1] - ay) * aby) / L2, 0.0, 1.0)
            dd = np.hypot(ax + tc * abx - q[qi, 0], ay + tc * aby - q[qi, 1])
            ok = (swid[k] != swid[e_ix[qi]]) & (dd < shw[k] + 0.5)
            qi, k, tc, dd = qi[ok], k[ok], tc[ok], dd[ok]
            o = np.lexsort((dd, qi))
            qi, k, tc = qi[o], k[o], tc[o]
            u = np.r_[True, qi[1:] != qi[:-1]] if len(qi) else np.zeros(0, bool)
            for a_, b_, t_ in zip(e_ix[qi[u]], k[u], tc[u]):
                si.append(int(a_)); sk.append(int(b_)); st_.append(float(t_)); sw.append(1.0)
                n_loose += 1
    log("street heights: %d street ends joined to the street they end on" % n_loose)
    si, sk = np.array(si, np.int64), np.array(sk, np.int64)
    st_, sw = np.array(st_, float), np.array(sw, float)
    sk1 = sk + 1
    # where OSM splits a street (bus stop, speed limit, bridge) the two ways run on: their profiles bend smoothly
    # through the split too
    ci0, ci1, ci2, clw = [], [], [], []
    for (n1, e1, n2, e2) in S.get("cont", ()):
        if n1 >= n2:
            continue
        m1, m2 = len(ways[n1]["P"]), len(ways[n2]["P"])
        if m1 < 2 or m2 < 2:
            continue
        a_in = off[n1] + (1 if e1 == 0 else m1 - 2)
        a_end = off[n1] + (0 if e1 == 0 else m1 - 1)
        b_in = off[n2] + (1 if e2 == 0 else m2 - 2)
        ci0.append(a_in); ci1.append(a_end); ci2.append(b_in)
        clw.append(lam * 3.0)
    if ci0:
        i0 = np.r_[i0, ci0]; i1 = np.r_[i1, ci1]; i2 = np.r_[i2, ci2]; lw = np.r_[lw, clw]
    MU, ANCH = 2000.0, 1e5
    ta = np.r_[ti, si]                                  # (for the log line)

    def solve(wd, z0, wo, tgt):
        # the ties pull only the tied (dominated) sample, towards the dominating street's height from the previous
        # pass (tgt): a least-squares coupling would drag the through street up or down to meet each side street
        tm = MU * tw * (~anchor[ti])
        W = wd + anchor * ANCH + wo * (~anchor) + np.bincount(ti, tm, minlength=n)
        b = (wd + anchor * ANCH) * d + wo * (~anchor) * o_mean + np.bincount(ti, tm * tgt, minlength=n)
        sm = MU * sw
        diag = W + (np.bincount(i0, lw, minlength=n) + 4 * np.bincount(i1, lw, minlength=n) +
                    np.bincount(i2, lw, minlength=n)) + (np.bincount(si, sm, minlength=n) +
                                                         np.bincount(sk, sm * (1 - st_) ** 2, minlength=n) +
                                                         np.bincount(sk1, sm * st_ ** 2, minlength=n))

        def A(x):
            y = W * x
            s2 = lw * (x[i0] - 2 * x[i1] + x[i2])
            y += np.bincount(i0, s2, n) - 2 * np.bincount(i1, s2, n) + np.bincount(i2, s2, n)
            r_ = sm * (x[si] - (1 - st_) * x[sk] - st_ * x[sk1])
            y += np.bincount(si, r_, n) - np.bincount(sk, r_ * (1 - st_), n) - np.bincount(sk1, r_ * st_, n)
            return y
        x = z0.copy()
        r = b - A(x)
        zv = r / diag
        p = zv.copy()
        rz = float(r @ zv)
        bn = float(np.linalg.norm(b)) or 1.0
        it = 0
        for it in range(20000):
            Ap = A(p)
            pAp = float(p @ Ap)
            if pAp <= 0.0 or rz == 0.0:
                break                                  # already solved
            al = rz / pAp
            x += al * p
            r -= al * Ap
            if float(np.linalg.norm(r)) < 1e-9 * bn:
                break
            zv = r / diag
            rz2 = float(r @ zv)
            p = zv + (rz2 / rz) * p
            rz = rz2
        return x, it

    wd = wd_base.copy()
    wo = w_o.copy()
    z = np.where(has_o, o_mean, d)
    its = 0
    w_of = swid.astype(np.int64)
    lo_of, hi_of = off[w_of], off[w_of + 1] - 1

    def cross_slopes(z):
        """where two streets run through each other, the dominating one tilts across its width so the other keeps
        its grade through the crossing (a flat-across crossing put a 6-8 m flat spot into steep streets): per sample
        cross-slope (height per metre to the left of the street), smoothed along the street"""
        sig = np.zeros(n)
        c = np.nonzero(tx_)[0]
        if not len(c):
            return sig
        i, k, wv, tc_ = ti[c], tk[c], tw[c], tt[c]
        ia, ib = np.maximum(i - 5, lo_of[i]), np.minimum(i + 5, hi_of[i])
        gX = (z[ib] - z[ia]) / np.maximum(ss[ib] - ss[ia], 1.0)            # the crossing street's grade over ~30 m
        tXx, tXy = S["stx"][i], S["sty"][i]
        dx_, dy_ = S["sx"][k + 1] - S["sx"][k], S["sy"][k + 1] - S["sy"][k]
        Ld = np.maximum(np.hypot(dx_, dy_), 1e-6)
        tDx, tDy = dx_ / Ld, dy_ / Ld
        gD = (z[k + 1] - z[k]) / Ld
        tn_ = tXx * -tDy + tXy * tDx                                      # crossing direction . left normal
        tt2 = tXx * tDx + tXy * tDy
        okc = np.abs(tn_) > 0.5
        sg = np.clip((gX - gD * tt2) / np.where(okc, tn_, 1.0), -0.15, 0.15) * okc
        num = np.bincount(k, sg * wv * (1 - tc_), n) + np.bincount(k + 1, sg * wv * tc_, n)
        den = np.bincount(k, wv * (1 - tc_) * okc, n) + np.bincount(k + 1, wv * tc_ * okc, n)
        sig = np.where(den > 0.05, num / np.maximum(den, 1e-6), 0.0)
        # ease in and out along the street: samples next to a tilted one take half its tilt (if they have none)
        inner = np.nonzero((np.arange(n) > lo_of) & (np.arange(n) < hi_of))[0]
        nb = 0.5 * (sig[inner - 1] + sig[inner + 1])
        sig[inner] = np.where(np.abs(sig[inner]) > 1e-9, sig[inner], 0.5 * nb)
        return sig

    sig = np.zeros(n)
    unstable = np.zeros(nW, bool)
    for attempt in range(4):
        for _ in range(7):                         # robust re-weighting; junction targets follow the dominating streets
            tgt = (1 - tt) * z[tk] + tt * z[tk1] + ((1 - tt) * sig[tk] + tt * sig[tk1]) * tn
            z, its = solve(wd, z, wo, tgt)
            sig = cross_slopes(z)
            r = d - z
            wd = np.where(r > 0.8, 1.0 / (1.0 + ((r - 0.8) / 0.8) ** 2), 1.0)          # data above the fit: roofs, trees
            wd = np.where(r < -3.0, 3.0 / np.abs(r), wd)
            wd = np.maximum(wd, 0.02) * wd_base
            ro = np.abs(o_mean - z)
            wo = np.where(has_o, w_o / (1.0 + (ro / 4.0) ** 2), 0.0)                      # GPS outliers count less
        # one-way ties that run in a circle (A on B, B on C, C on A) drive each other away from the ground, pass by
        # pass (four little streets in Jubileumi park ended 3 m apart). Where a tie is not met in the end, the ties
        # among the streets concerned become mutual ones and the whole network is solved again
        if not len(ti) or attempt == 3:
            break
        tgt = (1 - tt) * z[tk] + tt * z[tk1] + ((1 - tt) * sig[tk] + tt * sig[tk1]) * tn
        off_ = (np.abs(z[ti] - tgt) > 0.12) & (tw > 0.6) & ~anchor[ti]
        bad_w = np.zeros(nW, bool)
        bad_w[swid[ti[off_]]] = True
        bad_w[swid[tk[off_]]] = True
        if not (bad_w & ~unstable).any():
            break
        unstable |= bad_w
        conv = unstable[swid[ti]] & unstable[swid[tk]]
        log("street heights: %d ties not met (up to %.2f m), %d ties of %d streets made mutual" % (
            int(off_.sum()), float(np.abs(z[ti] - tgt)[off_].max()), int(conv.sum()), int(unstable.sum())))
        si = np.r_[si, ti[conv]]; sk = np.r_[sk, tk[conv]]; st_ = np.r_[st_, tt[conv]]; sw = np.r_[sw, tw[conv]]
        sk1 = sk + 1
        kp_ = ~conv
        ti, tk, tt, tw, tn, tx_ = ti[kp_], tk[kp_], tt[kp_], tw[kp_], tn[kp_], tx_[kp_]
        tk1 = tk + 1
        wd, wo = wd_base.copy(), w_o.copy()
        z = np.where(has_o, o_mean, d)
        sig = np.zeros(n)
    for k, w in enumerate(ways):
        w["z"] = z[off[k]:off[k + 1]]
    S["sz"] = z
    S["ssig"] = sig
    log("street heights: %d samples tilted across where streets cross (cross-slope up to %.0f %%)" % (
        int((np.abs(sig) > 0.005).sum()), 100 * float(np.abs(sig).max()) if n else 0.0))
    g = []
    for w in ways:
        if len(w["P"]) >= 2:
            g.append(np.abs(np.diff(w["z"])) / np.maximum(np.hypot(*np.diff(w["P"], axis=0).T), 0.1))
    g = np.concatenate(g) if g else np.zeros(1)
    curv = np.abs(z[i0] - 2 * z[i1] + z[i2]) / STEP ** 2 if len(i0) else np.zeros(1)
    if has_o.any():
        log("street heights: %d samples (%.0f %%) carry %d photo heights; photos vs elevation data there: mean %+.2f m, "
            "RMS %.2f m; fit vs photos RMS %.2f m" % (
                int(has_o.sum()), 100.0 * has_o.mean(), int(o_n.sum()), float(np.mean(o_mean[has_o] - d[has_o])),
                float(np.sqrt(np.mean((o_mean[has_o] - d[has_o]) ** 2))),
                float(np.sqrt(np.mean((o_mean[has_o] - z[has_o]) ** 2)))))
    log("street heights: %d samples, %d junction ties, solved in %d CG steps; moved RMS %.2f m (max %.1f); "
        "max grade %.1f %%, steepest vertical bend 1/R = %.4f /m (95%%: %.4f)" % (
            n, len(ta), its, float(np.sqrt(np.mean((z - d) ** 2))), float(np.abs(z - d).max()),
            100 * float(g.max()), float(curv.max()), float(np.percentile(curv, 95))))


def _frame(P):
    d = np.gradient(P, axis=0)
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
    return d, np.c_[-d[:, 1], d[:, 0]]


def _closed(P):
    return len(P) > 3 and math.hypot(float(P[0, 0] - P[-1, 0]), float(P[0, 1] - P[-1, 1])) < 0.5


def tables(S):
    """per-sample tables, cached in S: arc length along the way (ss), the way's length (sL), unit tangent (stx, sty),
    open way (sopen), and whether the way's start / end is a terminating end (st0 / st1: a side street ending on
    another street, a dead end) rather than an end where another way runs on in the same direction (OSM splits
    streets anywhere: at bus stops, speed limits, bridges)"""
    if "ss" in S or not S.get("ways"):
        return
    ways = S["ways"]
    ss, sL, tx, ty, op, ends = [], [], [], [], [], []
    for n, w in enumerate(ways):
        P = w["P"]
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        d, _ = _frame(P)
        ss.append(L); sL.append(np.full(len(P), L[-1])); tx.append(d[:, 0]); ty.append(d[:, 1])
        cl = _closed(P)
        op.append(np.full(len(P), not cl))
        w["term"] = [not cl, not cl]
        if not cl:
            ends.append((P[0], n, 0, P[1] - P[0]))
            ends.append((P[-1], n, 1, P[-2] - P[-1]))
    cell = {}
    cont = []
    for j, (p, n, e, v) in enumerate(ends):
        cell.setdefault((int(p[0] // 4.0), int(p[1] // 4.0)), []).append(j)
    for p, n, e, v in ends:
        vin = v / max(float(np.linalg.norm(v)), 1e-9)
        cx, cy = int(p[0] // 4.0), int(p[1] // 4.0)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for j2 in cell.get((cx + dx, cy + dy), ()):
                    p2, n2, e2, v2 = ends[j2]
                    if n2 == n or math.hypot(float(p2[0] - p[0]), float(p2[1] - p[1])) > 1.5:
                        continue
                    if (ways[n]["cls"] == "cycleway") != (ways[n2]["cls"] == "cycleway"):
                        continue                                      # a cycle path never runs on as a street
                    if float(vin @ (v2 / max(float(np.linalg.norm(v2)), 1e-9))) < -0.6:
                        ways[n]["term"][e] = False                    # another way runs on beyond this end
                        cont.append((n, e, n2, e2))
    S["cont"] = cont
    S["ss"], S["sL"] = np.concatenate(ss), np.concatenate(sL)
    S["stx"], S["sty"], S["sopen"] = np.concatenate(tx), np.concatenate(ty), np.concatenate(op)
    S["scyc"] = np.concatenate([np.full(len(w["P"]), w["cls"] == "cycleway") for w in ways])
    S["st0"] = np.concatenate([np.full(len(w["P"]), w["term"][0]) for w in ways])
    S["st1"] = np.concatenate([np.full(len(w["P"]), w["term"][1]) for w in ways])
    # chains: ways that run on as each other are one street for who-lies-on-top (a street split at a crossing,
    # ranked piece by piece, lay over the crossing street on one side and under it on the other)
    par = list(range(len(ways)))

    def find(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    for a, _, b, _ in cont:
        ra, rb = find(a), find(b)
        if ra != rb:
            par[max(ra, rb)] = min(ra, rb)
    S["schain"] = np.concatenate([np.full(len(w["P"]), find(n)) for n, w in enumerate(ways)])


def _keys(x, y, C):
    return (np.floor(x / C).astype(np.int64) + 2 ** 20) * 2 ** 21 + (np.floor(y / C).astype(np.int64) + 2 ** 20)


def _grid(S):
    """street segments (sample k -> k + 1 of the same way) hashed in 12 m cells by their midpoint"""
    G = S.get("_grid")
    if G is not None:
        return G
    swid = S["swid"]
    same = np.r_[swid[1:] == swid[:-1], False]
    seg = np.nonzero(same)[0]
    first = np.r_[True, swid[1:] != swid[:-1]]
    last = np.r_[swid[1:] != swid[:-1], True]
    C = 12.0
    key = _keys((S["sx"][seg] + S["sx"][seg + 1]) / 2, (S["sy"][seg] + S["sy"][seg + 1]) / 2, C)
    o = np.argsort(key, kind="stable")
    G = dict(seg=seg[o], key=key[o], C=C, f=first[seg[o]], l=last[seg[o] + 1])
    S["_grid"] = G
    return G


def _pairs(G, q):
    """(query index, grid index) for every segment hashed in the 3 x 3 cells around each query point"""
    C = G["C"]
    cx = np.floor(q[:, 0] / C).astype(np.int64)
    cy = np.floor(q[:, 1] / C).astype(np.int64)
    QI, GI = [], []
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            k = (cx + dx + 2 ** 20) * 2 ** 21 + (cy + dy + 2 ** 20)
            lo = np.searchsorted(G["key"], k, "left")
            cnt = np.searchsorted(G["key"], k, "right") - lo
            tot = int(cnt.sum())
            if not tot:
                continue
            QI.append(np.repeat(np.arange(len(q)), cnt))
            GI.append(np.repeat(lo - (np.cumsum(cnt) - cnt), cnt) + np.arange(tot))
    if not QI:
        return np.zeros(0, np.int64), np.zeros(0, np.int64)
    return np.concatenate(QI), np.concatenate(GI)


def _project(S, G, q, qi, gi):
    """projection of q[qi] on segment G[gi]: (sample k, distance, height, t along the segment, segment length,
    distance beyond a way end, the end is a terminating one). Past an open end the height runs on along the end
    segment's slope (a continuing way) or stays (a street ending there)"""
    k = G["seg"][gi]
    sx, sy, sz = S["sx"], S["sy"], S["sz"]
    ax, ay = sx[k], sy[k]
    abx, aby = sx[k + 1] - ax, sy[k + 1] - ay
    L2 = np.maximum(abx * abx + aby * aby, 1e-9)
    Ls = np.sqrt(L2)
    px, py = q[qi, 0], q[qi, 1]
    tr = ((px - ax) * abx + (py - ay) * aby) / L2
    tc = np.clip(tr, 0.0, 1.0)
    d = np.hypot(ax + tc * abx - px, ay + tc * aby - py)
    pre = G["f"][gi] & (tr < 0)
    post = G["l"][gi] & (tr > 1)
    bey = np.where(pre, -tr * Ls, 0.0) + np.where(post, (tr - 1) * Ls, 0.0)
    term = (pre & S["st0"][k]) | (post & S["st1"][k])
    lim = 6.0 / Ls
    te = np.where(pre & ~term, np.maximum(tr, -lim), tc)
    te = np.where(post & ~term, np.minimum(tr, 1 + lim), te)
    z = sz[k] + te * (sz[k + 1] - sz[k])
    sig = S.get("ssig")
    if sig is not None:                                # a street tilted across where another runs through it
        z = z + (sig[k] * (1 - tc) + sig[k + 1] * tc) * ((px - ax) * -aby + (py - ay) * abx) / Ls
    return k, d, z, tr, Ls, bey, term


def surface_z(S, Q, chunk=60000, own=None, C=None):
    """height (absolute, before the ribbon lift) of the street surface at points Q (n, 2); NaN where no street is
    within reach. Where streets meet, the dominant one - higher class, then the one running through over one ending
    there, then the lower way index - lies over the other: inside its carriageway the surface is its own (flat
    across), and over FADE m beyond its edge the other street blends into it (smoothstep). Every street mesh, the
    ground under it, the road paint and the junction aprons take their heights from here, so where they overlap
    they are one surface - no steps, no shelves, no grass poking through.
    own (way index per point, -1 = none) and C (that way's centre point for each point): a point of a street's own
    mesh / rows feels another street only where its own centre line is within that street's reach (a junction
    mouth); a street running alongside 5-7 m from a bigger one kept tilting 0.3-0.7 m across its width otherwise."""
    Q = np.asarray(Q, float).reshape(-1, 2)
    out = np.full(len(Q), np.nan)
    nW = len(S.get("ways") or ())
    if own is not None:
        own = np.broadcast_to(np.asarray(own, np.int64), (len(Q),))
        C = np.asarray(C, float).reshape(-1, 2) if C is not None else Q
    if not len(Q) or "sx" not in S or "sz" not in S:
        return out
    tables(S)
    G = _grid(S)
    shw, spr, swid, ss, sL = S["shw"], S["sprio"], S["swid"], S["ss"], S["sL"]
    for c0 in range(0, len(Q), chunk):
        q = Q[c0:c0 + chunk]
        qi, gi = _pairs(G, q)
        if not len(qi):
            continue
        k, d, z, tr, Ls, bey, term_end = _project(S, G, q, qi, gi)
        hw = shw[k]
        ok = d < hw + FADE
        if not ok.any():
            continue
        qi, k, d, z, tr, Ls, bey, term_end, hw = (a[ok] for a in (qi, k, d, z, tr, Ls, bey, term_end, hw))
        wv = swid[k]
        o = np.lexsort((d, wv, qi))                          # the nearest segment of each way, per point
        qi, k, d, z, tr, Ls, bey, term_end, hw, wv = (a[o] for a in (qi, k, d, z, tr, Ls, bey, term_end, hw, wv))
        u = np.r_[True, (qi[1:] != qi[:-1]) | (wv[1:] != wv[:-1])]
        qi, k, d, z, tr, Ls, bey, term_end, hw, wv = (a[u] for a in (qi, k, d, z, tr, Ls, bey, term_end, hw, wv))
        e = np.clip((d - hw) / FADE, 0.0, 1.0)
        a = 1.0 - e * e * (3.0 - 2.0 * e)
        eb = np.clip(bey / 1.5, 0.0, 1.0)                     # a street ending here: nothing of it beyond its end
        a = np.where(term_end, a * (1.0 - eb * eb * (3.0 - 2.0 * eb)), a)
        if own is not None:
            oq = own[c0:c0 + chunk][qi]
            gate = (wv == oq) | (oq < 0)
            if (~gate).any():
                cq = C[c0:c0 + chunk]
                ci, cg = _pairs(G, cq)
                if len(ci):
                    kc, dc = _project(S, G, cq, ci, cg)[:2]
                    keyc = ci.astype(np.int64) * nW + swid[kc]
                    oc = np.lexsort((dc, keyc))
                    keyc, dc, hc = keyc[oc], dc[oc], shw[kc][oc]
                    uc = np.r_[True, keyc[1:] != keyc[:-1]]
                    keyc, dc, hc = keyc[uc], dc[uc], hc[uc]
                    keyq = qi.astype(np.int64) * nW + wv
                    pos = np.clip(np.searchsorted(keyc, keyq), 0, len(keyc) - 1)
                    near_c = (keyc[pos] == keyq) & (dc[pos] < hc[pos] + FADE)
                    gate |= near_c
            a = np.where(gate, a, 0.0)
        sp = ss[k] + tr * Ls
        term = (S["st0"][k] & (sp < END_E)) | (S["st1"][k] & (sp > sL[k] - END_E))
        okey = ((~term) * 16.0 + spr[k]) * 1e6 + S["schain"][k]   # through first, then class, then street
        o = np.lexsort((-okey, qi))                          # per point, from the top layer down
        qi, a, z = qi[o], a[o], z[o]
        gs = np.r_[True, qi[1:] != qi[:-1]]
        ix = np.arange(len(qi))
        rank = ix - np.maximum.accumulate(np.where(gs, ix, 0))
        T = np.ones(len(q))
        num = np.zeros(len(q))
        den = np.zeros(len(q))
        for r in range(int(rank.max()) + 1):
            s = rank == r
            qq = qi[s]
            c = a[s] * T[qq]
            num[qq] += c * z[s]
            den[qq] += c
            T[qq] *= 1.0 - a[s]
        good = den > 1e-9
        sub = out[c0:c0 + chunk]
        sub[good] = num[good] / den[good]
    if S.get("lot_groups"):                           # car parks: one smooth surface, blending out over 8 m
        import roadnet as NET
        out = NET.lots_override(S, Q, out)
    if S.get("rbs"):                                  # roundabouts: their plane inside, blending out to the arms
        import roundabouts as RB
        for rb in S["rbs"]:
            if rb.get("plane") is not None:
                out = RB.override(rb, Q, out)
    return out


def other_cover(S, Q, wid, margin, min_prio=-1):
    """True where Q lies on another street's carriageway (+ margin), up to that street's end line (min_prio: only streets
    of at least that class)"""
    Q = np.asarray(Q, float).reshape(-1, 2)
    res = np.zeros(len(Q), bool)
    if not len(Q) or "sx" not in S:
        return res
    tables(S)
    G = _grid(S)
    qi, gi = _pairs(G, Q)
    if not len(qi):
        return res
    k, d, z, tr, Ls, bey, term_end = _project(S, G, Q, qi, gi)
    other = ~np.isin(S["swid"][k], list(wid)) if isinstance(wid, (set, frozenset, list, tuple)) else S["swid"][k] != wid
    hit = other & (d < S["shw"][k] + margin) & (bey <= 0.0) & ~S["scyc"][k]      # (road paint runs on over cycle paths)
    if min_prio >= 0:
        hit &= S["sprio"][k] >= min_prio
    res[qi[hit]] = True
    return res


def _covered(S, idx, px, py, prio, wid, margin):
    """True where (px, py) lies on a higher-priority street (ties: the lower way index wins), i.e. on that street's
    mesh: not beyond the end of a street that ends there (a side street ending on this one covers only up to its
    end line, half of this carriageway: trimming this street there left holes at T-junctions)"""
    for c, R in S["rb"]:
        if math.hypot(px - c[0], py - c[1]) < R + 3.0 + margin:
            return True
    ss, sL, stx, sty, sop = S["ss"], S["sL"], S["stx"], S["sty"], S["sopen"]
    cx, cy = int(px // idx.cell), int(py // idx.cell)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for kk in idx.g.get((cx + dx, cy + dy), ()):
                if S["swid"][kk] == wid:
                    continue
                p2 = S["sprio"][kk]
                if p2 < prio or (p2 == prio and S["swid"][kk] > wid):
                    continue
                ex, ey = px - S["sx"][kk], py - S["sy"][kk]
                if math.hypot(ex, ey) < S["shw"][kk] + margin:
                    if sop[kk]:
                        sp = ss[kk] + ex * stx[kk] + ey * sty[kk]
                        if sp < 0.5 or sp > sL[kk] - 0.5:
                            continue
                    return True
    return False


def _outranked_many(S, idx, Q, prio, wid, near_loop, hw_loop, margin):
    tables(S)
    _, dl = near_loop(Q)
    out = dl < hw_loop + margin
    for k in np.nonzero(~out)[0]:
        out[k] = _covered(S, idx, Q[k, 0], Q[k, 1], prio, wid, margin)
    return out


def _hull(P):
    P = np.unique(np.round(np.asarray(P, float), 3), axis=0)
    if len(P) < 3:
        return P
    P = P[np.lexsort((P[:, 1], P[:, 0]))]

    def half(pts):
        h = []
        for p in pts:
            while len(h) >= 2 and ((h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) -
                                   (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0])) <= 0:
                h.pop()
            h.append(p)
        return h
    lo, hi = half(P), half(P[::-1])
    return np.array(lo[:-1] + hi[:-1])


def _in_poly(x, y, P):
    inside = np.zeros(len(x), bool)
    n = len(P)
    for i in range(n):
        x1, y1 = P[i]
        x2, y2 = P[(i + 1) % n]
        c = ((y1 > y) != (y2 > y)) & (x < (x2 - x1) * (y - y1) / ((y2 - y1) if y2 != y1 else 1e-12) + x1)
        inside ^= c
    return inside


def junction_pads(S, near_loop, hw_loop):
    """asphalt aprons where streets meet: the convex hull of the carriageways around each junction. The corners
    between the arms get paved like kerb radii, the gaps and grass wedges between the street meshes go (big
    junctions with slip lanes become one paved area). Cached: S["pads"] = [polygon (n, 2)]"""
    if "pads" in S:
        return S["pads"]
    pads = []
    S["pads"] = pads
    if "sx" not in S:
        return pads
    tables(S)
    sx, sy, shw, swid = S["sx"], S["sy"], S["shw"], S["swid"]
    # samples touching another way's carriageway
    C = 12.0
    key = _keys(sx, sy, C)
    o = np.argsort(key, kind="stable")
    skey = key[o]
    touch = np.zeros(len(sx), bool)
    cxs, cys = np.floor(sx / C).astype(np.int64), np.floor(sy / C).astype(np.int64)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            k = (cxs + dx + 2 ** 20) * 2 ** 21 + (cys + dy + 2 ** 20)
            lo = np.searchsorted(skey, k, "left")
            cnt = np.searchsorted(skey, k, "right") - lo
            tot = int(cnt.sum())
            if not tot:
                continue
            a = np.repeat(np.arange(len(sx)), cnt)
            b = o[np.repeat(lo - (np.cumsum(cnt) - cnt), cnt) + np.arange(tot)]
            hit = (swid[a] != swid[b]) & (np.hypot(sx[a] - sx[b], sy[a] - sy[b]) < 0.5 * (shw[a] + shw[b]) + 0.5) & \
                ~S["scyc"][a] & ~S["scyc"][b]
            touch[a[hit]] = True
    T = np.nonzero(touch)[0]
    if not len(T):
        return pads
    # clusters: touching samples within 8 m of each other
    par = {int(t): int(t) for t in T}

    def find(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    cell = {}
    for t in T:
        cell.setdefault((int(sx[t] // 8.0), int(sy[t] // 8.0)), []).append(int(t))
    for t in T:
        cx, cy = int(sx[t] // 8.0), int(sy[t] // 8.0)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for t2 in cell.get((cx + dx, cy + dy), ()):
                    if t2 > t and math.hypot(sx[t2] - sx[t], sy[t2] - sy[t]) < 8.0:
                        ra, rb = find(int(t)), find(t2)
                        if ra != rb:
                            par[rb] = ra
    groups = {}
    for t in T:
        groups.setdefault(find(int(t)), []).append(int(t))
    off = np.cumsum([0] + [len(w["P"]) for w in S["ways"]])
    for g in groups.values():
        g = np.array(g)
        c = np.array([sx[g].mean(), sy[g].mean()])
        ext = float(np.hypot(sx[g] - c[0], sy[g] - c[1]).max())
        wids = sorted(set(int(v) for v in swid[g]))
        if len(wids) < 2 or ext > 25.0:
            continue                                   # one way, or two ways running side by side: no junction
        if near_loop(c[None])[1][0] < hw_loop + 8.0:
            continue                                   # side-road mouths on the loop road are built with it
        if any(math.hypot(c[0] - rb["c"][0], c[1] - rb["c"][1]) < rb["r_out"] + 4.0 + 6.0 for rb in S.get("rbs", ())):
            continue                                   # a roundabout's mouths are part of its own mesh
        R = max(S["ways"][n]["w"] / 2 for n in wids) + 4.0 + ext      # arms 4 m out: corner radii ~3 m
        pts = []
        for n in wids:
            w = S["ways"][n]
            P = w["P"]
            _, nrm = _frame(P)
            dd = np.hypot(P[:, 0] - c[0], P[:, 1] - c[1])
            sel = np.nonzero(dd < R)[0]
            if not len(sel):
                continue
            if w.get("ring"):
                pts.append(P[sel])                     # the ring's centre line only: never into the island
            else:
                h = w["w"] / 2
                pts += [P[sel] + nrm[sel] * h, P[sel] - nrm[sel] * h]
        if not pts:
            continue
        H = _hull(np.vstack(pts))
        if len(H) < 3:
            continue
        area = 0.5 * abs(float(np.sum(H[:, 0] * np.roll(H[:, 1], -1) - np.roll(H[:, 0], -1) * H[:, 1])))
        if area < 4.0 or area > 1400.0:
            continue
        pads.append(H)
    return pads


def _edge_other(S, Q, own):
    """distance from Q to the nearest edge of any street but `own` (negative = on it; inf = none within reach)"""
    Q = np.asarray(Q, float).reshape(-1, 2)
    res = np.full(len(Q), np.inf)
    if not len(Q) or "sx" not in S:
        return res
    tables(S)
    G = _grid(S)
    qi, gi = _pairs(G, Q)
    if not len(qi):
        return res
    k, d, z, tr, Ls, bey, term_end = _project(S, G, Q, qi, gi)
    ok = (S["swid"][k] != own) & (bey <= 0.0)
    np.minimum.at(res, qi[ok], (d - S["shw"][k])[ok])
    return res


def in_pads(S, P):
    """bool mask: points inside a junction apron"""
    P = np.asarray(P, float).reshape(-1, 2)
    m = np.zeros(len(P), bool)
    for H in S.get("pads") or ():
        x0, y0 = H.min(0)
        x1, y1 = H.max(0)
        sel = np.nonzero((P[:, 0] >= x0) & (P[:, 0] <= x1) & (P[:, 1] >= y0) & (P[:, 1] <= y1))[0]
        if len(sel):
            m[sel[_in_poly(P[sel, 0], P[sel, 1], H)]] = True
    return m


def _pad_points(H, step):
    """outline (every step m) and interior grid points of polygon H"""
    ol = []
    for i in range(len(H)):
        a, b = H[i], H[(i + 1) % len(H)]
        m = max(1, int(math.ceil(float(np.hypot(*(b - a))) / step)))
        ol += [a + (b - a) * t / m for t in range(m)]
    x0, y0 = H.min(0)
    x1, y1 = H.max(0)
    gx, gy = np.meshgrid(np.arange(x0 + step / 2, x1, step), np.arange(y0 + step / 2, y1, step))
    Gp = np.c_[gx.ravel(), gy.ravel()]
    if len(Gp):
        Gp = Gp[_in_poly(Gp[:, 0], Gp[:, 1], H)]
    return np.array(ol), Gp


def _z_fill(S, Q, own=None, C=None):
    """surface_z, with the nearest street sample's height where no street surface reaches"""
    Z = surface_z(S, Q, own=own, C=C)
    miss = np.nonzero(~np.isfinite(Z))[0]
    if len(miss):
        idx = S.get("_idx")
        if idx is None:
            idx = S["_idx"] = Index(S)
        for j in miss:
            k, _ = idx.query(float(Q[j, 0]), float(Q[j, 1]), 3)
            Z[j] = float(S["sz"][k]) if k is not None else 0.0
    return Z


def terrain_rows(S, near_loop, hw_loop, step=6.0, loop_z=None):
    """terrain points that keep the ground just under the street meshes: a row along each centre line (8 cm under
    the surface), the edges (w/2 + 0.3, at the surface) and verges (w/2 + 2.5), and the junction aprons - all at
    surface_z, so the ground follows the same junction blend as the asphalt and never pokes through it.
    loop_z(P) -> (loop height, distance beyond the loop edge): near the loop road the street meshes blend into it
    over 8 m, the rows do the same. Returns (points (n, 2), heights (n,))"""
    idx = Index(S)
    tables(S)
    junction_pads(S, near_loop, hw_loop)
    P_out, D_out, O_out, C_out = [], [], [], []
    for n, w in enumerate(S["ways"]):
        P = w["P"]
        if len(P) < 2:
            continue
        _, nrm = _frame(P)
        half = w["w"] / 2
        allk = np.arange(len(P))
        sub = max(1, int(round(step / STEP)))
        k6 = np.array(sorted(set(range(0, len(P), sub)) | {len(P) - 1}))
        for off, dep, ks, sides in ((0.0, 0.08, allk, (1.0,)), (half + 0.3, 0.0, allk, (1.0, -1.0)),
                                    (half + 2.5, 0.0, k6, (1.0, -1.0))):
            for sd in sides:
                Q = P[ks] + nrm[ks] * off * sd
                if off == 0.0:
                    bad = _outranked_many(S, idx, Q, w["prio"], n, near_loop, hw_loop, 0.3)
                else:
                    bad = _outranked_many(S, idx, Q, w["prio"], n, near_loop, hw_loop, 0.6)
                    bad |= _edge_other(S, Q, n) < off - half - 0.2    # inside / next to another carriageway
                if off > 0.0:
                    bad |= in_pads(S, Q)                 # the apron's own points cover it
                P_out.append(Q[~bad])
                D_out.append(np.full(int((~bad).sum()), dep))
                O_out.append(np.full(int((~bad).sum()), n))
                C_out.append(P[ks][~bad])
    for H in S.get("pads") or ():
        ol, Gp = _pad_points(H, 2.5)
        for pts_, dep_ in ((ol, 0.0), (Gp, 0.08)):
            if len(pts_):
                pts_ = pts_[np.isfinite(surface_z(S, pts_))]      # only where a street surface reaches
                P_out.append(pts_)
                D_out.append(np.full(len(pts_), dep_))
                O_out.append(np.full(len(pts_), -1))
                C_out.append(pts_)
    if not P_out:
        return np.zeros((0, 2)), np.zeros(0)
    P_out = np.vstack(P_out)
    D_out = np.concatenate(D_out)
    Z = _z_fill(S, P_out, own=np.concatenate(O_out), C=np.vstack(C_out))
    if loop_z is not None:
        zl, de = loop_z(P_out)
        wb = own_level(S, P_out, Z, zl, de, loop_w(de))
        Z = Z * (1 - wb) + (np.asarray(zl) - 0.03) * wb
    return P_out, Z - D_out


LOOP_BLEND = 12.0     # m beyond the loop road's edge over which a street's surface blends into the loop's
LOOP_DIP = 0.015      # a street running on under the loop road: this far under its surface, 0.5 m in from its edge


def loop_w(de):
    """weight of the loop road's height at `de` m from its edge: 1 on it, easing out to 0 over LOOP_BLEND m (a straight
    ramp kinked the streets where it began: 0.3-0.4 g at 10 m from the loop)"""
    t = np.clip(1.0 - np.asarray(de, float) / LOOP_BLEND, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def own_level(S, P, z, zl, de, w):
    """v101: the loop's weight w at points P (street height z, loop height zl, de m from its edge) without the streets
    that pass OVER the loop on a bridge (or under its own): within S["over_loop"] = [(x, y, r)] a point of a street more
    than 2 m off the loop's height keeps the street's own (road 8 past Marko sank to 8313 at its bridge's end)"""
    D = (S or {}).get("over_loop")
    if not D:
        return w
    P = np.asarray(P, float).reshape(-1, 2)
    z, zl, de, w = (np.array(np.broadcast_to(v, len(P)), float) for v in (z, zl, de, w))
    sx, sy, sh = np.asarray(S["sx"], float), np.asarray(S["sy"], float), np.asarray(S["shw"], float)
    for cx, cy, r in D:
        k = np.nonzero((np.hypot(P[:, 0] - cx, P[:, 1] - cy) < r) & (np.abs(z - zl) > 2.0) & (w > 0))[0]
        q = np.nonzero(np.hypot(sx - cx, sy - cy) < r + 20.0)[0]
        if not len(k) or not len(q):
            continue
        for c0 in range(0, len(k), 4000):
            kk = k[c0:c0 + 4000]
            ds = (np.hypot(P[kk, 0][:, None] - sx[q][None], P[kk, 1][:, None] - sy[q][None]) - sh[q][None]).min(1)
            w[kk[ds < np.maximum(de[kk], 0.0) + 0.3]] = 0.0          # (nearer the street than the loop: the street's)
    return w


def loop_at(B, Q):
    """the loop road's surface height (scene frame) and the signed distance from its edge (negative on it) at
    points Q (n, 2): projected onto the centre line between samples (the nearest sample's height alone is off by
    grade x half the sample spacing - centimetres - which showed as a lip where streets met the loop)"""
    Q = np.asarray(Q, float).reshape(-1, 2)
    n = len(Q)
    z, de = np.empty(n), np.empty(n)
    N = B.N
    for j in range(n):
        qx, qy = float(Q[j, 0]), float(Q[j, 1])
        i_, _ = B.nearest(qx, qy)
        best = None
        for a in ((i_ - 1) % N, i_):
            b = (a + 1) % N
            ux, uy = B.cx[b] - B.cx[a], B.cy[b] - B.cy[a]
            L2 = ux * ux + uy * uy
            t = 0.0 if L2 < 1e-12 else min(max(((qx - B.cx[a]) * ux + (qy - B.cy[a]) * uy) / L2, 0.0), 1.0)
            d = math.hypot(qx - B.cx[a] - t * ux, qy - B.cy[a] - t * uy)
            if best is None or d < best[0]:
                best = (d, a, b, t)
        d, a, b, t = best
        z[j] = B.cz[a] + (B.cz[b] - B.cz[a]) * t
        de[j] = d - (B.hw_at(a) + (B.hw_at(b) - B.hw_at(a)) * t)
    return z, de


LOOP_EDGE_LIFT = 0.015   # a street meeting the loop: this high over the loop's edge (the ground there is at the
                         # loop's height; level with it, the grass flickered through the street's end)


def loop_blend(B, Q, z, under=False, flat=False):
    """street heights z at points Q blended into the loop road over LOOP_BLEND m from its edge. At the edge the street
    is LOOP_EDGE_LIFT over the loop; under=True (the street meshes): on the loop it passes under the loop's surface
    within 0.25 m of the edge (no step: the wheel rolls from one onto the other where they cross) and runs on under
    it. Otherwise (paint, furniture on the streets) the upper of the two. flat=True (the roundabouts' own surface):
    exactly the loop's height"""
    zl, de = loop_at(B, Q)
    wb = own_level(getattr(B, "S", None), Q, z, zl, de, loop_w(de))
    t_in = np.clip(-de / 0.5, 0.0, 1.0)
    if flat:
        tgt = zl
    elif under:
        tgt = zl + LOOP_EDGE_LIFT - (LOOP_EDGE_LIFT + LOOP_DIP) * t_in
    else:
        tgt = zl + LOOP_EDGE_LIFT * (1.0 - t_in)
    return z * (1 - wb) + tgt * wb


def ribbon_z(B, S, Q, prio=0, lift=0.05, extra=0.002, own=None, C=None, under=False, flat=False):
    """scene height of a street's mesh surface at points Q: surface_z + lift + the class offset, blended into the
    loop road over LOOP_BLEND m from its edge (as build() does)"""
    Q = np.asarray(Q, float).reshape(-1, 2)
    zb = float(B.c.get("base", 0.0))
    if S.get("net") is not None:
        # the one-piece network (roadnet.py): exactly its surface - the same nearest-street heights and the same
        # blend into the loop road as its vertices, no per-street layering any more
        import roadnet as NET
        return NET.height(B, S, Q) + (lift - NET.LIFT)
    z = _z_fill(S, Q, own=own, C=C) - zb + lift + 0.004 * prio + extra
    return loop_blend(B, Q, z, under=under, flat=flat)


def build(B, S, near_loop, lift=0.05):
    """asphalt meshes for every street, trimmed where a higher-priority road passes, plus the junction aprons and
    the road markings. Heights from surface_z at every vertex; where the junction blend bends the surface between
    two samples, rows every 1 m instead of 3 m"""
    idx = Index(S)
    tables(S)
    junction_pads(S, near_loop, B.hw)
    if S.get("net") is not None:
        # the whole network as one surface (roadnet.py) instead of ribbons + aprons
        import roadnet as NET
        import junctions as JN
        import touge as TG
        JN.crossings(S, near_loop, B.hw)
        NET.build(B, S)
        JN.ironwork(B, S)
        try:
            import wear as WR
            WR.decals(B, S)
        except Exception as e:  # noqa
            print("pothole decals skipped:", e)
        TG.dress(B, S)
        B.notes["open_streets_km"] = round(sum(float(np.hypot(*np.diff(w["P"], axis=0).T).sum()) for w in S["ways"]) / 1000, 1)
        paint(B, S, near_loop)
        return
    n_q = 0
    zb = float(B.c.get("base", 0.0))         # the solved heights are absolute; the scene has the base removed
    rb_rings = {n_ for rb in S.get("rbs", ()) for n_ in rb["ring_ways"]}
    import roundabouts as RB_
    hw_loop_max = float(np.max(B.hwv)) if B.hwv is not None else float(B.hw)
    for n, w in enumerate(S["ways"]):
        P = w["P"]
        m = len(P)
        if m < 2 or n in rb_rings:                       # roundabout rings: roundabouts.py builds them whole
            continue
        _, nrm = _frame(P)
        half = w["w"] / 2
        keep = ~_outranked_many(S, idx, P, w["prio"], n, near_loop, B.hw, -0.4)
        L =np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        fr = np.r_[(np.arange(m - 1)[:, None] + np.array([0.0, 1 / 3, 2 / 3])[None, :]).ravel(), m - 1.0]
        j0 = np.minimum(fr.astype(int), m - 2)
        ft = fr - j0
        Cr = P[j0] + (P[j0 + 1] - P[j0]) * ft[:, None]
        Nr = nrm[j0] * (1 - ft)[:, None] + nrm[j0 + 1] * ft[:, None]
        Nr /= np.maximum(np.linalg.norm(Nr, axis=1, keepdims=True), 1e-9)
        Lr = L[j0] + (L[j0 + 1] - L[j0]) * ft
        # three vertices across (right edge, centre, left edge): where a street blends into a junction or a
        # tilted crossing street, the surface is not straight across - with edges only, the centre line rode up
        # to 0.15 m off it (felt as bumps)
        E = np.stack([Cr - Nr * half, Cr, Cr + Nr * half], 1)          # (rows, 3 across, xy)
        H = surface_z(S, E.reshape(-1, 2), own=n, C=np.repeat(Cr, 3, axis=0)).reshape(-1, 3)
        zo = w["z"][j0] + (w["z"][j0 + 1] - w["z"][j0]) * ft
        H = np.where(np.isfinite(H), H, zo[:, None])
        Hs = H[0::3]
        need = np.zeros(m - 1, bool)
        for o_, f_ in ((1, 1 / 3), (2, 2 / 3)):
            need |= (np.abs(H[o_::3] - (Hs[:-1] + (Hs[1:] - Hs[:-1]) * f_)) > 0.01).any(1)
        # near the loop road (where the street blends into it): rows every 1 m, plus one exactly where the centre
        # line crosses the loop's edge - the street meets the loop's own height there
        x_s = []
        dl_ = near_loop(Cr)[1]
        nearL = dl_ < hw_loop_max + LOOP_BLEND + 3.0
        if nearL.any():
            de_ = np.full(len(Cr), 99.0)
            de_[nearL] = loop_at(B, Cr[nearL])[1]
            nr = de_ < LOOP_BLEND
            need |= nr[0:-1:3] | nr[1::3] | nr[2::3] | nr[3::3]
            for r in np.nonzero((np.sign(de_[:-1]) != np.sign(de_[1:])) & nearL[:-1] & nearL[1:])[0]:
                f_ = de_[r] / (de_[r] - de_[r + 1])
                x_s.append(float(Lr[r] + (Lr[r + 1] - Lr[r]) * f_))
        jn = np.nonzero(need)[0]
        rows = np.sort(np.r_[np.arange(0, 3 * (m - 1) + 1, 3), 3 * jn + 1, 3 * jn + 2])
        R_l, R_E, R_H, R_seg = Lr[rows], E[rows], H[rows], j0[rows]

        def row_full(s_):
            C_, N_ = RB_.row_at(P, s_)
            E_ = np.array([C_ - N_ * half, C_, C_ + N_ * half])
            H_ = surface_z(S, E_, own=n, C=np.repeat(C_[None], 3, axis=0))
            H_ = np.where(np.isfinite(H_), H_, float(np.interp(s_, L, w["z"])))
            return E_, H_, int(np.clip(np.searchsorted(L, s_) - 1, 0, m - 2))
        x_s = [s_ for s_ in x_s if np.min(np.abs(R_l - s_)) > 0.15]
        if x_s:
            for s_ in x_s:
                E_, H_, sg_ = row_full(s_)
                R_l = np.r_[R_l, s_]
                R_E = np.concatenate([R_E, E_[None]])
                R_H = np.concatenate([R_H, H_[None]])
                R_seg = np.r_[R_seg, sg_]
            o_ = np.argsort(R_l)
            R_l, R_E, R_H, R_seg = R_l[o_], R_E[o_], R_H[o_], R_seg[o_]
        # an arm of a roundabout stops at its cut row MOUTH m outside the ring: the roundabout's own mesh (with the
        # flared mouth) starts at exactly these three vertices
        cuts_ = [(e_, S["rb_cut_s"][(n, e_)]) for e_ in (0, 1) if (n, e_) in S.get("rb_cut_s", {})]
        if cuts_:
            s_lo = max([s_ for e_, s_ in cuts_ if e_ == 0], default=-1.0)
            s_hi = min([s_ for e_, s_ in cuts_ if e_ == 1], default=L[-1] + 1.0)
            if s_hi - s_lo < 0.5:
                continue                                  # the whole way lies inside a roundabout
            km = (R_l > s_lo + 0.05) & (R_l < s_hi - 0.05)
            R_l, R_E, R_H, R_seg = R_l[km], R_E[km], R_H[km], R_seg[km]
            add = [s_ for s_ in (s_lo, s_hi) if 0.0 <= s_ <= L[-1]]
            for s_ in add:
                E_, H_, sg_ = row_full(s_)
                R_l = np.r_[R_l, s_]
                R_E = np.concatenate([R_E, E_[None]])
                R_H = np.concatenate([R_H, H_[None]])
                R_seg = np.r_[R_seg, sg_]
            o_ = np.argsort(R_l)
            R_l, R_E, R_H, R_seg = R_l[o_], R_E[o_], R_H[o_], R_seg[o_]
        term = (w["term"][0] & (R_l < END_E)) | (w["term"][1] & (R_l > L[-1] - END_E))
        offs = 0.004 * w["prio"] + np.where(term, 0.0, 0.002)    # the street running through lies on top
        # where the street's drawn part ends on the loop road, its last row is turned to lie under the loop across the
        # street's whole width (a street meeting the loop at a slant ended in a square row: a wedge of grass at the
        # loop's edge beside one wheel track)
        drawn = [a for a in range(len(R_l) - 1) if keep[int(R_seg[a])] or keep[int(R_seg[a]) + 1]]
        if drawn:
            for r_, sg in ((drawn[0], -1.0), (drawn[-1] + 1, 1.0)):
                if near_loop(R_E[r_, 1][None])[1][0] > hw_loop_max + 1.0:
                    continue
                if any(abs(float(R_l[r_]) - s_) < 0.01 for _, s_ in cuts_):
                    continue                                   # a roundabout's shared row stays exactly where it is
                o_ = r_ + (1 if sg < 0 else -1)                # the neighbouring row: the street's direction
                if not 0 <= o_ < len(R_l):
                    continue
                T_ = R_E[r_, 1] - R_E[o_, 1]
                T_ = T_ / max(float(np.linalg.norm(T_)), 1e-9)
                for sd in (0, 1, 2):
                    q = R_E[r_, sd].copy()
                    for _ in range(40):
                        if loop_at(B, q[None])[1][0] <= -0.6:
                            R_E[r_, sd] = q
                            break
                        q = q + T_ * 0.2
        # heights: the solved surface, blended into the loop road near it (just over its edge, under it on it - the
        # street runs on under the loop's edge instead of stopping short of it)
        Vxy = R_E.reshape(-1, 2)
        zv = loop_blend(B, Vxy, (R_H - zb + lift + offs[:, None]).reshape(-1), under=True)
        V = [(float(Vxy[k, 0]), float(Vxy[k, 1]), float(zv[k])) for k in range(len(Vxy))]
        UV = []
        for r in range(len(R_l)):
            UV += [(0.0, R_l[r] / 12.0), (w["w"] / 5.04, R_l[r] / 12.0), (w["w"] / 2.52, R_l[r] / 12.0)]
        for e_, s_ in cuts_:                              # the shared row, for the roundabout's mesh
            r_ = int(np.argmin(np.abs(R_l - s_)))
            S.setdefault("rb_cut", {})[(n, e_)] = np.array(V[3 * r_:3 * r_ + 3])
        F = []
        for a in range(len(R_l) - 1):
            j = int(R_seg[a])
            if not (keep[j] or keep[j + 1]):
                continue
            # a junction end runs on into the bigger street or the loop road (under it) instead of stopping short
            b0 = 3 * a
            F += [[b0, b0 + 3, b0 + 4], [b0, b0 + 4, b0 + 1], [b0 + 1, b0 + 4, b0 + 5], [b0 + 1, b0 + 5, b0 + 2]]
            n_q += 1
        if not F:
            continue
        V, F = np.array(V), np.array(F)
        p0, p1, p2 = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
        dn = np.cross(p1 - p0, p2 - p0)[:, 2] < 0
        F[dn] = F[dn][:, [0, 2, 1]]
        B.g.add("det_asphalt", V, F, UV, "road")
    B.notes["open_street_quads"] = n_q
    B.notes["open_streets_km"] = round(sum(float(np.hypot(*np.diff(w["P"], axis=0).T).sum()) for w in S["ways"]) / 1000, 1)
    _build_pads(B, S, lift)
    paint(B, S, near_loop)


def _build_pads(B, S, lift):
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    zb = float(B.c.get("base", 0.0))
    n_pad = 0
    for Hp in S.get("pads") or ():
        ol, Gp = _pad_points(Hp, 2.0)
        allp = np.vstack([ol, Gp]) if len(Gp) else ol
        nb = len(ol)
        try:
            ov, _, of, _, _, _ = delaunay_2d_cdt([Vector(p) for p in allp.tolist()],
                                                 [(i, (i + 1) % nb) for i in range(nb)], [], 0, 1e-5)
        except Exception:  # noqa
            continue
        ov = np.array([(v[0], v[1]) for v in ov])
        F = np.array([f for f in of if len(f) == 3], np.int64)
        if not len(F):
            continue
        cen = ov[F].mean(1)
        F = F[_in_poly(cen[:, 0], cen[:, 1], Hp)]
        if not len(F):
            continue
        # only the gaps between the street meshes (corners, wedges): a 2 m apron grid over a steep junction blend
        # stood up to 0.3 m over the street mesh; and only where a street surface reaches (a far corner took a
        # neighbouring street's height)
        Hs = surface_z(S, ov)
        cen = ov[F].mean(1)
        F = F[np.isfinite(Hs[F]).all(1) & ~other_cover(S, cen, -1, -0.3)]
        if not len(F):
            continue
        z = ribbon_z(B, S, ov, prio=0, lift=lift - 0.01, extra=0.0)
        V = np.c_[ov, z]
        P3 = V[F]
        cz = (P3[:, 1, 0] - P3[:, 0, 0]) * (P3[:, 2, 1] - P3[:, 0, 1]) - (P3[:, 2, 0] - P3[:, 0, 0]) * (P3[:, 1, 1] - P3[:, 0, 1])
        F[cz < 0] = F[cz < 0][:, [0, 2, 1]]
        B.g.add("det_asphalt", V, F, ov / 3.0, "road")
        n_pad += 1
    B.notes["junction_aprons"] = n_pad


def no_pass_mask(B, S, n, w, C, s, L, P):
    """v93: where the centre line of a two-way country road is solid (double): OSM overtaking=no, bends tighter than
    ~110 m radius (blind: wood / bank beside them) and crests (vertical radius < ~1500 m: sight distance < ~110 m).
    Runs are widened by 12 m, gaps shorter than 40 m closed, runs shorter than 25 m dropped. None = ordinary road."""
    if w.get("ovt") == "no":
        return np.ones(len(s), bool)
    import touge as TG
    k = np.abs(np.interp(s, L, TG.curvature(P))) > 1.0 / 110.0
    try:
        z = np.asarray(ribbon_z(B, S, C, w["prio"], own=n, C=C), float)
        h = 14
        zs = np.convolve(np.r_[np.full(6, z[0]), z, np.full(6, z[-1])], np.ones(13) / 13.0, mode="valid")
        if len(zs) > 2 * h + 2:
            k2 = np.zeros(len(zs))
            k2[h:-h] = (zs[2 * h:] - 2 * zs[h:-h] + zs[:-2 * h]) / float(h * h)
            k |= k2 < -1.0 / 1500.0
    except Exception:
        pass
    if not k.any():
        return None
    def grow(m, r):
        out = m.copy()
        for sh in range(1, r + 1):
            out[sh:] |= m[:-sh]
            out[:-sh] |= m[sh:]
        return out
    k = grow(k, 12)
    # close gaps < 40 m
    idx = np.nonzero(k)[0]
    for a, b in zip(idx[:-1], idx[1:]):
        if 1 < b - a <= 40:
            k[a:b] = True
    # drop runs < 25 m
    j = 0
    while j < len(k):
        if k[j]:
            e = j
            while e + 1 < len(k) and k[e + 1]:
                e += 1
            if e - j + 1 < 25:
                k[j:e + 1] = False
            j = e + 1
        else:
            j += 1
    return k if k.any() else None


def paint(B, S, near_loop, dash=3.0, gap=6.0):
    """road markings on the main streets and the roundabout rings as painted strips: edge lines, and the broken
    centre line on two-way main streets. They stop where another carriageway or a junction apron begins (the old
    lines baked into the asphalt texture ran straight across every junction and roundabout mouth)"""
    tables(S)
    n_m = 0.0
    rb_rings = {n_ for rb in S.get("rbs", ()) for n_ in rb["ring_ways"]}
    if S.get("rbs"):
        import roundabouts as RB_
    NETp = None
    if S.get("net") is not None:
        import roadnet as NETp
        import junctions as JN_
        line_own, _ = JN_.lines(S)
    import paint_plan as PPL_
    km_ = [0.0, 0.0, 0.0]
    for n, w in enumerate(S["ways"]):
        ring = bool(w.get("ring"))
        P = w["P"]
        if len(P) < 2 or n in rb_rings:
            continue
        # (Sport utca, Kossuth utca - Street View: two-lane town streets have the broken centre line too, no edge lines)
        Lw = float(np.hypot(*np.diff(P, axis=0).T).sum())
        # side streets: the broken centre line as well, wherever two cars can pass (5 m); country lanes edge lines too
        wide = w["cls"] in ("residential", "unclassified") and w["w"] >= 4.7 and not w.get("oneway") and Lw > 30.0
        lane = wide and w["cls"] == "unclassified" and not w.get("town")
        tg_ = bool(w.get("touge")) and w["w"] >= 4.7          # (the narrow forestry roads have no markings)
        if w.get("touge") and not tg_:
            continue
        if w.get("forest") or w.get("gravel"):
            continue                                       # forestry / gravel roads: no markings at all
        if not (ring or w["cls"] in MARKED or wide or tg_):
            continue
        lvl_ = PPL_.level(w) if PPL_.on() and not tg_ else 2   # v103: no lines where there are none in reality (paint_plan.py)
        km_[lvl_] += Lw / 1000.0
        if lvl_ == 0:
            continue
        dash_, gap_, solid_m = (dash, gap, 16.0) if (w["cls"] in MARKED or tg_) else (2.0, 4.0, 9.0)
        half = w["w"] / 2
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        s = np.r_[np.arange(0.0, L[-1], 1.0), L[-1]]
        C = np.c_[np.interp(s, L, P[:, 0]), np.interp(s, L, P[:, 1])]
        _, nrm = _frame(C)
        hv = np.full(len(s), half)                        # the carriageway's half width along it (tapers into a narrower street)
        for e_ in (0, 1):
            h_ = (S.get("narrow") or {}).get((n, e_)) if NETp is not None else None
            if h_ is not None:
                t_ = np.clip((s if e_ == 0 else s[-1] - s) / NETp.TAPER, 0.0, 1.0)
                hv = np.minimum(hv, h_ + (half - h_) * t_ * t_ * (3 - 2 * t_))
        import mainroads as MR_
        mr_ = MR_.on() and NETp is not None
        mid_ = np.zeros(len(s))                              # v102: the line between the directions slides over along a taper
        if mr_:
            hv = MR_.half_along(S, n, s)
            for n1_, e1_, n2_, e2_ in S.get("cont", ()):
                if n1_ == n and (n, e1_) in S.get("flare", {}):
                    to_ = _split_at(S["ways"][n2_]) * (1.0 if e1_ != e2_ else -1.0)
                    fl_ = S["flare"][(n, e1_)]
                    if to_ and abs(S["ways"][n2_]["w"] / 2 - fl_[0]) < 0.01:
                        t_ = np.clip((s if e1_ == 0 else s[-1] - s) / fl_[1], 0.0, 1.0)
                        mid_ = np.where(t_ < 1.0, to_ * (1 - t_ * t_ * (3 - 2 * t_)), mid_)
        lines = [] if lvl_ == 1 or (wide and not lane and not tg_ and w["cls"] not in MARKED) else [(-(half - 0.3), 0.15 if ring else 0.12, False), (half - 0.3, 0.15 if ring else 0.12, False)]
        nl_ = int(w.get("lanes") or 0)
        nop = None
        if not ring and not w.get("oneway"):
            if mr_ and nl_ >= 3:                           # v102: a solid line between the directions, broken ones between lanes
                sp0_ = _split_at(w)
                lines += [(sp0_, 0.12, False, True)] + [(-1.0 + 2.0 * k_ / nl_, 0.12, True, True) for k_ in range(1, nl_) if abs(-1.0 + 2.0 * k_ / nl_ - sp0_) > 0.05]
            elif nl_ == 3:                                   # 2+1: the line between the single lane and the pair
                lines += [(-1.0 / 3.0, 0.12, True, True), (1.0 / 3.0, 0.12, True, True)]
            elif nl_ >= 4:                                 # four lanes: solid centre line, broken lane lines
                lines += [(0.0, 0.12, False), (-0.5, 0.12, True, True), (0.5, 0.12, True, True)]
            else:
                lines.append((0.0, 0.12 if w["cls"] in MARKED or tg_ else 0.10, True))
                nop = None
                if w["cls"] in MARKED and lvl_ == 2 and not tg_ and not w.get("town") and not w.get("dual") and not w.get("gravel"):
                    try:
                        nop = no_pass_mask(B, S, n, w, C, s, L, P)
                    except Exception as e_:
                        print("[track] no-overtaking mask skipped:", e_)
                if nop is not None:
                    lines += [(-0.038, 0.11, False, True, "dbl"), (0.038, 0.11, False, True, "dbl")]
                    B.notes["no_overtaking_m"] = B.notes.get("no_overtaking_m", 0) + int(nop.sum())
        elif not ring and nl_ >= 2:                        # one carriageway of a dual road: its lane lines
            lines += [(-1.0 + 2.0 * k_ / nl_, 0.12, True, True) for k_ in range(1, nl_)]
        for ln_ in lines:
            off, wid, dashed = ln_[:3]
            inner = len(ln_) > 3
            if inner:
                Q = C + nrm * (off * (hv - 0.3))[:, None]
            else:
                Q = C + nrm * (off if off == 0.0 else np.sign(off) * (hv - 0.3)[:, None])
                if off == 0.0 and mid_.any():
                    Q = C + nrm * (mid_ * (hv - 0.3))[:, None]
            if NETp is not None:
                # on the one-piece surface: past lower streets - and side roads of its own class - a main road's lines run on,
                # its edge line as short dashes across their mouths; they end where a road over or across it runs, and the
                # edge line already where the corner into that one starts. The centre line is solid before such a place
                brk = other_cover(S, Q, line_own.get(n, {n}), 0.3, min_prio=w["prio"])
                brk |= near_loop(Q)[1] <= B.hw + 1.5
                if S.get("rbs"):
                    brk |= RB_.in_outline(S, Q)
                brk |= JN_.in_signals(S, C, n)
                for nd_, a_, b_ in S["line_corner"]:         # a sharp corner of the same street: JN.corner paints it
                    if n in (a_[0], b_[0]):
                        brk |= np.hypot(*(C - nd_).T) < JN_.CORNER
                ok = ~brk
                if off != 0.0 and not inner:
                    mouth = NETp.field_at(S, C + nrm * (math.copysign(1.0, off) * (hv + 0.75))[:, None]) < -0.1
                    grow = brk.copy()                        # mouths running into a break carry no dashes
                    for _ in range(40):
                        g2 = grow | (mouth & (np.r_[False, grow[:-1]] | np.r_[grow[1:], False]))
                        if (g2 == grow).all():
                            break
                        grow = g2
                    ok &= ~grow
                    ok &= ~mouth | ((np.arange(len(s)) % 3) < 2)
            else:
                ok = ~other_cover(S, Q, n, 0.3)
                ok &= near_loop(Q)[1] > B.hw + 1.5
                ok &= ~in_pads(S, Q)
                if S.get("rbs"):
                    ok &= ~RB_.in_outline(S, Q)              # the roundabout paints its own mouth
            if dashed:
                solid = np.zeros(len(s), bool)
                if NETp is not None and brk.any():
                    sb = s[brk]
                    solid = np.abs(s[:, None] - sb[None]).min(1) < solid_m
                if tg_:                                      # no overtaking in the bends
                    import touge as TG
                    solid |= np.abs(np.interp(s, L, TG.curvature(P))) > 1 / 70.0
                ok &= solid | ((s % (dash_ + gap_)) < dash_)
                if nop is not None and off == 0.0 and not inner:
                    ok &= ~nop                              # the double solid line takes over here
            if len(ln_) > 4 and ln_[4] == "dbl" and nop is not None:
                ok &= nop
            if w.get("dual"):                                # both sides of one road: where they still run in one another
                import dual as DU_
                da_, sp_ = DU_.across(Q)
                if inner:
                    ok = (near_loop(Q)[1] > B.hw + 1.5) & ((s % (dash_ + gap_)) < dash_) & (sp_ > 5.0)
                else:
                    t_0 = np.gradient(C, axis=0)
                    in_ = (t_0[:, 0] * nrm[:, 1] - t_0[:, 1] * nrm[:, 0]) * off > 0      # the left one: the median's side
                    ok = np.where(in_, (sp_ - w["w"] > 0.4) & (near_loop(Q)[1] > B.hw + 1.5), ok)
                    one = in_ & (sp_ - w["w"] <= 0.4)        # there the two inner edge lines are one line down the middle
                    if one.any() and DU_.side(w["id"]) < 0:
                        c_, _ = DU_.axis(Q)
                        Q = np.where(one[:, None], c_, Q)
                        ok = ok | one
            if NETp is not None:
                ok &= ~JN_.on_zebra(S, Q)
            if ok.sum() < 2:
                continue
            z = ribbon_z(B, S, Q, w["prio"], own=n, C=C) + 0.012
            V, F, UV = [], [], []
            for j in range(len(Q) - 1):
                if not (ok[j] and ok[j + 1]):
                    continue
                b0 = len(V)
                for jj in (j, j + 1):
                    a_ = Q[jj] - nrm[jj] * wid / 2
                    b_ = Q[jj] + nrm[jj] * wid / 2
                    V += [(a_[0], a_[1], z[jj]), (b_[0], b_[1], z[jj])]
                    UV += [(0.0, s[jj]), (1.0, s[jj])]
                F += [[b0, b0 + 2, b0 + 3], [b0, b0 + 3, b0 + 1]]
                n_m += s[j + 1] - s[j]
            if F:
                V, F = np.array(V), np.array(F)
                p0, p1, p2 = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
                dn = np.cross(p1 - p0, p2 - p0)[:, 2] < 0
                F[dn] = F[dn][:, [0, 2, 1]]
                B.g.add("det_paint", V, F, UV, "vis")
    if NETp is not None:
        n_c = 0.0
        for n, w in enumerate(S["ways"]):              # a cycle path right beside a carriageway: a solid line between them
            if w["cls"] != "cycleway" or len(w["P"]) < 4:
                continue
            P = w["P"]
            L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
            s = np.arange(0.0, L[-1], 1.0)
            C = np.c_[np.interp(s, L, P[:, 0]), np.interp(s, L, P[:, 1])]
            _, nrm = _frame(C)
            onr = other_cover(S, C, n, -0.2)
            for sd in (-1.0, 1.0):
                Q = C + nrm * sd * (w["w"] / 2)
                ok = other_cover(S, C + nrm * sd * (w["w"] / 2 + 0.7), n, 0.0) & ~onr & (NETp.field_at(S, Q) < -0.15)
                if S.get("rbs"):
                    ok &= ~RB_.in_outline(S, Q)
                ok &= np.convolve(ok, np.ones(7), mode="same") >= 6
                if ok.sum() < 6:
                    continue
                z = ribbon_z(B, S, Q, w["prio"], own=n, C=C) + 0.012
                V, F, UV = [], [], []
                for j in range(len(Q) - 1):
                    if ok[j] and ok[j + 1]:
                        b0 = len(V)
                        for jj in (j, j + 1):
                            a_, b_ = Q[jj] - nrm[jj] * 0.06, Q[jj] + nrm[jj] * 0.06
                            V += [(a_[0], a_[1], z[jj]), (b_[0], b_[1], z[jj])]
                            UV += [(0.0, s[jj]), (1.0, s[jj])]
                        F += [[b0, b0 + 2, b0 + 3], [b0, b0 + 3, b0 + 1]]
                        n_c += 1.0
                if F:
                    V, F = np.array(V), np.array(F)
                    dn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])[:, 2] < 0
                    F[dn] = F[dn][:, [0, 2, 1]]
                    B.g.add("det_paint", V, F, UV, "vis")
        B.notes["cycle_path_line_m"] = int(n_c)
        JN_.corners(B, S, near_loop)
    B.notes["street_marking_m"] = int(n_m)
    if PPL_.on():
        print("[track] painted lines: %.0f km of streets with none, %.0f km a centre line only, %.0f km all lines" % tuple(km_))


def _rural_trees(B, S, w, n, near_loop, every=11.0):
    """a country road inside the town's boundary (trackcfg "rural_ways"): trees along both sides, 4-9 m from the edge,
    not on another street, a building or the loop road"""
    rng = np.random.default_rng(int(w["id"]) % (2 ** 31))
    P = w["P"]
    tng, nrm = _frame(P)
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    half = w["w"] / 2
    k_n = 0
    for sd in (-1.0, 1.0):
        t = rng.uniform(0, every)
        while t < L[-1]:
            k = int(min(np.searchsorted(L, t), len(P) - 1))
            off = half + rng.uniform(4.0, 9.0)
            q = P[k] + nrm[k] * sd * off + tng[k] * rng.uniform(-2.0, 2.0)
            t += every * rng.uniform(0.6, 1.4)
            if other_cover(S, q[None], n, 2.5).any():
                continue
            if B.nearest(float(q[0]), float(q[1]))[1] < B.hw + 4.0:
                continue
            B.extra_trees.append((float(q[0]), float(q[1]), float(rng.uniform(0.65, 1.0))))
            k_n += 1
    B.notes["rural_road_trees"] = B.notes.get("rural_road_trees", 0) + k_n


TOWN_CLASSES = ("primary", "secondary", "tertiary", "unclassified", "residential", "living_street",
                "primary_link", "secondary_link", "tertiary_link")


def among_houses(B, P, reach=50.0, least=3):
    """which points of a country road run through a village: at least `least` buildings within `reach` m, on runs of 60 m"""
    H = getattr(B, "bld_xy", None)
    P = np.asarray(P, float)
    if H is None or not len(H):
        return np.zeros(len(P), bool)
    lo, hi = P.min(0) - reach, P.max(0) + reach
    H = H[((H > lo) & (H < hi)).all(1)]
    if len(H) < least:
        return np.zeros(len(P), bool)
    m = np.concatenate([(np.hypot(P[s:s + 2000, None, 0] - H[None, :, 0], P[s:s + 2000, None, 1] - H[None, :, 1]) < reach).sum(1)
                        for s in range(0, len(P), 2000)]) >= least
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    e = np.diff(np.r_[0, m.astype(int), 0])
    for a, b in zip(np.nonzero(e == 1)[0], np.nonzero(e == -1)[0]):
        if L[b - 1] - L[a] < min(60.0, 0.6 * L[-1]):
            m[a:b] = False
    return m


def furniture(B, S, near_loop, lamp_every=38.0, walk=True):
    """what every Hungarian village / town street has: concrete lamp-and-power poles along one side (lamps lit at
    night), and a concrete footpath behind a grass strip on both sides of the streets in the towns"""
    idx = Index(S)
    n_pole = n_walk = n_span = 0
    zb = float(B.c.get("base", 0.0))
    rb_rings_f = {n_ for rb in S.get("rbs", ()) for n_ in rb["ring_ways"]}
    import trackcfg as TCf_
    forest_ = set(TCf_.T.get("forest_roads") or ())
    rural_wood_ = bool((TCf_.T.get("wood_corridors") or {}).get("rural_streets"))
    if S.get("rbs"):
        import roundabouts as RB_
    net_ = S.get("net")
    if net_ is not None:
        import roadnet as NET_
        walk = False                                   # the network draws the footpaths round the corners
    poles_, links_ = [], set()
    for n, w in enumerate(S["ways"]):
        if w.get("rural") and not w.get("rural_notrees") and not rural_wood_ and len(w["P"]) >= 3:
            _rural_trees(B, S, w, n, near_loop)       # (with the tree cover's woods along them: no rows)
        if w.get("gravel") and w["id"] in forest_:
            continue                                   # a gravel forest track (the spoil heap): no lamps, no path
        in_vil = None
        if (w.get("touge") or w.get("rural")) and w["cls"] in TOWN_CLASSES and len(w["P"]) >= 3 and n not in rb_rings_f:
            in_vil = among_houses(B, w["P"])           # (v100: ten villages on the country roads had no lamp at all)
            if not in_vil.any():
                continue
        elif w["cls"] not in TOWN_CLASSES or len(w["P"]) < 3 or n in rb_rings_f:
            # (a roundabout ring: its footpath and poles would stand on the island; a country road has none)
            continue
        P = w["P"]
        tng, nrm = _frame(P)
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        half = w["w"] / 2
        side = 1.0 if (w["id"] % 2) else -1.0
        prev_pole = None
        # poles (collected first, drawn below once the lines between them are known)
        for t in np.arange(lamp_every * 0.5, L[-1], lamp_every):
            k = int(min(np.searchsorted(L, t), len(P) - 1))
            if in_vil is not None and not in_vil[k]:
                prev_pole = None
                continue
            # (behind the footpath, not in its middle)
            po = 1.4 if not w.get("town") or net_ is None else 2.3 if w["cls"] in MARKED else 2.65
            q = P[k] + nrm[k] * side * (half + po)
            if w.get("oneway") and hasattr(B, "in_median") and B.in_median(float(q[0]), float(q[1])):
                side = -side                           # v101: not between two carriageways: on the outer verge
                prev_pole = None
                q = P[k] + nrm[k] * side * (half + po)
                if B.in_median(float(q[0]), float(q[1])):
                    continue
            if idx.edge_dist(q[0], q[1]) < min(0.8, po - 0.15) or near_loop(q[None])[1][0] < B.hw + 2.0:
                continue
            if net_ is not None and NET_.field_at(S, q[None])[0] < min(0.8, po - 0.15):
                continue                               # in a junction's rounded corner
            if rb_rings_f and RB_.in_outline(S, q[None], margin=1.5)[0]:
                continue                               # not in a roundabout's mouth
            zg = B.ground(q[0], q[1])
            yaw = math.atan2(tng[k, 1], tng[k, 0])
            poles_.append((q.copy(), zg, nrm[k].copy(), yaw, side))
            # the overhead line to the previous pole of this street: three conductors on the cross arm, the black
            # bundle lower down (the poles stood unconnected)
            if prev_pole is not None and 20.0 < float(np.hypot(*(q - poles_[prev_pole][0]))) < 62.0:
                links_.add((prev_pole, len(poles_) - 1))
            prev_pole = len(poles_) - 1
        if not walk or in_vil is not None:
            continue
        # footpaths (towns only: within the town radius of a centre)
        if not w.get("town"):
            continue
        for sd in (-1.0, 1.0):
            V, F, UV = [], [], []
            for k in range(len(P)):
                for off in (half + 0.9, half + 2.3):
                    q = P[k] + nrm[k] * sd * off
                    V.append((q[0], q[1], max(B.ground(q[0], q[1]), float(w["z"][k]) - zb) + 0.07))
                    UV.append((off / 2.0, L[k] / 2.0))
            mids_ = np.array([(P[k] + P[k + 1]) / 2 + nrm[k] * sd * (half + 1.6) for k in range(len(P) - 1)])
            in_rb_ = RB_.in_outline(S, mids_, margin=1.5) if rb_rings_f else np.zeros(len(mids_), bool)
            for k in range(len(P) - 1):
                m = mids_[k]
                if idx.edge_dist(m[0], m[1]) < 0.9 or near_loop(m[None])[1][0] < B.hw + 2.5 or in_rb_[k]:
                    continue
                a, b, c, e = 2 * k, 2 * k + 1, 2 * k + 2, 2 * k + 3
                F += [[a, c, e], [a, e, b]]
            if F:
                V, F = np.array(V), np.array(F)
                p0, p1, p2 = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
                dn = np.cross(p1 - p0, p2 - p0)[:, 2] < 0
                F[dn] = F[dn][:, [0, 2, 1]]
                B.g.add("det_concrete", V, F, UV, "vis")
                n_walk += len(F) // 2
    # OSM cuts a street into many short ways, and each way's poles were joined only among themselves: a lone pole
    # on a short way, and the line broken where one way meets the next (Tosok, Csikolegelo: the driver). Ends of a
    # line (and lone poles) join the nearest pole within 55 m; a pole left without any line is not built.
    n_join = n_drop = 0
    if poles_:
        Q_ = np.array([p_[0] for p_ in poles_], float)
        deg_ = np.zeros(len(poles_), np.int64)
        for a_, b_ in links_:
            deg_[a_] += 1
            deg_[b_] += 1
        for i_ in np.argsort(deg_, kind="stable"):
            if deg_[i_] >= 2:
                continue
            d_ = np.hypot(Q_[:, 0] - Q_[i_, 0], Q_[:, 1] - Q_[i_, 1])
            d_[i_] = 1e9
            for j_ in np.argsort(d_)[:6]:
                if d_[j_] > 55.0:
                    break
                if d_[j_] < 6.0 or (min(i_, j_), max(i_, j_)) in links_ or (max(i_, j_), min(i_, j_)) in links_:
                    continue
                if deg_[j_] >= 3:
                    continue
                links_.add((int(min(i_, j_)), int(max(i_, j_))))
                deg_[i_] += 1
                deg_[j_] += 1
                n_join += 1
                break
        gone_ = set()
        for i_, (q, zg, nv, yaw, side) in enumerate(poles_):
            if deg_[i_] == 0:
                n_drop += 1
                continue
            if hasattr(B, "wire_blocked") and (not B.post_room(float(q[0]), float(q[1]), 8.6) or B.wire_blocked([(q[0], q[1], zg + 7.0)])):   # (v101: under a bridge, on a road)
                B.notes["poles_under_a_deck_dropped"] = B.notes.get("poles_under_a_deck_dropped", 0) + 1
                gone_.add(int(i_))
                continue
            B.__dict__.setdefault("_lamps", []).append((float(q[0]), float(q[1])))
            B.g.box("det_concrete", (q[0], q[1], zg - 0.4), (0.24, 0.18, 9.0), yaw=yaw, tile=2.7)
            B.g.box("det_metal", (q[0], q[1], zg + 8.1), (0.08, 1.6, 0.08), yaw=yaw, uv_full=True)   # cross arm
            arm_end = q - nv * side * 1.3
            B.g.box("det_metal", ((q[0] + arm_end[0]) / 2, (q[1] + arm_end[1]) / 2, zg + 6.6), (0.06, 1.3, 0.06),
                    yaw=yaw, uv_full=True)
            B.g.box("det_lamp", (arm_end[0], arm_end[1], zg + 6.45), (0.18, 0.45, 0.12), yaw=yaw, uv_full=True)
            n_pole += 1
        for a_, b_ in links_:
            if int(a_) in gone_ or int(b_) in gone_:            # (v101: no wire to a pole that is not built)
                continue
            n_span += _span(B, poles_[a_][:3], poles_[b_][:3])
    B.notes["street_poles"] = n_pole
    B.notes["street_pole_spans"] = n_span
    B.notes["street_pole_lines_joined"] = n_join
    B.notes["street_poles_alone_dropped"] = n_drop
    B.notes["footpath_m"] = int(n_walk * STEP)


def _span(B, a, b):
    """wires between two street poles: conductors at the cross arm's ends and middle (8.15 m), sagging 0.35 m, and
    the black low-voltage bundle at 7.2 m sagging 0.5 m"""
    (qa, za, na), (qb, zb, nb) = a, b
    if hasattr(B, "wire_blocked") and B.wire_blocked([(*(qa * (1 - f) + qb * f), (za + 7.2) * (1 - f) + (zb + 7.2) * f - 2 * f * (1 - f))
                                                      for f in np.linspace(0, 1, 41)]):
        B.notes["wire_spans_under_a_deck_dropped"] = B.notes.get("wire_spans_under_a_deck_dropped", 0) + 1
        return 0                                       # (v101: not strung through the loop's own bridge)
    for off, h, sag, r in ((-0.6, 8.15, 0.35, 0.011), (0.0, 8.2, 0.35, 0.011), (0.6, 8.15, 0.35, 0.011), (0.12, 7.2, 0.5, 0.02)):
        pa = qa + na * off
        pb = qb + nb * off
        pts = []
        for f in np.linspace(0, 1, 5):
            p = pa * (1 - f) + pb * f
            pts.append((float(p[0]), float(p[1]), float((za + h) * (1 - f) + (zb + h) * f - 4 * sag * f * (1 - f))))
        B.g.tube("det_wire", pts, r, sides=3)
    return 1


# ------------------------------------------------------------------ dual carriageways
def medians(S, max_gap=32.0):
    """the median strips of the dual carriageways (two one-way primary / trunk ways running side by side the opposite
    way: road 8 at Herend, the driver v79: "a guardrail in the middle there, not trees") -> S["medians"]:
    [(M (n, 2) mid line, gap (n,) m between the asphalt edges)]. Cached in S."""
    if "medians" in S:
        return S["medians"]
    ways = S["ways"]
    cand = [n for n, w in enumerate(ways) if w.get("oneway") and not w.get("ring")
            and w["cls"] in ("primary", "trunk", "secondary") and len(w["P"]) >= 3]
    out = []
    if len(cand) < 2:
        S["medians"] = out
        return out
    Ps, Ts, Ws, Ns = [], [], [], []
    for n in cand:
        P = np.asarray(ways[n]["P"], float)
        t, _ = _frame(P)
        Ps.append(P); Ts.append(t); Ws.append(np.full(len(P), ways[n]["w"])); Ns.append(np.full(len(P), n))
    AP, AT, AW, AN = np.vstack(Ps), np.vstack(Ts), np.concatenate(Ws), np.concatenate(Ns)
    for a in cand:
        P = np.asarray(ways[a]["P"], float)
        t, _ = _frame(P)
        mids, gaps = [], []
        for i in range(len(P)):
            d = np.hypot(AP[:, 0] - P[i, 0], AP[:, 1] - P[i, 1])
            ok = (AN != a) & (d < max_gap) & ((AT @ t[i]) < -0.8) & (AN > a)      # each pair once
            if not ok.any():
                mids.append(None); gaps.append(0.0)
                continue
            j = np.nonzero(ok)[0][np.argmin(d[ok])]
            g = d[j] - (ways[a]["w"] + AW[j]) / 2
            if g < 0.8:
                mids.append(None); gaps.append(0.0)
                continue
            mids.append((P[i] + AP[j]) / 2); gaps.append(g)
        k = 0
        while k < len(mids):                               # runs of 5+ samples beside the other carriageway
            if mids[k] is None:
                k += 1
                continue
            j = k
            while j + 1 < len(mids) and mids[j + 1] is not None:
                j += 1
            if j - k >= 4:
                out.append((np.array(mids[k:j + 1]), np.array(gaps[k:j + 1])))
            k = j + 1
    S["medians"] = out
    return out


def dual_medians(S, step=2.0):
    """v101: the median strips along the dual.json axes (cache_shared/dual.json) wherever a dual street of this map runs
    beside them: [(n, 3) x, y, gap m]. medians() pairs two one-way streets only; where the loop road is the other side
    (Veszprem: the loop on road 8's south carriageway east of Marko) the junction curves of the road network paved the
    3 m median and the axis guardrail stood on asphalt. Cached in S."""
    if "dual_medians" in S:
        return S["dual_medians"]
    out = []
    A = [np.asarray(w["P"], float) for w in S["ways"] if w.get("dual") and len(w["P"])]
    if A:
        import dual as DU
        A = np.vstack(A)
        for c in DU.corridors():
            s = np.arange(0.0, c["L"][-1], step)
            C = DU._pos(c, s, np.zeros(len(s)))
            g = np.interp(s, c["L"], c["sep"]) - DU.W
            k = (g > 0.8) & (DU._ease(c, s) > 0.99)
            k &= ((C[:, 0] > A[:, 0].min() - 30) & (C[:, 0] < A[:, 0].max() + 30) & (C[:, 1] > A[:, 1].min() - 30) &
                  (C[:, 1] < A[:, 1].max() + 30))
            for i in np.nonzero(k)[0]:                     # beside a dual street of this map
                k[i] = bool((np.hypot(A[:, 0] - C[i, 0], A[:, 1] - C[i, 1]) < 12.0).any())
            if k.any():
                out.append(np.c_[C[k], g[k]])
    S["dual_medians"] = out
    return out


def in_median(S, Q, margin=0.3):
    """points (n, 2) inside a dual carriageway's median strip"""
    Q = np.asarray(Q, float).reshape(-1, 2)
    res = np.zeros(len(Q), bool)
    for D in dual_medians(S):                              # v101: also where the loop road is the other side
        x0, y0 = D[:, :2].min(0) - 10
        x1, y1 = D[:, :2].max(0) + 10
        for i in np.nonzero((Q[:, 0] > x0) & (Q[:, 0] < x1) & (Q[:, 1] > y0) & (Q[:, 1] < y1))[0]:
            d = np.hypot(D[:, 0] - Q[i, 0], D[:, 1] - Q[i, 1])
            k = int(np.argmin(d))
            if d[k] < D[k, 2] / 2 + margin:
                res[i] = True
    for M, g in medians(S):
        x0, y0 = M.min(0) - 20
        x1, y1 = M.max(0) + 20
        sel = np.nonzero((Q[:, 0] > x0) & (Q[:, 0] < x1) & (Q[:, 1] > y0) & (Q[:, 1] < y1))[0]
        for i in sel:
            d = np.hypot(M[:, 0] - Q[i, 0], M[:, 1] - Q[i, 1])
            k = int(np.argmin(d))
            if d[k] < g[k] / 2 + margin and d[k] < 6.0 + g[k] / 2:
                res[i] = True
    return res


def median_rails(B, S):
    """a double-sided W-beam guardrail down the middle of each median strip"""
    import touge as TG
    import dual as DU
    n_m, mine = DU.rails(B, S, TG._rail)                   # (the long dual roads: straight down their axis)
    for M, g in medians(S):
        if mine(M[len(M) // 2]):
            continue
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(M, axis=0).T))]
        if L[-1] < 20.0:
            continue
        s = np.arange(0.0, L[-1], 4.0)
        C = np.c_[np.interp(s, L, M[:, 0]), np.interp(s, L, M[:, 1])]
        for _ in range(3):                                 # smooth the mid line a little
            C[1:-1] = 0.25 * C[:-2] + 0.5 * C[1:-1] + 0.25 * C[2:]
        _, nrm = _frame(C)
        n_m += TG._rail(B, S, C, nrm)
    B.notes["median_guardrail_m"] = int(n_m)


def country_guardrails(B, S, r_max=130.0, drop_min=1.6, min_len=24.0):
    """W-beam guardrails on the country roads where Hungarian roads have them (Mapillary along 7308 / 73115 / road 8,
    the driver v80): the outside of the sharper bends (radius < r_max m) and where the ground falls away beside the
    road (an embankment more than drop_min m high within 4 m of the edge)"""
    import touge as TG
    import dual as DU
    n_m = 0.0
    for w in S["ways"]:
        if not w.get("rural") or w["cls"] not in ("primary", "secondary", "tertiary", "unclassified") or len(w["P"]) < 6:
            continue
        if w.get("gravel") or w["w"] < 4.6:
            continue
        P = np.asarray(w["P"], float)
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        if L[-1] < min_len:
            continue
        s = np.arange(0.0, L[-1], 2.0)
        C = np.c_[np.interp(s, L, P[:, 0]), np.interp(s, L, P[:, 1])]
        if len(C) < 6:
            continue
        tng, nrm = _frame(C)
        ang = np.unwrap(np.arctan2(tng[:, 1], tng[:, 0]))
        curv = np.gradient(ang) / 2.0
        k = 5
        curv = np.convolve(curv, np.ones(k) / k, mode="same")
        half = w["w"] / 2
        zr = np.array([B.ground(float(q[0]), float(q[1])) for q in C])
        for side in (1.0, -1.0):
            edge = C + nrm * side * (half + 0.9)
            far = C + nrm * side * (half + 4.0)
            zf = np.array([B.ground(float(q[0]), float(q[1])) for q in far])
            outer = (-side * curv) > (1.0 / r_max)              # the outside of the bend is this side
            bank = (zr - zf) > drop_min
            want = outer | bank
            if w.get("dual"):                                   # one long rail, not a dozen short ones
                h_ = np.nonzero(want)[0]
                for a_, b_ in zip(h_[:-1], h_[1:]):
                    if b_ - a_ < 30:
                        want[a_:b_] = True
            # runs, grown 8 m at both ends, at least min_len
            i = 0
            while i < len(want):
                if not want[i]:
                    i += 1
                    continue
                j = i
                while j + 1 < len(want) and want[j + 1]:
                    j += 1
                a, b = max(0, i - 4), min(len(want) - 1, j + 4)
                if (b - a) * 2.0 >= min_len:
                    Q = edge[a:b + 1]
                    clear = np.array([B.sidx.edge_dist(float(q[0]), float(q[1])) > 0.5 for q in Q])
                    zq = None
                    if w.get("dual"):                           # its own guardrail stands in the median; the road's height
                        clear &= ~in_median(S, Q)
                        zq = DU.road_z(B, Q)
                    u = 0                                       # broken where a side road joins
                    while u < len(Q):
                        if not clear[u]:
                            u += 1
                            continue
                        v = u
                        while v + 1 < len(Q) and clear[v + 1]:
                            v += 1
                        if (v - u) * 2.0 >= 12.0:
                            n_m += TG._rail(B, S, Q[u:v + 1], nrm[a + u:a + v + 1] * side,
                                            None if zq is None else zq[u:v + 1])
                        u = v + 1
                i = j + 1
    B.notes["country_guardrail_m"] = int(n_m)


def _walk_street(B, S, a, b, step=3.0):
    """the street line from point a to point b (local), following the nearest street samples - for laying a
    surveyed guardrail along the real road. -> (C (n, 2) centre line, hw (n,)) or None"""
    idx = getattr(B, "sidx", None) or Index(S)
    k, d = idx.query(float(a[0]), float(a[1]), 3)
    if k is None or d > 25.0:
        return None
    straight = float(np.hypot(*(np.asarray(b) - a)))
    C, H = [], []
    p = np.asarray(a, float)
    prev = (np.asarray(b) - p) / max(straight, 1e-9)
    walked = 0.0
    while walked < straight * 1.6 + 60.0:
        k, d = idx.query(float(p[0]), float(p[1]), 3)
        if k is None or d > 30.0:
            break
        q = np.array([S["sx"][k], S["sy"][k]])
        k0, k1 = max(k - 1, 0), min(k + 1, len(S["sx"]) - 1)
        if S["swid"][k0] != S["swid"][k]:
            k0 = k
        if S["swid"][k1] != S["swid"][k]:
            k1 = k
        t = np.array([S["sx"][k1] - S["sx"][k0], S["sy"][k1] - S["sy"][k0]])
        if np.hypot(*t) < 1e-6:
            t = prev
        t = t / max(np.hypot(*t), 1e-9)
        if t @ prev < 0:
            t = -t
        C.append(q)
        H.append(float(S["shw"][k]))
        if np.hypot(*(q - b)) < step * 1.5:
            break
        p = q + t * step
        prev = t
        walked += step
    if len(C) < 3 or np.hypot(*(C[-1] - np.asarray(b))) > 30.0:
        return None
    return np.array(C), np.array(H)


def survey_guardrails(B, S, segs):
    """the W-beam guardrails where they really stand (Mapillary / Street View survey of the open roads:
    cache_ajka/mly_open_guardrails_visual.json, session mly-objektumok): [(a (x, y), b (x, y), side 'bal'/'jobb')],
    side as seen travelling from a to b. A rail already in a dual road's median is not doubled."""
    import touge as TG
    import dual as DU
    n_m, n_s = 0.0, 0
    for a, b, side in segs:
        r = _walk_street(B, S, np.asarray(a, float), np.asarray(b, float))
        if r is None:
            continue
        C, H = r
        zq = DU.road_z(B, C)
        for _ in range(2 if zq is None else 12):
            C[1:-1] = 0.25 * C[:-2] + 0.5 * C[1:-1] + 0.25 * C[2:]
        zq = DU.road_z(B, C)
        tng, nrm = _frame(C)                               # nrm: left of the travel direction a -> b
        sg = 1.0 if side == "bal" else -1.0
        Q = C + nrm * sg * (H[:, None] + 0.75)
        if in_median(S, Q[len(Q) // 2][None])[0]:
            continue
        clear = np.array([B.sidx.edge_dist(float(q[0]), float(q[1])) > 0.4 for q in Q])
        u = 0
        while u < len(Q):
            if not clear[u]:
                u += 1
                continue
            v = u
            while v + 1 < len(Q) and clear[v + 1]:
                v += 1
            if v - u >= 3:
                n_m += TG._rail(B, S, Q[u:v + 1], nrm[u:v + 1] * sg, None if zq is None else zq[u:v + 1])
            u = v + 1
        n_s += 1
    B.notes["survey_guardrail_m"] = int(n_m)
    B.notes["survey_guardrail_runs"] = n_s
