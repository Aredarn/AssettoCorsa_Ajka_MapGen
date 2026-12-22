"""
junctions.py - what makes a street junction read as one: zebras on the arms of the main town junctions, drain grates
along the kerbs, manhole covers. (The surface itself is roadnet.settle; the road paint streets.paint.)
Technique notes from looking at how big open-world maps are put together: junctions are plain asphalt with their own
crossings, lines never run across them, small street ironwork sits on top. All geometry and textures here are our own.
"""
import math

import numpy as np


def make_textures(tex_dir):
    """det_iron: left half a drain grate, right half a manhole cover"""
    import os
    from PIL import Image, ImageDraw, ImageFilter
    W, H = 512, 256
    rng = np.random.default_rng(3)
    base = np.full((H, W, 3), (62, 61, 60), np.float32) + rng.normal(0, 7, (H, W, 1))
    im = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    d.rectangle((6, 6, 250, 250), outline=(92, 90, 86), width=12)                    # grate frame and slots
    for k in range(7):
        y = 30 + k * 29
        d.rectangle((30, y, 118, y + 15), fill=(12, 12, 13))
        d.rectangle((136, y, 226, y + 15), fill=(12, 12, 13))
    cx, cy = 384, 128                                                                # cover: rim, rings, studs, pick holes
    d.ellipse((cx - 126, cy - 126, cx + 126, cy + 126), fill=(54, 52, 50), outline=(98, 95, 90), width=9)
    for r in (104, 78, 52):
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(80, 77, 73), width=5)
    for k in range(24):
        a = k * math.pi / 12
        for r in (91, 65):
            x, y = cx + r * math.cos(a), cy + r * math.sin(a)
            d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=(86, 83, 79))
    for a in (0.0, math.pi):
        x, y = cx + 112 * math.cos(a), cy + 112 * math.sin(a)
        d.ellipse((x - 7, y - 7, x + 7, y + 7), fill=(14, 14, 15))
    im.filter(ImageFilter.GaussianBlur(0.8)).save(os.path.join(tex_dir, "det_iron_diff.png"))
    edge_texture(tex_dir)
    paver_texture(tex_dir)


def paver_texture(tex_dir):
    """det_paver: concrete block paving (20 x 10 cm, running bond), 2 m tile, with a reddish course now and then"""
    import os
    from PIL import Image, ImageFilter
    N = 1024
    rng = np.random.default_rng(17)
    px = N / 2.0                                       # pixels per metre
    Y, X = np.mgrid[0:N, 0:N] / px
    row = np.floor(Y / 0.10).astype(int)
    col = np.floor((X + 0.10 * (row % 2)) / 0.20).astype(int) % 10
    fy, fx = (Y / 0.10) % 1.0, ((X + 0.10 * (row % 2)) / 0.20) % 1.0
    joint = np.minimum(np.minimum(fy, 1 - fy) * 0.10, np.minimum(fx, 1 - fx) * 0.20)
    tone = rng.normal(0, 7, (20, 10))[row % 20, col]
    c = np.array([150, 147, 141.0])[None, None] + tone[..., None]
    red = (row % 20 == 9) | (row % 20 == 10)
    c = np.where(red[..., None], np.array([146, 112, 98.0]) + tone[..., None], c)
    c = c + rng.normal(0, 6, (N, N, 1))
    k = np.clip((joint - 0.002) / 0.004, 0, 1)[..., None]
    c = np.array([92, 88, 80.0]) * (1 - k) + c * k
    Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6)).save(os.path.join(tex_dir, "det_paver_diff.png"))


def edge_texture(tex_dir):
    """det_edge: the worn edge of a country road, 0.45 m across x 4 m along - broken asphalt, grit and soil, into the grass
    (left to right), tileable along"""
    import os
    from PIL import Image
    W, H = 256, 2048
    rng = np.random.default_rng(7)

    def noise(nx, ny, seed):
        r = np.random.default_rng(seed)
        g = r.random((ny, nx))
        yy, xx = np.meshgrid(np.linspace(0, ny, H, endpoint=False), np.linspace(0, nx - 1.001, W), indexing="ij")
        y0, x0 = np.floor(yy).astype(int), np.floor(xx).astype(int)
        fy, fx = yy - y0, xx - x0
        fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
        a = lambda j, i: g[j % ny, np.minimum(i, nx - 1)]           # noqa: E731  (wraps along the road)
        return (a(y0, x0) * (1 - fx) + a(y0, x0 + 1) * fx) * (1 - fy) + (a(y0 + 1, x0) * (1 - fx) + a(y0 + 1, x0 + 1) * fx) * fy
    u = np.linspace(0, 1, W)[None]
    n1, n2, n3 = noise(4, 24, 1), noise(9, 70, 2), noise(26, 210, 3)
    wob = 0.5 * n1 + 0.3 * n2 + 0.2 * n3
    grain = rng.normal(0, 1, (H, W, 1))
    asph = np.array([64, 62, 62.0]) + grain * 7 + (n3[..., None] - 0.5) * 18
    grit = np.array([103, 97, 86.0]) + grain * 11 + (n3[..., None] - 0.5) * 44 + (n2[..., None] - 0.5) * 16
    soil = np.array([74, 64, 50.0]) + grain * 8 + (n3[..., None] - 0.5) * 26
    gp = os.path.join(tex_dir, "grass_diff.png")
    if os.path.exists(gp):
        G = np.asarray(Image.open(gp).convert("RGB").resize((1024, 1024)), np.float32)
        grass = np.tile(G, (2, 1, 1))[:H, :W]
    else:
        grass = np.array([70, 89, 54.0]) + grain * 12

    def step(x, a, b):
        t = np.clip((x - a) / (b - a), 0, 1)
        return (t * t * (3 - 2 * t))[..., None]
    x = u + (wob - 0.5) * 0.42
    c = asph * (1 - step(x, 0.10, 0.22)) + grit * step(x, 0.10, 0.22)
    k = step(x, 0.40, 0.60)
    c = c * (1 - k) + soil * k
    k = step(x + (n3 - 0.5) * 0.25, 0.62, 0.80)
    c = c * (1 - k) + grass * k
    k = step(np.broadcast_to(u, (H, W)), 0.86, 0.97)           # all grass at the very edge
    c = c * (1 - k) + grass * k
    k = step(np.broadcast_to(1 - u, (H, W)), 0.95, 0.99)
    c = c * (1 - k) + asph * k
    Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).save(os.path.join(tex_dir, "det_edge_diff.png"))


def extra_zebras(S, near_loop, hw_loop):
    """zebra positions on the arms of the main junctions in town that have none mapped: across the side streets, and
    across the main road on one side"""
    if "zebra_xy" in S:
        return S["zebra_xy"]
    import streets as ST
    import roadnet as NET
    out = S["zebra_xy"] = []
    if S.get("net") is None:
        return out
    ST.tables(S)
    have = [np.asarray(p, float) for p in S.get("cross_pts") or ()]
    ways = S["ways"]
    off = np.cumsum([0] + [len(w["P"]) for w in ways])
    sx, sy, swid = S["sx"], S["sy"], S["swid"]
    for H in S.get("pads") or ():
        c = H.mean(0)
        R = float(np.hypot(*(H - c).T).max())
        if R > 24.0 or near_loop(c[None])[1][0] < hw_loop + 25.0:
            continue
        k = np.nonzero((np.abs(sx - c[0]) < R) & (np.abs(sy - c[1]) < R))[0]
        ns = sorted(set(int(v) for v in swid[k]))
        ns = [n for n in ns if ways[n].get("town") and ways[n]["cls"] in NET.TOWN_CLASSES and not ways[n].get("ring")]
        if not ns or max(ways[n]["prio"] for n in ns) < 5:
            continue
        arms = []
        for n in ns:
            P = ways[n]["P"]
            d = np.hypot(*(P - c).T)
            j = int(np.argmin(d))
            if d[j] > 9.0 or len(P) < 4:
                continue
            L = np.r_[0.0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
            half = ways[n]["w"] / 2
            for sg in (-1.0, 1.0):
                s = np.arange(L[j], L[j] + sg * 26.0, sg * 0.5)
                s = s[(s >= 0) & (s <= L[-1])]
                if len(s) < 24:
                    continue
                C = np.c_[np.interp(s, L, P[:, 0]), np.interp(s, L, P[:, 1])]
                t = np.gradient(C, axis=0)
                t /= np.maximum(np.hypot(t[:, 0], t[:, 1]), 1e-9)[:, None]
                nn = np.c_[-t[:, 1], t[:, 0]]
                fl, fr = NET.field_at(S, C + nn * (half + 0.55)), NET.field_at(S, C - nn * (half + 0.55))
                free = (fl > 0.25) & (fr > 0.25) & (np.hypot(*(C - c).T) > 5.0)
                # the corners are over where the kerbs run straight for 4 m
                run = np.convolve(free.astype(int), np.ones(8, int), mode="valid") == 8
                if not run.any():
                    continue
                q = int(np.argmax(run)) + 4
                arms.append((ways[n]["prio"], n, C[q], float(abs(s[q] - L[j]))))
        if len(arms) < 3:
            continue
        mains = [a for a in arms if a[0] >= 5]
        todo = [a for a in arms if a[0] < 5] + mains[:1]
        for _, n, q, _ in todo:
            if any(np.hypot(*(q - h)) < 24.0 for h in have) or near_loop(q[None])[1][0] < hw_loop + 12.0:
                continue
            out.append((float(q[0]), float(q[1])))
            have.append(q)
    return out


# ------------------------------------------------------------------------------------------------ crossings
def _arc(P):
    return np.r_[0.0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]


def _at(P, L, s):
    """centre and unit direction of the polyline at arc length s"""
    s = float(np.clip(s, 0.0, L[-1]))
    c = np.array([np.interp(s, L, P[:, 0]), np.interp(s, L, P[:, 1])])
    a, b = max(0.0, s - 2.0), min(L[-1], s + 2.0)
    t = np.array([np.interp(b, L, P[:, 0]) - np.interp(a, L, P[:, 0]), np.interp(b, L, P[:, 1]) - np.interp(a, L, P[:, 1])])
    return c, t / max(float(np.hypot(*t)), 1e-9)


def _clear(S, c, t, half):
    """does the carriageway end at its own edge on both sides over a crossing's 4 m (no mouth, no second road)?"""
    import roadnet as NET
    n = np.array([-t[1], t[0]])
    Q = np.array([c + t * a + n * sd * (half + 0.85) for a in (-1.8, 0.0, 1.8) for sd in (-1, 1)])
    return bool((NET.field_at(S, Q) > 0.05).all())


def clash(a, b):
    """do two crossings overlap, or lie behind each other on the same road?"""
    d = b["c"] - a["c"]
    if float(np.hypot(*d)) > 26.0:
        return False
    ta, tb = a["t"], b["t"]
    na, nb = np.array([-ta[1], ta[0]]), np.array([-tb[1], tb[0]])
    if abs(float(ta @ tb)) > 0.8:
        return abs(float(d @ ta)) < 16.0 and abs(float(d @ na)) < 0.8 * (a["half"] + b["half"])
    for ax in (ta, na, tb, nb):                            # rectangles apart along any axis (1.5 m margin)
        ra = 2.0 * abs(float(ax @ ta)) + a["half"] * abs(float(ax @ na))
        rb = 2.0 * abs(float(ax @ tb)) + b["half"] * abs(float(ax @ nb))
        if abs(float(d @ ax)) > ra + rb + 1.5:
            return False
    return True


def signal_approaches(S):
    """every approach of a signalled junction: dict(n way, m sample, pm stop line, t_in direction into the junction)"""
    if "sig_apps" in S:
        return S["sig_apps"]
    import streets as ST
    out = S["sig_apps"] = []
    done = []
    idx_ = ST.Index(S)
    # v101 (the driver: "the junction with lights should be nicer and truer"): OSM puts a traffic_signals node on each
    # stop line of a big junction; only the first node of each 25 m was looked at and only the ways through it, so
    # Ajka's 4-arm junctions got 1-2 approaches. Now the nodes of one junction (within 45 m of each other) are one
    # junction: every way through any of them, the arms measured from their middle.
    pts = []
    for px, py in S.get("signal_pts") or ():
        k, d = idx_.query(px, py, 2)
        if k is not None and d <= 12.0:
            pts.append((float(px), float(py)))
    groups = []
    for p in pts:
        hit = [g for g in groups if any(math.hypot(p[0] - a, p[1] - b) < 45.0 for a, b in g)]
        for g in hit:
            groups.remove(g)
        groups.append(sum(hit, []) + [p])
    for g in groups:
        G = np.asarray(g, float)
        px, py = (float(v) for v in G.mean(0))
        rc = float(np.hypot(*(G - G.mean(0)).T).max())
        done.append((px, py))
        apps, Rj = [], 6.0 + rc
        for n, w in enumerate(S["ways"]):
            dn = np.min([np.hypot(w["P"][:, 0] - a, w["P"][:, 1] - b) for a, b in g], axis=0)
            j = int(np.argmin(dn))
            if w["cls"] == "cycleway":
                continue
            # (Ajka (4825, -265): one node in the middle of a junction with islands - its one-way arms and the slip
            # roads that end at it pass 10-20 m off the node)
            if dn[j] > 7.0 and not (dn[j] <= 20.0 + rc and w["cls"] not in ("service", "track", "path", "footway")
                                    and (w.get("oneway") or j in (0, len(w["P"]) - 1))):
                continue
            Rj = max(Rj, w["w"] / 2 + 4.0 + rc)
            apps += [(n, j, -1), (n, j, 1)]
        for n, j, sgn in apps:
            w = S["ways"][n]
            P = w["P"]
            dd = np.hypot(P[:, 0] - px, P[:, 1] - py)
            ix = np.arange(j, -1, -1) if sgn < 0 else np.arange(j, len(P))
            far = ix[dd[ix] >= Rj + 1.0]
            if len(far):                                   # (the arm beyond the junction, not a bend back into it)
                far = far[: int(np.argmax(np.r_[np.diff(far) != (1 if sgn > 0 else -1), True])) + 1]
            if not len(far) or dd[ix[-1]] < Rj + 6.0 or (w.get("oneway") and sgn > 0):
                continue

            def frame(m):
                t = P[max(0, min(len(P) - 1, m - sgn))] - P[max(0, min(len(P) - 1, m + sgn))]
                return t / max(float(np.hypot(*t)), 1e-9)
            m = int(far[0])
            for q in far[:8]:                              # the corners are over where the kerbs run straight
                t = frame(int(q))
                if dd[q] < Rj + 15.0 and _clear(S, P[q] + t * 3.0, t, w["w"] / 2):
                    m = int(q)
                    break
            t = frame(m)
            z = dict(c=P[m] + t * 3.0, t=t, half=w["w"] / 2, n=n, src="signal")
            if any(clash(z, o["z"]) for o in out):
                continue
            out.append(dict(n=n, m=m, pm=P[m].copy(), t_in=t, node=(px, py), z=z))
    return out


def crossings(S, near_loop, hw_loop):
    """S["zebras"]: every zebra of the streets once: at the signals, the mapped ones (moved up to 10 m out of a junction's
    mouth), then those added on the main junctions' arms; none on top of another. S["cross_pts"]: where the kerbs drop"""
    if "zebras" in S:
        return S["zebras"]
    import streets as ST
    out = S["zebras"] = []
    if S.get("net") is None:
        return out
    ST.tables(S)
    extra = extra_zebras(S, near_loop, hw_loop)
    off = np.cumsum([0] + [len(w["P"]) for w in S["ways"]])
    import mainroads as MR_
    apps_ = signal_approaches(S)
    if MR_.on():                                               # v102: at the lights a zebra only on the arms where the map has a crossing (seven of
        cn_ = [(p[0], p[1]) for p in S.get("cross_nodes") or ()]       # them lay round the 8 / 77 junction in the fields)
        for a in apps_:
            a["zebra"] = any(math.hypot(a["z"]["c"][0] - x_, a["z"]["c"][1] - y_) < a["half"] + 9.0 if "half" in a else
                             math.hypot(a["z"]["c"][0] - x_, a["z"]["c"][1] - y_) < a["z"]["half"] + 9.0 for x_, y_ in cn_)
        extra = []
    out += [a["z"] for a in apps_ if a.get("zebra", True)]
    keep = []
    nodes = S.get("cross_nodes")
    if nodes is None:
        nodes = [(p[0], p[1], True) for p in S.get("cross_pts") or ()]
    todo = [(x, y, "osm") for x, y, marked in nodes if marked] + [(x, y, "extra") for x, y in extra]
    keep += [(x, y) for x, y, marked in nodes if not marked]
    n_drop = 0
    for x, y, src in todo:
        dd = np.hypot(S["sx"] - x, S["sy"] - y) + np.where(S["scyc"], 1e6, 0.0)
        k = int(np.argmin(dd))
        d = float(dd[k])
        if near_loop(np.array([[x, y]]))[1][0] < hw_loop + 4.0:
            if src == "osm":
                keep.append((x, y))                        # on the loop road: landmarks.crossings draws it
            continue
        if d > S["shw"][k] + 0.5:
            continue
        n = int(S["swid"][k])
        w = S["ways"][n]
        if w.get("ring") or w["cls"] == "cycleway" or len(w["P"]) < 3:
            continue
        P, half = w["P"], float(w["w"]) / 2
        L = _arc(P)
        s0 = float(L[k - off[n]])
        best = None
        for o in (0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6, -6, 7.5, -7.5, 9, -9, 10.5, -10.5):
            if not 2.5 <= s0 + o <= L[-1] - 2.5:
                continue
            c, t = _at(P, L, s0 + o)
            if _clear(S, c, t, half):
                best = dict(c=c, t=t, half=half, n=n, src=src)
                break
        if best is None:
            c, t = _at(P, L, s0)
            nn = np.array([-t[1], t[0]])
            Q = np.array([c + nn * v for v in (-0.7 * half, 0.0, 0.7 * half)])
            if src == "osm" and not ST.other_cover(S, Q, n, 0.0, min_prio=2).any():
                best = dict(c=c, t=t, half=half, n=n, src=src)
        if best is None or any(clash(best, z) for z in out):
            n_drop += 1
            continue
        out.append(best)
    S["cross_pts"] = keep + [(float(z["c"][0]), float(z["c"][1])) for z in out]
    print("[junctions] %d zebras (%d at signals, %d mapped, %d added; %d on top of others or in a mouth left out)" % (
        len(out), sum(z["src"] == "signal" for z in out), sum(z["src"] == "osm" for z in out),
        sum(z["src"] == "extra" for z in out), n_drop), flush=True)
    return out


def in_signals(S, Q, n):
    """which points of way n's lines lie inside a signalled junction (between its stop lines)"""
    m = np.zeros(len(Q), bool)
    R = {}
    for a in S.get("sig_apps") or ():
        r = float(np.hypot(*(a["pm"] - np.asarray(a["node"])))) + 0.4
        R.setdefault(a["node"], {})[a["n"]] = r
    for nd, rs in R.items():
        m |= np.hypot(*(Q - np.asarray(nd)).T) < rs.get(n, min(rs.values()))
    return m


def on_zebra(S, Q, margin=0.7):
    """which points lie on a zebra (road lines stop there)"""
    m = np.zeros(len(Q), bool)
    Z = S.get("zebras") or []
    if not Z or not len(Q):
        return m
    lo, hi = Q.min(0) - 12.0, Q.max(0) + 12.0
    for z in Z:
        if not ((z["c"] > lo) & (z["c"] < hi)).all():
            continue
        d = Q - z["c"]
        m |= (np.abs(d @ z["t"]) < 2.0 + margin) & (np.abs(d @ np.array([-z["t"][1], z["t"][0]])) < z["half"] + 0.3)
    return m


# ------------------------------------------------------------------------------------------------ who runs through
def lines(S):
    """for the road paint: S["line_own"][way] = the ways whose carriageway does not break its lines (the pieces it runs on
    as, and side roads of its own class ending on it), S["line_side"] = {(way, end): the way it ends on}"""
    if "line_own" in S:
        return S["line_own"], S["line_side"]
    import streets as ST
    ST.tables(S)
    ways = S["ways"]
    rb_rings = {n for rb in S.get("rbs", ()) for n in rb["ring_ways"]}
    use = [n for n, w in enumerate(ways) if w["prio"] >= 2 and w["cls"] not in ("service", "cycleway", "track") and n not in rb_rings
           and not w.get("ring") and len(w["P"]) >= 2 and not (np.hypot(*(w["P"][0] - w["P"][-1])) < 0.5)]
    ends = []
    for n in use:
        P = ways[n]["P"]
        L = _arc(P)
        for e in (0, 1):
            p = P[0] if e == 0 else P[-1]
            q = _at(P, L, min(12.0, L[-1]) if e == 0 else max(0.0, L[-1] - 12.0))[0]
            v = q - p                                      # pointing away from the junction
            ends.append((p, n, e, v / max(float(np.hypot(*v)), 1e-9)))
    cell = {}
    for j, (p, *_ ) in enumerate(ends):
        cell.setdefault((int(p[0] // 4.0), int(p[1] // 4.0)), []).append(j)
    G = ST._grid(S)
    par = list(range(len(ways)))

    def find(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    side = {}
    corner = []                                            # where a street turns a corner: (node, way, way, half width)
    done = set()
    for j, (p, n, e, v) in enumerate(ends):
        if j in done:
            continue
        prio = ways[n]["prio"]
        cx, cy = int(p[0] // 4.0), int(p[1] // 4.0)
        node = [j2 for dx in (-1, 0, 1) for dy in (-1, 0, 1) for j2 in cell.get((cx + dx, cy + dy), ())
                if ways[ends[j2][1]]["prio"] == prio and float(np.hypot(*(ends[j2][0] - p))) < 1.5]
        done.update(node)
        # a road of the same class running through here?
        q = p[None]
        qi, gi = ST._pairs(G, q)
        thru = None
        if len(qi):
            k, d, z, tr, Ls, bey, term = ST._project(S, G, q, qi, gi)
            own = {ends[j2][1] for j2 in node}
            s_on = S["ss"][k] + np.clip(tr, 0, 1) * Ls
            hit = (S["sprio"][k] == prio) & (d < S["shw"][k] + 0.3) & (s_on > 2.5) & (s_on < S["sL"][k] - 2.5) & \
                ~np.isin(S["swid"][k], list(own)) & ~np.isin(S["swid"][k], list(rb_rings))
            if hit.any():
                i = np.nonzero(hit)[0]
                thru = int(S["swid"][k[i[int(np.argmin(d[i]))]]])
        if thru is not None:
            for j2 in node:
                side[(ends[j2][1], ends[j2][2])] = thru
            continue
        if len(node) < 2:
            continue
        best = None
        for a in range(len(node)):
            for b in range(a + 1, len(node)):
                na, nb = ends[node[a]][1], ends[node[b]][1]
                if na == nb:
                    continue
                sc = float(ends[node[a]][3] @ ends[node[b]][3])
                nm = ways[na].get("name")
                if nm and nm == ways[nb].get("name"):
                    sc -= 0.45                             # the same street running on
                if best is None or sc < best[0]:
                    best = (sc, a, b)
        if best is None:
            continue
        a, b = node[best[1]], node[best[2]]
        ra, rb = find(ends[a][1]), find(ends[b][1])
        if ra != rb:
            par[max(ra, rb)] = min(ra, rb)
        if float(ends[a][3] @ ends[b][3]) > -0.88:         # (turns by more than 28 degrees)
            corner.append((np.asarray(p, float), (ends[a][1], ends[a][2]), (ends[b][1], ends[b][2])))
        rest = [j2 for j2 in node if j2 not in (a, b)]
        for j2 in rest:
            side[(ends[j2][1], ends[j2][2])] = ends[a][1]
        if len(rest) == 2 and float(ends[rest[0]][3] @ ends[rest[1]][3]) < -0.5:
            ra, rb = find(ends[rest[0]][1]), find(ends[rest[1]][1])       # the crossing road runs on beyond
            if ra != rb:
                par[max(ra, rb)] = min(ra, rb)
    group = {}
    for n in use:
        group.setdefault(find(n), set()).add(n)
    sides_of = {}
    for (n, e), m in side.items():
        if find(n) != find(m):
            sides_of.setdefault(find(m), set()).add(n)
    own = {n: frozenset(group[find(n)] | sides_of.get(find(n), set())) for n in use}
    S["line_own"], S["line_side"] = own, side
    S["line_corner"] = corner
    return own, side


CORNER = 11.0


def corners(B, S, near_loop):
    """the centre line of a marked street round its own sharp corner: one solid curve"""
    import streets as ST
    import roadnet as NET
    done = 0
    for nd, (na, ea), (nb, eb) in S.get("line_corner") or ():
        wa, wb = S["ways"][na], S["ways"][nb]
        if wa["cls"] not in ST.MARKED and not wa.get("touge") or wa.get("oneway") or wb.get("oneway"):
            continue
        Pa, Pb = wa["P"], wb["P"]
        La, Lb = _arc(Pa), _arc(Pb)
        if min(La[-1], Lb[-1]) < CORNER + 1.0 or near_loop(nd[None])[1][0] < B.hw + CORNER:
            continue
        a = _at(Pa, La, CORNER if ea == 0 else La[-1] - CORNER)[0]
        b = _at(Pb, Lb, CORNER if eb == 0 else Lb[-1] - CORNER)[0]
        u = np.linspace(0.0, 1.0, 25)[:, None]
        C = (1 - u) ** 2 * a + 2 * u * (1 - u) * nd + u ** 2 * b
        if (NET.field_at(S, C) > -1.0).any() or ST.other_cover(S, C, set(S["line_own"].get(na, {na})) | {na, nb}, 0.3, min_prio=wa["prio"] + 1).any() or on_zebra(S, C).any():
            continue
        _, nn = ST._frame(C)
        E = np.stack([C - nn * 0.06, C + nn * 0.06], 1).reshape(-1, 2)
        z = NET.height(B, S, E) + 0.012
        L = _arc(C)
        V = np.c_[E, z]
        F = []
        for q in range(len(C) - 1):
            F += [(2 * q, 2 * q + 2, 2 * q + 3), (2 * q, 2 * q + 3, 2 * q + 1)]
        F = np.array(F)
        dn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])[:, 2] < 0
        F[dn] = F[dn][:, [0, 2, 1]]
        B.g.add("det_paint", V, F, [(q % 2, L[q // 2]) for q in range(len(V))], "vis")
        done += 1
    B.notes["corner_lines"] = done


def ironwork(B, S):
    """drain grates at the kerb every ~36 m (both sides in turn), manhole covers every ~55 m: town streets only"""
    import roadnet as NET
    import streets as ST
    rng = np.random.default_rng(11)
    G, M = [], []                                      # (centre, direction)
    for n, w in enumerate(S["ways"]):
        if not w.get("town") or w["cls"] not in NET.TOWN_CLASSES or w.get("ring") or len(w["P"]) < 6:
            continue
        P = w["P"]
        L = np.r_[0.0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        _, nrm = ST._frame(P)
        tg = np.c_[nrm[:, 1], -nrm[:, 0]]
        half = w["w"] / 2
        for j, s in enumerate(np.arange(8.0 + rng.uniform(0, 10), L[-1] - 6.0, 18.0)):
            k = int(np.clip(np.searchsorted(L, s), 1, len(P) - 2))
            G.append((P[k] + nrm[k] * (half - 0.24) * (1 if j % 2 else -1), tg[k]))
        for s in np.arange(14.0 + rng.uniform(0, 20), L[-1] - 8.0, 55.0):
            k = int(np.clip(np.searchsorted(L, s), 1, len(P) - 2))
            M.append((P[k] + nrm[k] * rng.choice([-0.9, 0.9]) * min(1.0, half / 3.0), tg[k]))
    V, F, U = [], [], []
    if G:
        c, t = np.array([g[0] for g in G]), np.array([g[1] for g in G])
        f = NET.field_at(S, c)
        ok = (f < -0.12) & (f > -0.6) & (NET.kerb_at(S, c) > 0.5)
        c, t = c[ok], t[ok]
        nn = np.c_[-t[:, 1], t[:, 0]]
        Q = np.stack([c + t * a * 0.27 + nn * b * 0.17 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], 1)
        z = NET.height(B, S, Q.reshape(-1, 2)).reshape(-1, 4) + 0.008
        for q in range(len(c)):
            o = len(V)
            V += [(Q[q, i, 0], Q[q, i, 1], z[q, i]) for i in range(4)]
            F += [(o, o + 1, o + 2), (o, o + 2, o + 3)]
            U += [(0.01, 0.02), (0.49, 0.02), (0.49, 0.98), (0.01, 0.98)]
        B.notes["drain_grates"] = len(c)
    if M:
        c = np.array([g[0] for g in M])
        f = NET.field_at(S, c)
        c = c[f < -0.8]
        an = np.linspace(0, 2 * math.pi, 10, endpoint=False)
        R = np.c_[np.cos(an), np.sin(an)]
        Q = c[:, None] + R[None] * 0.33
        zc = NET.height(B, S, c) + 0.009
        z = NET.height(B, S, Q.reshape(-1, 2)).reshape(-1, 10) + 0.009
        for q in range(len(c)):
            o = len(V)
            V += [(c[q, 0], c[q, 1], zc[q])] + [(Q[q, i, 0], Q[q, i, 1], z[q, i]) for i in range(10)]
            U += [(0.75, 0.5)] + [(0.75 + 0.245 * r[0], 0.5 + 0.49 * r[1]) for r in R]
            F += [(o, o + 1 + i, o + 1 + (i + 1) % 10) for i in range(10)]
        B.notes["manholes"] = len(c)
    if F:
        B.g.add("det_iron", V, F, U, "vis")
