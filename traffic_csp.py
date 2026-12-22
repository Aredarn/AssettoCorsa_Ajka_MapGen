"""
traffic_csp.py - traffic.json for Custom Shaders Patch's Traffic mode (the "Traffic planner" tool in Objects
Inspector), written from the open-world street network and the loop road.

Format (extension/lua/tools/csp-traffic-tool, EditorMain:serializeData): {lanes, intersections, areas, rules}
  lane          {name, id, loop, role, priorityOffset, points [[x, y, z] AC world], params}; one-way, drives along
                the point order; the game resamples it every 3 m and drops it onto the road by ray-cast (+-2 m)
  intersection  {name, id, points [[x, y, z]] polygon}: lanes entering / leaving the polygon are linked there
                (turns, priorities and right-of-way are worked out by the simulation)
  rules         laneRoles [{name, priority, speedLimit}] (role = 1-based index)
Saved as "traffic.json" next to surfaces.ini (every layout's data folder). Hungary drives on the right.
"""
import json
import math
import os

import numpy as np

ROLES = [dict(name="Service road", priority=-8, speedLimit=25),
         dict(name="Residential street", priority=-4, speedLimit=40),
         dict(name="Town main road", priority=0, speedLimit=50),
         dict(name="Country road", priority=4, speedLimit=90)]
MAIN = ("primary", "secondary", "tertiary", "primary_link", "secondary_link", "tertiary_link")


def _ac(P, z):
    """scene (x, y, z) -> AC world [x, z, -y]"""
    return [[round(float(a), 2), round(float(c), 2), round(float(-b), 2)] for (a, b), c in zip(P, z)]


def _octagon(c, R, z):
    a = np.linspace(0, 2 * math.pi, 8, endpoint=False) + math.pi / 8
    return [[round(float(c[0] + R * math.cos(t)), 2), round(float(z), 2), round(float(-(c[1] + R * math.sin(t))), 2)]
            for t in a]


def _chains(S):
    """ways joined where one runs on as the next (OSM splits streets anywhere): [(way, reversed)] lists, closed flag"""
    ways = S["ways"]
    nxt = {}
    for n1, e1, n2, e2 in S.get("cont", ()):
        w1, w2 = ways[n1], ways[n2]
        if bool(w1.get("oneway")) != bool(w2.get("oneway")) or w1.get("ring") != w2.get("ring"):
            continue
        if w1.get("oneway") and e1 == e2:
            continue                                   # two one-ways nose to nose: not one street
        nxt.setdefault((n1, e1), (n2, e2))
    used = {n for n, w in enumerate(ways) if w.get("aux")}      # (v102: a turning lane beside a dual carriageway is no road of its own)
    out = []

    def walk(n, rev):
        seq = []
        while n not in used:
            used.add(n)
            seq.append((n, rev))
            tail = 0 if rev else 1                     # the end we leave through
            nb = nxt.get((n, tail))
            if nb is None:
                break
            n2, e2 = nb
            rev = e2 == 1                              # entering n2 at its end -> walk it backwards
            n = n2
        return seq
    # start at a free end (one-ways only at their first point, so the lane runs their way)
    for n, w in enumerate(ways):
        if n in used:
            continue
        if (n, 0) not in nxt:
            out.append(walk(n, False))
        elif (n, 1) not in nxt and not w.get("oneway"):
            out.append(walk(n, True))
    for n in range(len(ways)):                         # what is left: closed chains (whole roundabouts, blocks)
        if n not in used:
            out.append(walk(n, False))
    res = []
    for seq in out:
        pts = []
        for n, rev in seq:
            P = ways[n]["P"][::-1] if rev else ways[n]["P"]
            pts.append(P if not pts else P[1:])
        P = np.vstack(pts)
        closed = len(P) > 3 and math.hypot(*(P[0] - P[-1])) < 1.0
        res.append((seq, P, closed))
    return res


def _offset(P, off):
    d = np.gradient(P, axis=0)
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
    right = np.c_[d[:, 1], -d[:, 0]]
    off = np.asarray(off, float)
    return P + right * (off[:, None] if off.ndim else off)


def _thin(P, keep_every=2):
    idx = sorted(set(range(0, len(P), keep_every)) | {len(P) - 1})
    return P[idx]


def write(path_list, S, loop, surf_z, log=print):
    """path_list: traffic.json paths to write (one per layout). S: streets (streets.prepare + solve_heights).
    loop: dict(x, y, z (scene heights), hw (per sample), cap (speed limit m/s per sample)).
    surf_z(P) -> scene heights of the street surface at P (streets.ribbon_z without prio)."""
    import streets as ST
    import bridges_auto as BA
    if S and S.get("ways"):
        S = BA.with_decks(S)                                # (a lane runs on over a bridge)
    lanes, inters = [], []
    lid = [0]

    def lane(name, P, z, role, prio_off=0, loop_=False):
        if len(P) < (3 if loop_ else 2):
            return
        lid[0] += 1
        lanes.append(dict(name=name, id=lid[0], loop=bool(loop_), role=int(role), priorityOffset=int(prio_off),
                          points=_ac(P, z), params={}))

    # ---------------------------------------------------------------- the loop road, both directions, by speed zone
    lx, ly, lz, lhw, cap = loop["x"], loop["y"], loop["z"], loop["hw"], loop["cap"]
    N = len(lx)
    L = np.r_[0, np.cumsum(np.hypot(np.diff(lx), np.diff(ly)))]
    town = cap < 60 / 3.6
    ext = max(1, int(round(4.0 / max(float(L[-1]) / N, 0.1))))
    junction_pts = []                                   # (centre, radius, z)
    # where the loop runs round a roundabout the ring lane takes over: the loop's lanes end on the approach, 2 m
    # short of the ring's centre line, inside the mouth junction
    rbs = list((S or {}).get("rbs") or ())
    lane_ok = np.ones(N, bool)
    for rb in rbs:
        run = rb.get("loop_run")
        if run is not None and len(run):
            d = np.hypot(lx[run] - rb["c"][0], ly[run] - rb["c"][1])
            lane_ok[run[d <= rb["R"] + 2.0]] = False
    zone_cut = set(np.nonzero((town != np.roll(town, 1)) & lane_ok & np.roll(lane_ok, 1))[0].tolist())
    starts = sorted(zone_cut | set(np.nonzero(lane_ok & ~np.roll(lane_ok, 1))[0].tolist())) or [0]
    pieces, cur = [], []
    for t in range(N):
        i = (starts[0] + t) % N
        if not lane_ok[i]:
            if cur:
                pieces.append(cur)
            cur = []
            continue
        if cur and i in zone_cut:
            pieces.append(cur)
            cur = []
        cur.append(i)
    if cur:
        pieces.append(cur)
    for sd, name in ((1, "Loop"), (-1, "Loop back")):
        for pc in pieces:
            ii = np.array(pc)
            if ii[0] in zone_cut:                       # ~4 m on into the speed-zone junction at both ends
                ii = np.r_[(ii[0] - np.arange(ext, 0, -1)) % N, ii]
            if (pc[-1] + 1) % N in zone_cut:
                ii = np.r_[ii, (pc[-1] + 1 + np.arange(ext)) % N]
            if len(ii) < 2:
                continue
            P = np.c_[lx[ii], ly[ii]]
            if sd < 0:
                P = P[::-1]
                ii = ii[::-1]
            Pl = _offset(P, 0.5 * lhw[ii])
            sel = np.r_[np.arange(0, len(ii), 3), len(ii) - 1]
            role = 3 if town[ii[len(ii) // 2]] else 4
            lane("%s %d" % (name, int(ii[0])), Pl[sel], lz[ii][sel] + 0.05, role, 3 if role == 3 else 0)
    for a in zone_cut:
        junction_pts.append((np.array([lx[a], ly[a]]), float(lhw[a]) + 6.0, float(lz[a])))
    # roundabouts: one ring lane each (counter-clockwise, priority over the arms), a junction at every mouth
    for rb in rbs:
        c, R = rb["c"], rb["R"]
        m = max(12, int(2 * math.pi * R / 4.0))
        t = np.linspace(0, 2 * math.pi, m, endpoint=False)
        P = c + R * np.c_[np.cos(t), np.sin(t)]
        lane("Roundabout %d" % rb["id"], P, surf_z(P), 3, 2, True)
        for a in rb["arms"]:
            p = c + R * np.array([math.cos(a["th"]), math.sin(a["th"])])
            junction_pts.append((p, 5.5, float(surf_z(p[None])[0])))
    # ---------------------------------------------------------------- streets
    n_st = 0
    if S and S.get("ways"):
        ST.tables(S)
        rb_rings = {n_ for rb in rbs for n_ in rb["ring_ways"]}
        for seq, P, closed in _chains(S):
            if any(n_ in rb_rings for n_, _ in seq):
                continue                                # the roundabout's own ring lane runs there
            w0 = S["ways"][seq[0][0]]
            cls = w0["cls"]
            if cls == "cycleway":
                continue                                # no cars there
            role = 3 if (cls in MAIN or w0.get("ring")) else 1 if cls in ("service", "living_street", "pedestrian") else 2
            if cls in MAIN and not w0.get("town") and not w0.get("ring"):
                role = 4                                # v97: open country main roads: country-road speed (90), slowing to the
                                                        # village speed where the way is inside a village (town flag)
            elif cls in ("residential", "unclassified", "tertiary") and w0.get("town"):
                role = 2                                # v97: village streets: 40 km/h
            prio_off = 2 if w0.get("ring") else 0
            nm = w0.get("name") or cls
            half = w0["w"] / 2
            Pt = _thin(P, 2) if not closed else _thin(P[:-1], 2)
            if w0.get("oneway") or w0.get("ring"):
                lane(nm, Pt, BA.lane_z(S, seq, Pt, surf_z, loop.get("base", 0.0)), role, prio_off, closed)
                n_st += 1
            else:
                Pr = _offset(Pt, half * 0.5)
                lane(nm, Pr, BA.lane_z(S, seq, Pr, surf_z, loop.get("base", 0.0)), role, prio_off, closed)
                Pb = _offset(Pt[::-1], half * 0.5)
                lane(nm + " (back)", Pb, BA.lane_z(S, seq, Pb, surf_z, loop.get("base", 0.0)), role, prio_off, closed)
                n_st += 2
        # junctions: street ends on another street / the loop road, and streets crossing
        sx, sy, shw, swid = S["sx"], S["sy"], S["shw"], S["swid"]
        chain_of = {}
        for ci, (seq, P, closed) in enumerate(_chains(S)):
            for n, _ in seq:
                chain_of[n] = ci
        G = ST._grid(S)
        off = np.cumsum([0] + [len(w["P"]) for w in S["ways"]])
        for n, w in enumerate(S["ways"]):
            for e, k in ((0, off[n]), (1, off[n + 1] - 1)):
                if not w["term"][e] or w["cls"] == "cycleway":
                    continue
                p = np.array([sx[k], sy[k]])
                il, dl = loop["near"](p[None])
                if dl[0] < float(lhw[il[0]]) + 2.5:
                    c = np.array([lx[il[0]], ly[il[0]]])
                    junction_pts.append((c, float(lhw[il[0]]) + max(half_w(w), 2.0) + 3.0, float(lz[il[0]])))
                    continue
                qi, gi = ST._pairs(G, p[None])
                if not len(qi):
                    continue
                kk = G["seg"][gi]
                d = np.hypot(sx[kk] - p[0], sy[kk] - p[1])
                hit = (swid[kk] != n) & (d < shw[kk] + 3.5)
                hit &= np.array([chain_of.get(int(swid[q]), -1) != chain_of.get(n, -2) for q in kk], bool)
                if hit.any():
                    R = max(float(shw[kk][hit].max()), half_w(w)) + 3.0
                    junction_pts.append((p, R, float(surf_z(p[None])[0])))
        # crossings: two chains running through each other
        for pad in S.get("pads") or ():
            c = pad.mean(0)
            R = float(np.hypot(*(pad - c).T).max())
            junction_pts.append((c, min(R, 12.0), float(surf_z(c[None])[0])))
    J = _merge_circles(junction_pts)
    for j, (c, R, z) in enumerate(J):
        inters.append(dict(name="J%d" % (j + 1), id=j + 1, points=_octagon(c, R, z + 0.1)))
    data = dict(lanes=lanes, intersections=inters, areas=[], rules=dict(laneRoles=ROLES))
    txt = json.dumps(data, separators=(",", ":"))
    for pth in path_list:
        os.makedirs(os.path.dirname(pth), exist_ok=True)
        with open(pth, "w", encoding="utf-8") as f:
            f.write(txt)
    log("CSP traffic: %d lanes (%d on the streets), %d intersections, %.1f MB per layout" % (
        len(lanes), n_st, len(inters), len(txt) / 1e6))
    return len(lanes), len(inters)


def half_w(w):
    return float(w["w"]) / 2


def _merge_circles(J, passes=4, cap=30.0):
    """junction circles (centre, radius, z) that overlap become one (an intersection polygon may not overlap another)"""
    J = [(np.asarray(c, float), float(R), float(z)) for c, R, z in J]
    for _ in range(passes):
        if not J:
            break
        n = len(J)
        par = list(range(n))

        def find(i):
            while par[i] != i:
                par[i] = par[par[i]]
                i = par[i]
            return i
        cell = {}
        for i, (c, R, z) in enumerate(J):
            cell.setdefault((int(c[0] // 60), int(c[1] // 60)), []).append(i)
        changed = False
        for i, (c, R, z) in enumerate(J):
            cx, cy = int(c[0] // 60), int(c[1] // 60)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for j in cell.get((cx + dx, cy + dy), ()):
                        if j > i and math.hypot(*(c - J[j][0])) < R + J[j][1] + 1.0:
                            a, b = find(i), find(j)
                            if a != b:
                                par[b] = a
                                changed = True
        if not changed:
            break
        groups = {}
        for i in range(n):
            groups.setdefault(find(i), []).append(J[i])
        out = []
        for g in groups.values():
            if len(g) == 1:
                out.append(g[0])
                continue
            wts = np.array([R * R for _, R, _ in g])
            C = np.array([c for c, _, _ in g])
            cn = (C * wts[:, None]).sum(0) / wts.sum()
            R = max(float(np.hypot(*(cn - c))) + Rr for c, Rr, _ in g)
            z = float(sum(zz * ww for (_, _, zz), ww in zip(g, wts)) / wts.sum())
            out.append((cn, min(R, cap), z))
        J = out
    return J
