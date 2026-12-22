"""
mainroads.py (v102) - main roads built like main roads. Used where trackcfg has main_roads=True (Veszprem).

  heights(S, zfun, ...)   one long, engineered height line per main road (the user, v101: a 9 m drop beside the viaduct by the theatre, a hump in the
                          road 8 / 77 junction). The LiDAR ground comes in 25 m squares: a street on a narrow bank over a side valley, or on a bridge's
                          approach, has the valley's bottom under it there. Such dips (deep and short, both sides steeper than a main road ever is) are
                          left out and bridged; the rest is smoothed over the WHOLE road, not piece by piece between two OSM nodes.
  sections(ways)          lanes: a two-way piece without a lane count is as wide as its neighbours of the same road
  flares(S)               where the number of lanes changes the wider cross-section keeps its full width and the narrower one opens over a proper
                          taper (1:20) - it was the wide one, pinched over 14 m
  extra_lanes(ways)       turning / merging lanes beside a dual carriageway: a lane of its own at the edge, 60 m ramps
"""
import math
import os

import numpy as np

import trackcfg as TC

MAIN = ("motorway", "trunk", "primary", "secondary", "tertiary")
RANK = {"motorway": 5, "trunk": 5, "primary": 4, "secondary": 3, "tertiary": 2}
CHORD = 140.0          # m: a dip shorter than this between two banks ...
SIDE = 0.06            # ... whose sides are steeper than this is no road
SMOOTH_M = {4: 45.0, 5: 45.0, 3: 30.0, 2: 24.0}
TAPER_PER_M = 20.0     # m of taper for every metre the carriageway's half gets wider


def on():
    return bool(TC.T.get("main_roads"))


def _arc(P):
    return np.r_[0.0, np.cumsum(np.hypot(*np.diff(np.asarray(P, float), axis=0).T))]


def chains(S, ok):
    """the ways n with ok(n) strung together where one runs on as the next: [[(way, reversed), ...], ...]"""
    ways = S["ways"]
    nb = {}
    for n1, e1, n2, e2 in S.get("cont", ()):
        if ok(n1) and ok(n2) and n1 != n2:
            a = ways[n1]["P"][1] - ways[n1]["P"][0] if e1 == 0 else ways[n1]["P"][-2] - ways[n1]["P"][-1]
            b = ways[n2]["P"][1] - ways[n2]["P"][0] if e2 == 0 else ways[n2]["P"][-2] - ways[n2]["P"][-1]
            c = -float(np.dot(a, b)) / max(np.hypot(*a) * np.hypot(*b), 1e-9)
            c += 0.5 * (ways[n1].get("ref") == ways[n2].get("ref") and bool(ways[n1].get("ref"))) + 0.25 * (ways[n1]["cls"] == ways[n2]["cls"])
            nb.setdefault((n1, e1), []).append((c, n2, e2))
    # over a deck of its own (bridges_auto cut it out of the way): from the piece before it to the piece behind it
    for d in S.get("decks") or ():
        D = np.asarray(d["P"], float)
        ends = []
        for p, u in ((D[0], D[0] - D[-1]), (D[-1], D[-1] - D[0])):
            u = u / max(float(np.hypot(*u)), 1e-9)
            best = None
            for n in range(len(ways)):
                if not ok(n):
                    continue
                for e in (0, 1):
                    q = ways[n]["P"][0 if e == 0 else -1]
                    if abs(q[0] - p[0]) + abs(q[1] - p[1]) > 4.0:
                        continue
                    v = (ways[n]["P"][1] if e == 0 else ways[n]["P"][-2]) - q
                    c = float(v @ u) / max(float(np.hypot(*v)), 1e-9)
                    if c > 0.6 and (best is None or c > best[0]):
                        best = (c, n, e)
            ends.append(best)
        if None not in ends and ends[0][1] != ends[1][1]:
            nb.setdefault((ends[0][1], ends[0][2]), []).append((3.0, ends[1][1], ends[1][2]))
    link, used = {}, set()
    for c, n1, e1, n2, e2 in sorted(((c, n1, e1, n2, e2) for (n1, e1), L in nb.items() for c, n2, e2 in L), reverse=True):
        if (n1, e1) in link or (n2, e2) in link:
            continue
        link[(n1, e1)], link[(n2, e2)] = (n2, e2), (n1, e1)
    out = []
    starts = [(n, e) for n in range(len(ways)) if ok(n) for e in (0, 1) if (n, e) not in link] + [(n, 0) for n in range(len(ways)) if ok(n)]
    for n, e in starts:
        if n in used:
            continue
        seq = []
        while n not in used:
            used.add(n)
            seq.append((n, e == 1))
            q = link.get((n, 1 - e))
            if q is None:
                break
            n, e = q
        out.append(seq)
    return out


def _dips(s, d, bad, keepout, SIDE=SIDE):
    """samples in a dip that no main road has: under the chord between two points of the line at most CHORD apart (bridged pieces do not
    count), with both sides steeper than SIDE. -> (mask, the chord's height)"""
    n = len(s)
    good = ~bad
    # the length without what is a bridge anyway
    ds = np.diff(s, prepend=s[0])
    t = np.cumsum(np.where(bad, 0.0, ds))
    top = np.full(n, -1e9)
    g = np.nonzero(good)[0]
    for i in g:
        j = g[(g > i + 1) & (t[g] - t[i] <= CHORD)]
        if not len(j):
            continue
        # per far end: the chord over everything between
        for q in j[:: max(1, len(j) // 25)]:
            k = np.arange(i, q + 1)
            c = d[i] + (d[q] - d[i]) * (s[k] - s[i]) / max(s[q] - s[i], 1e-6)
            top[k] = np.maximum(top[k], c)
    top = np.maximum(top, np.where(good, d, -1e9))
    dep = np.where(top > -1e8, top - d, 0.0)
    hit = np.zeros(n, bool)
    k = 0
    m = dep > 0.35
    while k < n:
        if not m[k]:
            k += 1
            continue
        e = k
        while e + 1 < n and m[e + 1]:
            e += 1
        q = k + int(np.argmax(dep[k:e + 1]))
        a, b = max(k - 1, 0), min(e + 1, n - 1)
        depth = float(dep[q])
        la, lb = max(s[q] - s[a], 3.0), max(s[b] - s[q], 3.0)
        if depth > 0.8 and depth / la > SIDE / 2 and depth / lb > SIDE / 2 and (depth / la > SIDE or depth / lb > SIDE) and not keepout[k:e + 1].any():
            hit[k:e + 1] = True
        k = e + 1
    return hit, np.where(top > -1e8, top, d)


def heights(S, mask, z, zfun, near_loop, hw, planes=(), rail=None, log=print):
    """pins (mask, z) for every sample of the main roads; existing pins and the loop road stay and are met"""
    import dual as DU
    import streets as ST
    if not on():
        return mask, z
    ST.tables(S)
    ways = S["ways"]
    off = np.cumsum([0] + [len(w["P"]) for w in ways])
    mask, z = np.array(mask, bool), np.array(z, float)
    zc = np.concatenate([np.asarray(w["z"], float) for w in ways])
    ok = lambda n: ways[n]["cls"] in MAIN and not ways[n].get("ring") and not ways[n].get("dual") and not ways[n].get("touge") and len(ways[n]["P"]) >= 2      # noqa: E731
    # what runs over a road (a deck, a railway): there it may really dip
    over = [np.asarray(d["P"], float) for d in S.get("decks") or ()]
    for t in (rail or {}).get("tracks") or ():
        q = np.asarray(t["P"] if isinstance(t, dict) else t[0], float)
        if q.ndim == 2 and len(q):
            over.append(q[:, :2])
    decks = S.get("decks") or ()
    done_p, done_z, done_h = [], [], []
    for n, w in enumerate(ways):                              # (a dual carriageway has its line already: dual.pins)
        if w.get("dual") and mask[off[n]:off[n + 1]].all():
            done_p.append(np.asarray(w["P"], float)); done_z.append(z[off[n]:off[n + 1]]); done_h.append(np.full(len(w["P"]), w["w"] / 2))
    CH = chains(S, ok)
    CH.sort(key=lambda q: (-max(RANK[ways[n]["cls"]] for n, _ in q), -sum(len(ways[n]["P"]) for n, _ in q)))
    rep, n_s = [], 0
    for seq in CH:
        ix = np.concatenate([np.arange(off[n], off[n + 1])[::-1] if r else np.arange(off[n], off[n + 1]) for n, r in seq])
        P = np.vstack([ways[n]["P"][::-1] if r else ways[n]["P"] for n, r in seq])
        keep = np.r_[True, np.hypot(*np.diff(P, axis=0).T) > 0.05]
        s = _arc(P)
        if s[-1] < 40.0:
            continue
        rk = max(RANK[ways[n]["cls"]] for n, _ in seq)
        g = np.arange(0.0, s[-1] + 1.0, 3.0)
        G = np.c_[np.interp(g, s, P[:, 0]), np.interp(g, s, P[:, 1])]
        d = np.asarray(zfun(G), float)
        br = np.interp(g, s, np.concatenate([np.full(len(ways[n]["P"]), float(bool(ways[n].get("bridge")))) for n, _ in seq])) > 0.01
        gap = np.r_[False, np.diff(s) > 12.0]                 # (a deck of its own lies between two pieces)
        for k in np.nonzero(gap)[0]:
            br |= (g > s[k - 1]) & (g < s[k])
        keepout = np.zeros(len(g), bool)
        for Q in over:
            if np.hypot(*(P - Q[0]).T).min() < 4.0 and np.hypot(*(P - Q[-1]).T).min() < 4.0:
                continue                                      # (this road's own deck: what lies under it is no reason to keep the valley)
            if ((Q.min(0) > G.max(0) + 60) | (Q.max(0) < G.min(0) - 60)).any():
                continue
            dq = np.array([np.hypot(*(Q - p).T).min() for p in G])
            keepout |= dq < 14.0
        keepout &= ~br
        # (a road under another: its dip is real, 45 m to either side)
        if keepout.any():
            kk = np.nonzero(keepout)[0]
            keepout |= np.abs(g[:, None] - g[kk][None]).min(1) < 45.0
        hit, top = _dips(g, d, br, keepout, {5: 0.045, 4: 0.045, 3: 0.06, 2: 0.10}[rk])
        w = np.where(br | hit, 1e-4, 1.0)
        # fixed: pins there already, the loop road, a levelled roundabout, a bigger road's surface
        fx, fz = np.zeros(len(g), bool), np.zeros(len(g))
        mi = mask[ix]
        if mi.any():
            dn = np.abs(g[:, None] - s[mi][None])
            j = dn.argmin(1)
            f = dn.min(1) < 3.0
            fx |= f
            fz = np.where(f, z[ix][mi][j], fz)
        il, dl = near_loop(G)
        f = np.asarray(dl, float) < hw + 1.0
        fx |= f
        fz = np.where(f, d, fz)
        for (c, R, a, b, z0) in planes:
            f = np.hypot(G[:, 0] - c[0], G[:, 1] - c[1]) < R + 4.0
            fx |= f
            fz = np.where(f, a * (G[:, 0] - c[0]) + b * (G[:, 1] - c[1]) + z0, fz)
        if done_p:
            A, AZ, AH = np.vstack(done_p), np.concatenate(done_z), np.concatenate(done_h)
            near = ((A > G.min(0) - 15) & (A < G.max(0) + 15)).all(1)
            if near.any():
                A, AZ, AH = A[near], AZ[near], AH[near]
                for k, p in enumerate(G):
                    q = np.hypot(*(A - p).T)
                    j = int(q.argmin())
                    if q[j] < AH[j] and not fx[k]:
                        fx[k], fz[k] = True, AZ[j]
        y = np.where(fx, fz, np.where(hit | br, top, d))
        w = np.where(fx, 400.0, w)
        L = SMOOTH_M[rk]
        x = DU._smooth(y, w, L, ds=3.0)
        for _ in range(3):                                   # humps and hollows of the ground model that are left count less
            r = np.abs(y - x)
            x = DU._smooth(y, np.where(fx, 400.0, w / (1.0 + (r / 0.6) ** 2)), L, ds=3.0)
        if os.environ.get("MR_DUMP"):                        # (the inputs of every line, for tuning offline)
            import pickle
            with open(os.environ["MR_DUMP"], "ab") as f_:
                pickle.dump(dict(ids=[(ways[n]["id"], r) for n, r in seq], G=G, g=g, d=d, br=br, hit=hit, top=top, fx=fx, fz=fz, x=x, keepout=keepout), f_)
        zi = np.interp(s, g, x)
        put = ~mask[ix]
        z[ix[put]] = zi[put]
        mask[ix[put]] = True
        n_s += int(put.sum())
        done_p.append(P); done_z.append(zi)
        done_h.append(np.concatenate([np.full(len(ways[n]["P"]), ways[n]["w"] / 2) for n, _ in seq]))
        nm = next((ways[n].get("ref") or ways[n].get("name") for n, _ in seq if ways[n].get("ref") or ways[n].get("name")), "")
        k = 0
        while k < len(hit):
            if hit[k]:
                e = k
                while e + 1 < len(hit) and hit[e + 1]:
                    e += 1
                q = k + int(np.argmax((top - d)[k:e + 1]))
                rep.append((float((top - d)[q]), nm, G[q], float(g[e] - g[k]), float(x[q] - d[q])))
                k = e
            k += 1
        chg = np.abs(zi - zc[ix])
        if chg.max() > 1.5:
            q = int(chg.argmax())
            log("  main road %s: %.1f km, height line moved up to %.1f m at (%.0f, %.0f), steepest now %.1f %%" % (
                nm, s[-1] / 1000, chg[q], P[q, 0], P[q, 1], 100 * np.abs(np.gradient(x, 3.0)).max()))
    log("main roads: %d height lines over whole roads, %d samples; %d dips of the ground model bridged" % (len(CH), n_s, len(rep)))
    for q in sorted(rep, key=lambda q: -q[0])[:40]:
        log("  dip %.1f m deep, %.0f m long, %s at (%.0f, %.0f): the road %.1f m over the model" % (q[0], q[3], q[1], q[2][0], q[2][1], q[4]))
    return mask, z


# ------------------------------------------------------------------------------------------------ cross-sections
def sections(ways, log=print):
    """a two-way main road piece without a lane count, or one short piece between two alike, takes its neighbours' cross-section"""
    if not on():
        return
    end = {}
    for n, w in enumerate(ways):
        if w["cls"] in MAIN and not w.get("ring") and len(w["P"]) > 1:
            for e in (0, -1):
                p = w["P"][e]
                end.setdefault((round(float(p[0]) / 2.0), round(float(p[1]) / 2.0)), []).append(n)
    k = 0
    for n, w in enumerate(ways):
        if w["cls"] not in MAIN or w.get("ring") or w.get("oneway") or len(w["P"]) < 2:
            continue
        nb = []
        for e in (0, -1):
            p = w["P"][e]
            c = [ways[m] for dx in (-1, 0, 1) for dy in (-1, 0, 1) for m in end.get((round(float(p[0]) / 2.0) + dx, round(float(p[1]) / 2.0) + dy), ()) if m != n and
                 not ways[m].get("oneway") and (ways[m].get("ref") or ways[m].get("name")) == (w.get("ref") or w.get("name")) and
                 min(np.hypot(*(ways[m]["P"][f] - p)) for f in (0, -1)) < 1.5]
            nb.append(max(c, key=lambda v: len(v["P"])) if c else None)
        if not w.get("lanes"):
            c = [v for v in nb if v is not None and v.get("lanes")]
            if c:
                v = min(c, key=lambda v: v["lanes"])
                if v["lanes"] <= 2:
                    w["lanes"], w["w"] = v["lanes"], v["w"]
                    k += 1
        L = float(_arc(w["P"])[-1])
        if None not in nb and L < 120.0 and nb[0].get("lanes") == nb[1].get("lanes") and nb[0].get("lanes") and nb[0]["lanes"] > (w.get("lanes") or 0) and abs(nb[0]["w"] - nb[1]["w"]) < 0.3:
            w["lanes"], w["w"] = nb[0]["lanes"], nb[0]["w"]           # (a pinch between two wide pieces)
            k += 1
    if k:
        log("main roads: %d pieces take their neighbours' cross-section" % k)


def flares(S, narrow, log=print):
    """S["flare"][(way, end)] = (half width there, taper length): where one main road runs on as a wider one the narrower opens up over a long
    taper. The wider way's own pinch (narrow) goes. S["shw"] follows"""
    S["flare"] = {}
    if not on():
        return
    ways = S["ways"]
    for n1, e1, n2, e2 in S.get("cont", ()):
        a, b = ways[n1], ways[n2]
        if a["cls"] not in MAIN or b["cls"] not in MAIN or a.get("ring") or b.get("ring") or a.get("dual") or b.get("dual") or a.get("aux") or b.get("aux"):
            continue
        if bool(a.get("oneway")) != bool(b.get("oneway")):
            continue
        dw = b["w"] / 2 - a["w"] / 2
        if dw < 0.05:
            continue
        L = float(np.clip(dw * TAPER_PER_M, 25.0, 90.0))
        old = S["flare"].get((n1, e1))
        if old is None or old[0] < b["w"] / 2:
            S["flare"][(n1, e1)] = (b["w"] / 2, L)
        narrow.pop((n2, e2), None)
    off = np.cumsum([0] + [len(w["P"]) for w in ways])
    for n in {k[0] for k in S["flare"]}:
        S["shw"][off[n]:off[n + 1]] = half_along(S, n, _arc(ways[n]["P"]), narrow)
    if S["flare"]:
        log("main roads: %d tapers where the number of lanes changes, %.0f-%.0f m long" % (len(S["flare"]), min(v[1] for v in S["flare"].values()), max(v[1] for v in S["flare"].values())))


def half_along(S, n, s, narrow=None):
    """the carriageway's half width of way n at arc lengths s (tapers at both ends)"""
    import roadnet as NET
    w = S["ways"][n]
    half = w["w"] / 2
    s = np.asarray(s, float)
    Lw = float(_arc(w["P"])[-1])
    hv = np.full(len(s), half)
    narrow = (S.get("narrow") or {}) if narrow is None else narrow
    for e in (0, 1):
        q = s if e == 0 else Lw - s
        h = narrow.get((n, e))
        if h is not None:
            t = np.clip(q / NET.TAPER, 0.0, 1.0)
            hv = np.minimum(hv, h + (half - h) * t * t * (3 - 2 * t))
    for e in (0, 1):
        f = (S.get("flare") or {}).get((n, e))
        if f is not None:
            q = s if e == 0 else Lw - s
            L = min(f[1], max(0.95 * Lw, 10.0))
            t = np.clip(q / L, 0.0, 1.0)
            hv = np.maximum(hv, f[0] + (half - f[0]) * t * t * (3 - 2 * t))
    return hv


LANE = 3.7             # m, an extra lane at the edge of a dual carriageway
RAMP = 60.0


def extra_lanes(ways, lanes0, log=print):
    """ways: after dual.apply (every carriageway two lanes wide); lanes0[id]: the lane count the map gives. A third lane - turning off, joining, climbing -
    is a way of its own along the outer edge, slid in and out of the carriageway over RAMP m"""
    import dual as DU
    if not on():
        return []
    out, n_m = [], 0.0
    for c in DU.corridors():
        if not c.get("ring_road"):
            continue
        for sd in (-1.0, 1.0):
            iv = []
            tmpl = None
            for w in ways:
                if w.get("dual") and c["ways"].get(w["id"]) == sd and lanes0.get(w["id"], 0) >= 3:
                    s, _ = DU._near(c["P"], w["P"])
                    iv.append([float(s.min()), float(s.max())])
                    tmpl = w
            iv.sort()
            run = []
            for a, b in iv:
                if run and a - run[-1][1] < 130.0:              # (closer than that the ramps leave a notch: one lane right through)
                    run[-1][1] = max(run[-1][1], b)
                else:
                    run.append([a, b])
            for a, b in run:
                a0, b0 = max(a - RAMP * 0.6, 0.0), min(b + RAMP * 0.6, float(c["L"][-1]))
                if b0 - a0 < RAMP * 1.6:
                    continue
                s = np.arange(a0, b0 + 1.0, 3.0)
                sep = np.interp(s, c["L"], c["sep"])
                t = np.clip(np.minimum(s - a0, b0 - s) / RAMP, 0.0, 1.0)
                t = t * t * (3 - 2 * t)
                o = sep / 2 + DU.W / 2 - LANE / 2 - 0.2 + (LANE - 0.2) * t
                P = DU._pos(c, s, sd * o)
                if sd > 0:
                    P = P[::-1]
                w = dict(tmpl)
                w.update(P=P, w=LANE, lanes=1, cls="primary_link", prio=tmpl["prio"] - 0.5, id=int(9e8 + len(out)), dual=False, aux=True, oneway=True, name="", ref="",
                         bridge=False, deck=None, ring=False)
                w.pop("term", None)
                out.append(w)
                n_m += b0 - a0
    if out:
        log("main roads: %d extra lanes along the dual carriageway, %.1f km" % (len(out), n_m / 1000))
    return out
