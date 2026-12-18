"""
roundabouts.py - every roundabout of the open-world map built as ONE piece.

Before, a roundabout was stitched together from the loop road's ribbon (where the loop runs round it), the street
ring pieces, junction aprons and separate paint: their edges left grass gaps, their heights small steps. Now each
roundabout (OSM junction=roundabout, fitted circle) gets:
  - one levelled plane (z = a x + b y + z0): from the loop road's profile where the loop runs round it, else from
    the solved heights of its ring; the street solver pins every arm to that plane where it meets the ring
  - one triangulated mesh: the circulatory carriageway (full 360 degrees, R +- W/2) plus a flared mouth for every
    arm - rounded kerb corners from the ring edge out to the arm's cut row MOUTH m outside the ring. The arm's own
    mesh (a street or the loop road) stops exactly at that row and shares its vertices, so there is no gap, no
    overlap, no step
  - the island (kerb + lawn), the inner and outer edge lines (the outer one broken at every mouth), give-way
    dashes across each entry lane, yield + roundabout signs
  - terrain points under the whole outline (nothing pokes through) and a ring lane for the CSP traffic
registry() is called once in build_track (before the terrain); the result lives in S["rbs"].
(c) OpenStreetMap contributors, ODbL.
"""
import math

import numpy as np

MOUTH = 4.0           # m from the ring's outer edge to the arm's cut row (the flare between belongs to the ring)
FILLET = 2.6          # m along the ring over which a mouth's kerb corner curves out
LIFT = 0.05           # the surface sits this high over the solved / plane height (as the street meshes)


# ------------------------------------------------------------------------------------------------ geometry helpers
def _arc(P):
    return np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]


def row_at(P, s):
    """centre point and unit left normal of polyline P at arc length s - the same interpolation streets.build uses
    for its rows, so the ring's mouth and the arm's last row share their vertices exactly"""
    import streets as ST
    _, nrm = ST._frame(P)
    L = _arc(P)
    j = int(np.clip(np.searchsorted(L, s) - 1, 0, len(P) - 2))
    f = float(np.clip((s - L[j]) / max(L[j + 1] - L[j], 1e-9), 0.0, 1.0))
    C = P[j] + (P[j + 1] - P[j]) * f
    N = nrm[j] * (1 - f) + nrm[j + 1] * f
    return C, N / max(float(np.linalg.norm(N)), 1e-9)


def _ang(c, p):
    return math.atan2(p[1] - c[1], p[0] - c[0])


def _wrap(a, ref):
    """angle a unwrapped to within (ref - pi, ref + pi]"""
    return ref + (a - ref + math.pi) % (2 * math.pi) - math.pi


def _in_poly(x, y, P):
    inside = np.zeros(len(x), bool)
    n = len(P)
    for i in range(n):
        x1, y1 = P[i]
        x2, y2 = P[(i + 1) % n]
        c = ((y1 > y) != (y2 > y)) & (x < (x2 - x1) * (y - y1) / ((y2 - y1) if y2 != y1 else 1e-12) + x1)
        inside ^= c
    return inside


def plane_fit(c, reach, X, Y, Z):
    """least-squares plane through (X, Y, Z) within `reach` of c: (a, b, z0), slopes limited to 6 %"""
    sel = np.hypot(X - c[0], Y - c[1]) < reach
    if sel.sum() < 4:
        k = int(np.argmin(np.hypot(X - c[0], Y - c[1])))
        return 0.0, 0.0, float(Z[k])
    A = np.c_[X[sel] - c[0], Y[sel] - c[1], np.ones(int(sel.sum()))]
    sol, *_ = np.linalg.lstsq(A, Z[sel], rcond=None)
    a, b = float(np.clip(sol[0], -0.06, 0.06)), float(np.clip(sol[1], -0.06, 0.06))
    return a, b, float(np.median(Z[sel] - a * (X[sel] - c[0]) - b * (Y[sel] - c[1])))


def plane_z(rb, P):
    P = np.asarray(P, float).reshape(-1, 2)
    a, b, z0 = rb["plane"]
    return a * (P[:, 0] - rb["c"][0]) + b * (P[:, 1] - rb["c"][1]) + z0


# ------------------------------------------------------------------------------------------------ registry
def registry(S, elements, to_local, L, log=print):
    """all roundabouts the open-world streets or the loop road use. L = dict(x, y, nx, ny, hw (per sample),
    rings=[(c, R, arc mask)] from build_track.snap_roundabouts). Arms: every street ending on the ring (cut MOUTH m
    out), and for a roundabout on the loop the loop road's way in and way out."""
    import town_extras as TE
    import streets as ST
    if not S or not S.get("ways"):
        return []
    ST.tables(S)
    ways = S["ways"]
    lx, ly = L["x"], L["y"]
    N = len(lx)
    out = []
    for cand in TE.find_roundabouts(elements, to_local, lambda a_, b_: (0, 0.0)):
        c, R = np.asarray(cand["c"], float), float(cand["R"])
        if cand.get("odd"):
            log("roundabout at (%.0f, %.0f) is no circle (%.1f m off one of %.1f m): keeps its real shape" % (c[0], c[1], cand["dev"], R))
            continue
        if any(math.hypot(*(c - rb["c"])) < 3.0 for rb in out):
            continue
        W = 7.0 if R >= 10.0 else 6.0
        r_in, r_out = R - W / 2, R + W / 2
        if r_in < 2.5:
            continue
        ring_ways = [n for n, w in enumerate(ways) if w.get("ring") and
                     float(np.median(np.abs(np.hypot(w["P"][:, 0] - c[0], w["P"][:, 1] - c[1]) - R))) < 3.0]
        on_loop = any(math.hypot(*(np.asarray(lc) - c)) < 3.0 for lc, _, _ in L.get("rings", ()))
        dl = np.hypot(lx - c[0], ly - c[1])
        if not ring_ways and not on_loop:
            continue                                   # outside the open-world streets
        if not on_loop and dl.min() < r_out + MOUTH + 8.0:
            continue                                   # a ring right beside the loop road: left as it was
        rb = dict(c=c, R=R, W=W, r_in=r_in, r_out=r_out, ring_ways=ring_ways, on_loop=on_loop, plane=None, arms=[])
        reach = r_out + MOUTH
        for n, w in enumerate(ways):
            if w.get("ring") or w["cls"] == "cycleway":
                continue
            P = w["P"]
            d = np.hypot(P[:, 0] - c[0], P[:, 1] - c[1])
            s_ = _arc(P)
            for e in (0, 1):
                k = 0 if e == 0 else len(P) - 1
                if d[k] > r_out + 1.5:
                    continue
                order = np.arange(len(P)) if e == 0 else np.arange(len(P))[::-1]

                def s_at(rho):                         # arc length where the way, going out, passes radius rho
                    prev = order[0]
                    for j in order[1:]:
                        if d[j] >= rho:
                            f = (rho - d[prev]) / max(d[j] - d[prev], 1e-9)
                            return float(s_[prev] + (s_[j] - s_[prev]) * np.clip(f, 0, 1))
                        prev = j
                    return None
                s_cut = s_at(reach)
                if s_cut is None:
                    continue                           # a stub that never leaves the ring area
                s_edge = s_at(r_out - 0.3)
                s_edge = s_cut if s_edge is None else s_edge
                C, Nn = row_at(P, s_cut)
                hw = w["w"] / 2
                into = (e == 1)                        # the way runs towards the ring
                entering = (not w.get("oneway")) or into
                # the way's real path from the cut row in to the ring (it may curve in): the mouth covers it
                s_in = np.r_[np.arange(s_cut, s_[-1], 1.0), s_[-1]] if e == 1 else np.r_[np.arange(s_cut, 0.0, -1.0), 0.0]
                rows = [row_at(P, float(sv)) for sv in s_in]
                rb["arms"].append(dict(kind="street", n=n, e=e, s=s_cut, s_edge=s_edge, C=C,
                                       E=np.array([C - Nn * hw, C, C + Nn * hw]), hw=hw, entering=entering,
                                       two_way=not w.get("oneway"), prio=w["prio"],
                                       path=np.array([r_[0] for r_ in rows]), pathN=np.array([r_[1] for r_ in rows])))
        if on_loop:
            run = np.nonzero(dl < reach)[0]
            if len(run):
                if run[-1] - run[0] + 1 != len(run):   # over the start of the loop
                    run = np.r_[run[run > N // 2], run[run <= N // 2]]
                for k, inward, dir_ in (((run[0] - 1) % N, run, 1.0), ((run[-1] + 1) % N, run[::-1], -1.0)):
                    C = np.array([lx[k], ly[k]])
                    Nn = np.array([L["nx"][k], L["ny"][k]])
                    hw = float(L["hw"][k])
                    pk = np.r_[k, inward]
                    on_c = np.nonzero(dl[pk] <= R + 0.5)[0]        # in as far as the ring's centre line
                    pk = pk[:max(2, int(on_c[on_c >= 1][0]) + 1 if (on_c >= 1).any() else len(pk))]
                    rb["arms"].append(dict(kind="loop", k=int(k), C=C, E=np.array([C - Nn * hw, C, C + Nn * hw]),
                                           hw=hw, entering=True, two_way=True, prio=9, dir=dir_,
                                           path=np.c_[lx[pk], ly[pk]], pathN=np.c_[L["nx"][pk], L["ny"][pk]],
                                           pathW=np.asarray(L["hw"], float)[pk]))
                rb["loop_run"] = run
        out.append(rb)
    for i, rb in enumerate(out):
        rb["id"] = i
        _outline(rb)
        rb["stubs"] = []
        # two mouths running into each other (arms close together, service roads at a shallow angle) make the
        # outline cross itself: first they become one wide mouth (joined straight between them)
        while _crossings(rb["outline"]):
            nx0 = _crossings(rb["outline"])
            best = None
            for j, a in enumerate(rb["arms"]):
                if a.get("merge_prev"):
                    continue
                a["merge_prev"] = True
                _outline(rb)
                nx_ = _crossings(rb["outline"])
                a["merge_prev"] = False
                if nx_ < nx0 and (best is None or nx_ < best[0]):
                    best = (nx_, j)
            if best is None:
                break
            rb["arms"][best[1]]["merge_prev"] = True
            _outline(rb)
            log("roundabout %d: two mouths joined into one" % i)
        # last resort: the least important arm has no mouth; it ends at the ring's edge
        while _crossings(rb["outline"]) and any(a["kind"] == "street" for a in rb["arms"]):
            cand = sorted([j for j, a in enumerate(rb["arms"]) if a["kind"] == "street"],
                          key=lambda j: (rb["arms"][j]["prio"], rb["arms"][j]["hw"]))
            best = None
            for j in cand:
                arms_ = rb["arms"]
                rb["arms"] = arms_[:j] + arms_[j + 1:]
                _outline(rb)
                nx_ = _crossings(rb["outline"])
                rb["arms"] = arms_
                if best is None or nx_ < best[0]:
                    best = (nx_, j)
                if nx_ == 0:
                    break
            stub = rb["arms"][best[1]]
            stub["s"] = stub["s_edge"]
            rb["stubs"].append(stub)
            rb["arms"] = rb["arms"][:best[1]] + rb["arms"][best[1] + 1:]
            _outline(rb)
            log("roundabout %d: an arm ends at the ring's edge without a mouth of its own (no room)" % i)
    S["rbs"] = out
    S["rb_arm"] = {(a["n"], a["e"]): (rb["id"], j) for rb in out for j, a in enumerate(rb["arms"]) if a["kind"] == "street"}
    S["rb_cut_s"] = {(a["n"], a["e"]): a["s"] for rb in out for a in list(rb["arms"]) + rb["stubs"] if a["kind"] == "street"}
    log("roundabouts: %d built as one piece (%d on the loop road), %d arms" % (
        len(out), sum(rb["on_loop"] for rb in out), sum(len(rb["arms"]) for rb in out)))
    return out


def _crossings(O):
    """number of crossing edge pairs of the closed polygon O"""
    n = len(O)
    A, B = O, np.roll(O, -1, axis=0)
    cnt = 0
    for i in range(n):
        a, b = A[i], B[i]
        j = np.arange(i + 2, n)
        if i == 0:
            j = j[j != n - 1]
        if not len(j):
            continue
        c, d = A[j], B[j]

        def cr(p, q, r):
            return (q[..., 0] - p[..., 0]) * (r[..., 1] - p[..., 1]) - (q[..., 1] - p[..., 1]) * (r[..., 0] - p[..., 0])
        hit = (cr(a, b, c) * cr(a, b, d) < 0) & (cr(c, d, a[None]) * cr(c, d, b[None]) < 0)
        cnt += int(hit.sum())
    return cnt


def _edge_line(a, sign):
    """an arm's edge (sign -1: the side of E[0], +1: E[2]) from its cut row in to the ring, (n, 2)"""
    P, Nn = a["path"], a["pathN"]
    W = a.get("pathW")
    W = np.full(len(P), a["hw"]) if W is None else np.asarray(W, float)
    Ed = P + Nn * (sign * W)[:, None]
    Ed[0] = a["E"][0 if sign < 0 else 2]               # exactly the shared cut-row point
    return Ed


def _cross(c, r, Ed):
    """where the line Ed (cut row first, going in) first comes inside radius r: (arc length along Ed, point); if it
    never does, its point nearest the centre"""
    d = np.hypot(Ed[:, 0] - c[0], Ed[:, 1] - c[1])
    s = _arc(Ed)
    ins = np.nonzero(d < r)[0]
    if not len(ins):
        k = int(np.argmin(d))
        return float(s[k]), Ed[k].copy()
    i = int(ins[0])
    if i == 0:
        return 0.0, Ed[0].copy()
    f = float((d[i - 1] - r) / max(d[i - 1] - d[i], 1e-9))
    return float(s[i - 1] + (s[i] - s[i - 1]) * f), Ed[i - 1] + (Ed[i] - Ed[i - 1]) * f


def _fillet_ctrl(c, A, X, Fp):
    """control point of a kerb corner from the ring's edge at A to the arm's edge at Fp: where the circle's tangent at
    A meets the arm's edge line, so the corner leaves the ring tangentially (with X, the edge's crossing of the circle,
    the corner cut a few cm into the ring and the joint there had a kink)"""
    rA = A - c
    T = np.array([-rA[1], rA[0]]) / max(float(np.linalg.norm(rA)), 1e-9)
    if float(np.dot(X - A, T)) < 0:
        T = -T
    D = X - Fp
    L = float(np.linalg.norm(D))
    if L < 0.05:
        return X
    D = D / L
    det = T[0] * (-D[1]) - T[1] * (-D[0])
    if abs(det) < 1e-6:
        return X
    rhs = Fp - A
    t = (rhs[0] * (-D[1]) - rhs[1] * (-D[0])) / det
    u = (T[0] * rhs[1] - T[1] * rhs[0]) / det
    if 0.0 < t < 2.5 * FILLET and 0.0 < u < L + 1.0:
        return A + t * T
    return X


def _proj(P, Nn, Q):
    """(arc length along the polyline P, signed offset along its unit normals Nn) of points Q (n, 2)"""
    Q = np.asarray(Q, float).reshape(-1, 2)
    s = _arc(P)
    A, AB = P[:-1], P[1:] - P[:-1]
    L2 = np.maximum((AB ** 2).sum(1), 1e-12)
    t = np.clip(((Q[:, None, :] - A[None]) * AB[None]).sum(2) / L2[None], 0.0, 1.0)
    Fo = A[None] + t[..., None] * AB[None]
    k = np.argmin(np.hypot(Q[:, None, 0] - Fo[..., 0], Q[:, None, 1] - Fo[..., 1]), axis=1)
    r_ = np.arange(len(Q))
    tk = t[r_, k]
    Nq = Nn[k] * (1 - tk)[:, None] + Nn[k + 1] * tk[:, None]
    Nq /= np.maximum(np.linalg.norm(Nq, axis=1, keepdims=True), 1e-9)
    return s[k] + tk * np.sqrt(L2[k]), ((Q - Fo[r_, k]) * Nq).sum(1)


def _outline(rb):
    """the ring's outer outline, counter-clockwise: the outer circle, and at every arm a rounded mouth out to the
    arm's cut row (whose three points are kept as they are). rb["outline"] (n, 2), rb["shared"] {index: (arm, j)},
    rb["mouths"] [(angle from, angle to)] on the outer circle (the outer edge line breaks there)"""
    c, r_out = rb["c"], rb["r_out"]
    arms = rb["arms"]
    # each mouth follows its arm's real path: both kerb lines run along the arm's edges (the way may curve or come in
    # at a slant) from the cut row to where they meet the ring's outer edge, and round off onto the circle there
    for a in arms:
        ends = {}
        for sign, j in ((-1, 0), (1, 2)):
            Ed = _edge_line(a, sign)
            sx, X = _cross(c, r_out, Ed)
            ends[j] = (Ed, sx, X)
        _, Xc = _cross(c, r_out, a["path"])
        th = _ang(c, Xc)                               # where the arm's centre line meets the ring
        pa, pb = _wrap(_ang(c, ends[0][2]), th), _wrap(_ang(c, ends[2][2]), th)
        a["lo"], a["hi"] = (0, 2) if pa < pb else (2, 0)
        a["th"] = th
        a["phi_lo"], a["phi_hi"] = min(pa, pb), max(pa, pb)
        a["al_lo"] = a["phi_lo"] - FILLET / r_out
        a["al_hi"] = a["phi_hi"] + FILLET / r_out
        a["_edge"] = ends
    order = sorted(range(len(arms)), key=lambda i: arms[i]["th"] % (2 * math.pi))
    pts, shared, mouths = [], {}, []

    def circ(t):
        return c + r_out * np.array([math.cos(t), math.sin(t)])

    def bez(A, K, E, m=6):
        return [(1 - t) ** 2 * A + 2 * (1 - t) * t * K + t * t * E for t in np.linspace(0, 1, m + 2)[1:-1]]

    def corner_out(a, j, al):
        """the ring's edge at angle al, a rounded kerb corner onto the arm's edge j where it meets the ring, then out
        along that edge up to (not including) its cut-row point"""
        Ed, sx, X = a["_edge"][j]
        s = _arc(Ed)
        sF = max(sx - FILLET, 0.0)
        Fp = np.array([np.interp(sF, s, Ed[:, 0]), np.interp(sF, s, Ed[:, 1])])
        A = circ(al)
        out = [A] + bez(A, _fillet_ctrl(c, A, X, Fp), Fp)
        if sF > 0.05:
            out.append(Fp)
            out += [Ed[k] for k in range(len(Ed) - 1, 0, -1) if s[k] < sF - 0.05]
        return out
    if not order:
        n = max(48, int(2 * math.pi * r_out / 1.5))
        rb["outline"] = np.array([circ(t) for t in np.linspace(0, 2 * math.pi, n, endpoint=False)])
        rb["shared"], rb["mouths"] = {}, []
        return
    # unwrapped angles, increasing from the first mouth
    base = arms[order[0]]["al_lo"]
    seq = []
    for i in order:
        a = arms[i]
        sh = base + ((a["al_lo"] - base) % (2 * math.pi)) - a["al_lo"]
        seq.append((i, a["al_lo"] + sh, a["phi_lo"] + sh, a["phi_hi"] + sh, a["al_hi"] + sh))
    fm = {i for i, a_ in enumerate(arms) if a_.get("merge_prev")}
    nq_ = len(seq)

    def join(q):
        """how arm seq[q] joins the next one round the ring: "arc" (its corner, the ring's edge, the next corner),
        "valley" (their corners overlap: one rounded kerb curve from one arm's edge down to the ring between them and
        out along the next arm's edge) or "straight" (the edges meet before the ring, or the outline would cross
        itself: joined straight between the cut rows)"""
        _, _, _, ph_hi, al_hi = seq[q]
        w_ = 2 * math.pi if q == nq_ - 1 else 0.0
        n_i, n_al_lo, n_ph_lo = seq[(q + 1) % nq_][0], seq[(q + 1) % nq_][1] + w_, seq[(q + 1) % nq_][2] + w_
        if n_i in fm:
            return "straight", None
        if n_al_lo > al_hi:
            return "arc", None
        if n_ph_lo > ph_hi + 0.5 / r_out:
            return "valley", (ph_hi + n_ph_lo) / 2
        return "straight", None
    joins = [join(q) for q in range(nq_)]
    for q, (i, al_lo, ph_lo, ph_hi, al_hi) in enumerate(seq):
        a = arms[i]
        j_in = joins[q - 1][0]                        # how the previous arm joined this one
        # the joint between the arm's paving and the ring's (round the outer circle, across the mouth): from where
        # this mouth's kerb corner leaves the circle to where the next one does
        k_out, m_out = joins[q]
        a["seam"] = (_wrap({"arc": al_lo, "valley": joins[q - 1][1]}.get(j_in, ph_lo), ph_lo),
                     _wrap({"arc": al_hi, "valley": m_out}.get(k_out, ph_hi), ph_hi),
                     j_in != "straight", k_out != "straight")
        if j_in == "arc":                             # the ring's edge, then the kerb corner out to the cut row
            pts += corner_out(a, a["lo"], al_lo)
        for j in (a["lo"], 1, a["hi"]):
            shared[len(pts)] = (i, j)
            pts.append(a["E"][j])
        kind, al_m = joins[q]
        nxt = seq[(q + 1) % nq_]
        if kind == "arc":                             # in along the edge, a corner, then the ring's edge to the next mouth
            pts += corner_out(a, a["hi"], al_hi)[::-1]
            nxt_lo = nxt[1] + (2 * math.pi if q == nq_ - 1 else 0.0)
            span = nxt_lo - al_hi
            m = max(1, int(span * r_out / 1.5))
            pts += [circ(al_hi + span * t / m) for t in range(1, m)]
            mouths.append((al_lo if j_in == "arc" else None, al_hi))
        else:
            if kind == "valley":
                b = arms[nxt[0]]
                pts += corner_out(a, a["hi"], al_m)[::-1] + corner_out(b, b["lo"], al_m)[1:]
            mouths.append((al_lo if j_in == "arc" else None, None))
    rb["outline"] = np.array(pts)
    rb["shared"] = shared
    rb["joins"] = [k for k, _ in joins]
    # outer edge line: breaks from each mouth's (or joined group's) first corner to its last corner - starting at a
    # group's first mouth, so a group over the start of the list is not lost
    spans, cur = [], None
    st = next((q for q, (lo, _) in enumerate(mouths) if lo is not None), None)
    if st is not None:
        for q in range(nq_):
            lo, hi = mouths[(st + q) % nq_]
            if lo is not None:
                cur = lo
            if hi is not None and cur is not None:
                while hi < cur:
                    hi += 2 * math.pi
                spans.append((cur, hi))
                cur = None
    rb["mouths"] = spans


# ------------------------------------------------------------------------------------------------ heights
def fit_street_planes(S, log=print):
    """after a first street solve: the plane of every roundabout not on the loop, from its ring's solved heights"""
    n = 0
    off = np.cumsum([0] + [len(w["P"]) for w in S["ways"]])
    for rb in S.get("rbs", ()):
        if rb["plane"] is not None:
            continue
        idx = np.concatenate([np.arange(off[w], off[w + 1]) for w in rb["ring_ways"]]) if rb["ring_ways"] else None
        if idx is None or len(idx) < 4:
            rb["plane"] = (0.0, 0.0, float(np.median(S["sz"][np.hypot(S["sx"] - rb["c"][0], S["sy"] - rb["c"][1]) < rb["r_out"] + 8])))
        else:
            rb["plane"] = plane_fit(rb["c"], rb["r_out"] + 1.0, S["sx"][idx], S["sy"][idx], S["sz"][idx])
        n += 1
    if n:
        log("roundabouts: %d levelled on their ring's heights" % n)
    return n


def planes(S):
    """for streets.solve_heights: (c, R, a, b, z0) - arms are pinned to the plane up to R + 4 m"""
    return [(rb["c"], rb["R"]) + tuple(rb["plane"]) for rb in S.get("rbs", ()) if rb["plane"] is not None]


def override(rb, P, H):
    """the surface inside the ring is its plane; over the MOUTH m out to the arms' cut rows it blends to the
    streets' own surface (applied in streets.surface_z)"""
    d = np.hypot(P[:, 0] - rb["c"][0], P[:, 1] - rb["c"][1])
    near = d < rb["r_out"] + MOUTH
    if not near.any():
        return H
    t = np.clip((rb["r_out"] + MOUTH - d[near]) / MOUTH, 0.0, 1.0)
    al = t * t * (3 - 2 * t)
    zp = plane_z(rb, P[near])
    h = H[near]
    H = H.copy()
    H[near] = np.where(np.isfinite(h), al * zp + (1 - al) * h, zp)
    return H


def in_outline(S, P, margin=0.0):
    """bool mask: points inside a roundabout's outline (+ margin m)"""
    P = np.asarray(P, float).reshape(-1, 2)
    m = np.zeros(len(P), bool)
    for rb in S.get("rbs", ()):
        c = rb["c"]
        ext = rb["r_out"] + MOUTH + 12.0 + margin
        sel = np.nonzero(np.hypot(P[:, 0] - c[0], P[:, 1] - c[1]) < ext)[0]
        if not len(sel):
            continue
        O = rb["outline"]
        if margin > 0:
            O = c + (O - c) * (1.0 + margin / np.maximum(np.hypot(*(O - c).T), 1.0))[:, None]
        m[sel[_in_poly(P[sel, 0], P[sel, 1], O)]] = True
    return m


def terrain_points(S, loop_z=None):
    """ground under every roundabout: the outline at the surface, a 2.5 m grid 8 cm under it, the island at the
    plane. Returns (P (n, 2), Z (n,))"""
    import streets as ST
    Ps, Ds = [], []
    for rb in S.get("rbs", ()):
        O = rb["outline"]
        ol = []
        for i in range(len(O)):
            a, b = O[i], O[(i + 1) % len(O)]
            m = max(1, int(math.ceil(float(np.hypot(*(b - a))) / 1.5)))
            ol += [a + (b - a) * t / m for t in range(m)]
        ol = np.array(ol)
        x0, y0 = O.min(0)
        x1, y1 = O.max(0)
        gx, gy = np.meshgrid(np.arange(x0 + 1.25, x1, 2.5), np.arange(y0 + 1.25, y1, 2.5))
        G = np.c_[gx.ravel(), gy.ravel()]
        G = G[_in_poly(G[:, 0], G[:, 1], O)]
        Ps += [ol, G]
        Ds += [np.zeros(len(ol)), np.full(len(G), 0.08)]
    if not Ps:
        return np.zeros((0, 2)), np.zeros(0)
    P, D = np.vstack(Ps), np.concatenate(Ds)
    Z = ST._z_fill(S, P)
    if loop_z is not None:
        zl, de = loop_z(P)
        wb = ST.loop_w(de)
        Z = Z * (1 - wb) + (np.asarray(zl) - 0.03) * wb
    return P, Z - D


def island_h(ri, r):
    """height of the island's lawn over its kerb's foot at distance r from the centre (city._island draws it)"""
    return np.interp(r, [0.0, 0.6 * ri, ri - 0.4, ri], [0.16 + min(1.0, ri * 0.07), 0.16 + min(0.7, ri * 0.05), 0.16, 0.16])


def island_ground(S, pts, zp, log=print):
    """the ground under the islands: 7 cm under the lawn all over (its own triangles stood through the lawn in spikes)"""
    n0 = 0
    for rb in S.get("rbs", ()):
        if rb.get("plane") is None:
            continue
        c, ri = rb["c"], rb["r_in"]
        out = np.hypot(pts[:, 0] - c[0], pts[:, 1] - c[1]) > ri - 0.05
        n0 += int((~out).sum())
        Q = [np.zeros((1, 2))]
        for r in np.r_[np.arange(2.0, ri - 1.2, 2.0), 0.6 * ri, ri - 0.4, ri - 0.12]:
            a = np.linspace(0, 2 * math.pi, max(8, int(2 * math.pi * r / 2.0)), endpoint=False)
            Q.append(r * np.c_[np.cos(a), np.sin(a)])
        Q = np.vstack(Q)
        r = np.hypot(Q[:, 0], Q[:, 1])
        Q = Q + c
        z = plane_z(rb, Q) + LIFT - 0.03 + island_h(ri, r) - 0.07 - np.where(r > ri - 0.3, 0.06, 0.0)
        pts, zp = np.vstack([pts[out], Q]), np.r_[zp[out], z]
    log("roundabouts: the ground of %d islands laid under their lawn (%d points before)" % (len(S.get("rbs", ())), n0))
    return pts, zp


# ------------------------------------------------------------------------------------------------ meshes
def _surf(B, S, P):
    import streets as ST
    return ST.ribbon_z(B, S, P, prio=0, lift=LIFT, extra=0.0, flat=True)


def build(B, S):
    """the ring + mouths mesh, island, lines, give-way dashes and signs of every roundabout"""
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    import city as CT
    n_rb = 0
    for rb in S.get("rbs", ()):
        c, r_in, r_out = rb["c"], rb["r_in"], rb["r_out"]
        if S.get("net") is not None:
            # the ring and its mouths are part of the one-piece road network (roadnet.py): here only the island,
            # its trees, the lines and the signs
            # the island lies on the ring's own finished asphalt: a plane through its inner edge (the height at the centre was
            # that of whatever street came nearest: Budapest ut's island hung 0.5-0.7 m over its road)
            import roadnet as NETi
            a_ = np.linspace(0, 2 * math.pi, 48, endpoint=False)
            Qi = c + (r_in + 0.15) * np.c_[np.cos(a_), np.sin(a_)]
            zi = np.asarray(NETi.height(B, S, Qi), float)
            sol_ = np.linalg.lstsq(np.c_[Qi - c, np.ones(len(Qi))], zi, rcond=None)[0]
            off_ = float(np.abs(np.c_[Qi - c, np.ones(len(Qi))] @ sol_ - zi).max())
            B.notes["island_off_ring_cm"] = max(B.notes.get("island_off_ring_cm", 0), int(round(off_ * 100)))
            CT._island(B, c, r_in, float(sol_[2]) - 0.03, (float(sol_[0]), float(sol_[1])))
            if r_in > 5.0:
                for a_ in np.linspace(0, 2 * math.pi, 3, endpoint=False):
                    q = c + 0.35 * r_in * np.array([math.cos(a_ + 0.4), math.sin(a_ + 0.4)])
                    B.extra_trees.append((float(q[0]), float(q[1]), 0.75))
            _paint(B, S, rb)
            _signs(B, rb, CT)
            n_rb += 1
            continue
        O = rb["outline"]
        nb = len(O)
        n_in = max(32, int(2 * math.pi * r_in / 1.5))
        ang = np.linspace(0, 2 * math.pi, n_in, endpoint=False)
        IN = c + r_in * np.c_[np.cos(ang), np.sin(ang)]
        x0, y0 = O.min(0)
        x1, y1 = O.max(0)
        gx, gy = np.meshgrid(np.arange(x0 + 1.0, x1, 2.0), np.arange(y0 + 1.0, y1, 2.0))
        G = np.c_[gx.ravel(), gy.ravel()]
        G = G[_in_poly(G[:, 0], G[:, 1], O) & (np.hypot(G[:, 0] - c[0], G[:, 1] - c[1]) > r_in + 0.6)]
        # joints as mesh edges: the ring's outer edge across every mouth (the arm's paving meets the ring's there, as
        # on a real roundabout) and, for the loop road's arms, its edges from the kerb corner in to the ring (its own
        # lined asphalt runs on up to the ring)
        lines = []
        for a in rb["arms"]:
            lo, hi, lo_ok, hi_ok = a["seam"]
            m = max(2, int(math.ceil((hi - lo) * r_out / 1.0)))
            lines.append([c + r_out * np.array([math.cos(lo + (hi - lo) * t / m), math.sin(lo + (hi - lo) * t / m)])
                          for t in range(m + 1)])
            if a["kind"] == "loop":
                for j in (0, 2):
                    Ed, sx, X = a["_edge"][j]
                    s = _arc(Ed)
                    s0 = max(sx - FILLET, 0.0) if (lo_ok if j == a["lo"] else hi_ok) else 0.0
                    Fp = np.array([np.interp(s0, s, Ed[:, 0]), np.interp(s0, s, Ed[:, 1])])
                    lines.append([Fp] + [Ed[k] for k in range(len(Ed)) if s0 + 0.05 < s[k] < sx - 0.05] + [X])
        LP = np.array([p for ln in lines for p in ln]) if lines else np.zeros((0, 2))
        # keep grid points off the outline and the joints (slivers)
        if len(G):
            Ref = np.vstack([O, LP]) if len(LP) else O
            dmin = np.min(np.hypot(G[:, None, 0] - Ref[None, :, 0], G[:, None, 1] - Ref[None, :, 1]), axis=1)
            G = G[dmin > 0.8]
        allp = np.vstack([O, IN] + ([LP] if len(LP) else []) + ([G] if len(G) else []))
        edges = [(i, (i + 1) % nb) for i in range(nb)] + [(nb + i, nb + (i + 1) % n_in) for i in range(n_in)]
        o_ = nb + n_in
        for ln in lines:
            edges += [(o_ + t, o_ + t + 1) for t in range(len(ln) - 1)]
            o_ += len(ln)
        try:
            ov, _, of, orig, _, _ = delaunay_2d_cdt([Vector(p) for p in allp.tolist()], edges, [], 0, 1e-5)
        except Exception as e:  # noqa
            print("roundabout %d: triangulation failed: %s" % (rb["id"], e))
            continue
        ov = np.array([(v[0], v[1]) for v in ov])
        F = np.array([f for f in of if len(f) == 3], np.int64)
        if not len(F):
            continue
        cen = ov[F].mean(1)
        keep = _in_poly(cen[:, 0], cen[:, 1], O) & (np.hypot(cen[:, 0] - c[0], cen[:, 1] - c[1]) > r_in)
        F = F[keep]
        z = _surf(B, S, ov)
        # the arms' cut rows: exactly the arm mesh's vertices (street rows stored by streets.build, loop rows = loop
        # road vertices)
        first = [o[0] if len(o) else -1 for o in orig]
        cuts = S.get("rb_cut", {})
        for vi, src in enumerate(first):
            if 0 <= src < nb and src in rb["shared"]:
                ai, j = rb["shared"][src]
                a = rb["arms"][ai]
                if a["kind"] == "loop":
                    z[vi] = float(B.cz[a["k"]])
                elif (a["n"], a["e"]) in cuts:
                    z[vi] = float(cuts[(a["n"], a["e"])][j][2])
        V = np.c_[ov, z]
        P3 = V[F]
        cz = (P3[:, 1, 0] - P3[:, 0, 0]) * (P3[:, 2, 1] - P3[:, 0, 1]) - (P3[:, 2, 0] - P3[:, 0, 0]) * (P3[:, 1, 1] - P3[:, 0, 1])
        F[cz < 0] = F[cz < 0][:, [0, 2, 1]]
        for mat, Vx, UVx in _paving(B, rb, V, F):
            B.g.add(mat, Vx, np.arange(len(Vx)).reshape(-1, 3), UVx, "road")
        zc = float(_surf(B, S, c[None])[0])
        CT._island(B, c, r_in, zc - 0.03)
        if r_in > 5.0:
            for a_ in np.linspace(0, 2 * math.pi, 3, endpoint=False):
                q = c + 0.35 * r_in * np.array([math.cos(a_ + 0.4), math.sin(a_ + 0.4)])
                B.extra_trees.append((float(q[0]), float(q[1]), 0.75))
        _paint(B, S, rb)
        _signs(B, rb, CT)
        n_rb += 1
    B.notes["roundabouts_one_piece"] = n_rb


LOOP_MATS = ("road_asphalt", "road_asphalt_b", "road_asphalt_r")     # build_track's loop road materials by kind


def _dist_line(P, Q):
    """distance of points Q (n, 2) from the polyline P"""
    A, AB = P[:-1], P[1:] - P[:-1]
    L2 = np.maximum((AB ** 2).sum(1), 1e-12)
    t = np.clip(((Q[:, None, :] - A[None]) * AB[None]).sum(2) / L2[None], 0.0, 1.0)
    Fo = A[None] + t[..., None] * AB[None]
    return np.hypot(Q[:, None, 0] - Fo[..., 0], Q[:, None, 1] - Fo[..., 1]).min(1)


def _paving(B, rb, V, F):
    """material and UVs per triangle -> [(material, vertices (3n, 3), uv (3n, 2))].
    The ring: asphalt running round it like a road (2.52 m across, 12 m along the circle - the street meshes' scale).
    A mouth carries on its arm's own paving up to the ring's outer edge: a street's asphalt with the street mesh's UVs
    continued in from the cut row (before, the texture jumped there, 4 m outside the ring), the loop road's own lined
    material with its UVs continued (its edge lines and centre dashes run on to the ring), its kerb corners ring
    asphalt. The joints left are the ring's outer edge (mesh edges there) and, beside the loop road, its edge lines."""
    c, r_in, r_out = rb["c"], rb["r_in"], rb["r_out"]
    arms = rb["arms"]
    cen = V[F].mean(1)[:, :2]
    rc = np.hypot(cen[:, 0] - c[0], cen[:, 1] - c[1])
    owner = np.full(len(F), -1)
    strip = np.zeros(len(F), bool)
    out_ = np.nonzero(rc > r_out + 1e-3)[0]
    if len(out_) and arms:
        Q = cen[out_]
        for ai, a in enumerate(arms):
            sides = []
            for j in (a["lo"], a["hi"]):
                Ed, sx, X = a["_edge"][j]
                s = _arc(Ed)
                sides.append(np.array([Ed[k] for k in range(len(Ed)) if s[k] < sx - 0.05] + [X]))
            p0, p1 = a["phi_lo"], a["phi_hi"]
            tt = np.linspace(p0, p1, max(2, int(math.ceil((p1 - p0) * r_out))) + 1)
            poly = np.vstack([sides[0], c + r_out * np.c_[np.cos(tt), np.sin(tt)], sides[1][::-1]])
            ins = _in_poly(Q[:, 0], Q[:, 1], poly) & (owner[out_] < 0)
            owner[out_[ins]] = ai
            strip[out_[ins]] = True
        rest = out_[owner[out_] < 0]
        if len(rest):
            owner[rest] = np.argmin(np.stack([_dist_line(a["path"], cen[rest]) for a in arms], 1), 1)
    kinds, s_arc = B.c.get("road_kind"), B.c.get("s_arc")
    TL = float(B.c.get("tex_road_len", 12.0))
    is_loop = np.array([a["kind"] == "loop" for a in arms] + [False])
    lo_own = is_loop[np.where(owner >= 0, owner, len(arms))]
    ring = (owner < 0) | (lo_own & (~strip | (kinds is None) | (s_arc is None)))
    out = []
    sel = np.nonzero(ring)[0]
    if len(sel):
        Vx = V[F[sel]].reshape(-1, 3)
        rr = np.hypot(Vx[:, 0] - c[0], Vx[:, 1] - c[1])
        th = np.arctan2(Vx[:, 1] - c[1], Vx[:, 0] - c[0]).reshape(-1, 3)
        th = th[:, :1] + (th - th[:, :1] + math.pi) % (2 * math.pi) - math.pi     # per triangle: no smear at the wrap
        n_t = max(1, round(2 * math.pi * rb["R"] / 12.0))     # whole tiles round the ring: no seam where it closes
        out.append(("det_asphalt", Vx, np.c_[(rr - r_in) / 2.52, th.reshape(-1) * n_t / (2 * math.pi)]))
    for ai, a in enumerate(arms):
        sel = np.nonzero((owner == ai) & ~ring)[0]
        if not len(sel):
            continue
        Vx = V[F[sel]].reshape(-1, 3)
        t, o = _proj(a["path"], a["pathN"], Vx[:, :2])
        if a["kind"] == "street":
            out.append(("det_asphalt", Vx, np.c_[(o + a["hw"]) / 2.52,
                                                 ((a["s"] + t) if a["e"] == 1 else (a["s"] - t)) / 12.0]))
        else:
            k, hw = a["k"], a["hw"]
            s0 = float(s_arc[k])
            out.append((LOOP_MATS[int(kinds[k])], Vx,
                        np.c_[(o + hw) / (2 * hw), (s0 + a["dir"] * t) / TL - math.floor(s0 / TL)]))
    return out


def _strip(B, S, pts, normals, width, zlift=0.012):
    """painted strip along pts (n, 2), across `normals`"""
    if len(pts) < 2:
        return
    z = _surf(B, S, pts) + zlift
    V, F, UV = [], [], []
    for j in range(len(pts)):
        a, b = pts[j] - normals[j] * width / 2, pts[j] + normals[j] * width / 2
        V += [(a[0], a[1], z[j]), (b[0], b[1], z[j])]
        UV += [(0.0, j * 0.2), (1.0, j * 0.2)]
    for j in range(len(pts) - 1):
        b0 = 2 * j
        F += [[b0, b0 + 2, b0 + 3], [b0, b0 + 3, b0 + 1]]
    V, F = np.array(V), np.array(F)
    p0, p1, p2 = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    dn = np.cross(p1 - p0, p2 - p0)[:, 2] < 0
    F[dn] = F[dn][:, [0, 2, 1]]
    B.g.add("det_paint", V, F, UV, "vis")


def _paint(B, S, rb):
    c, r_in, r_out = rb["c"], rb["r_in"], rb["r_out"]
    # inner edge line all round the island
    n = max(48, int(2 * math.pi * r_in / 0.5))
    t = np.linspace(0, 2 * math.pi, n + 1)
    U = np.c_[np.cos(t), np.sin(t)]
    _strip(B, S, c + U * (r_in + 0.35), U, 0.15)
    # outer edge line between the mouths
    spans = rb["mouths"]
    if not spans and not rb["arms"]:
        t = np.linspace(0, 2 * math.pi, int(2 * math.pi * r_out) + 1)
        U = np.c_[np.cos(t), np.sin(t)]
        _strip(B, S, c + U * (r_out - 0.35), U, 0.15)
    for q, (lo, hi) in enumerate(spans):
        nlo = spans[(q + 1) % len(spans)][0]
        while nlo <= hi:
            nlo += 2 * math.pi
        a0, a1 = hi + 0.6 / r_out, nlo - 0.6 / r_out
        if a1 - a0 < 1.0 / r_out:
            continue
        t = np.linspace(a0, a1, max(2, int((a1 - a0) * r_out / 0.5) + 1))
        U = np.c_[np.cos(t), np.sin(t)]
        _strip(B, S, c + U * (r_out - 0.35), U, 0.15)
    # give-way dashes across each entry lane, 0.6 m outside the ring edge: from the arm's centre to its right-hand
    # edge seen from the arm (the counter-clockwise side), the whole width on a one-way way in
    for a in rb["arms"]:
        if not a["entering"]:
            continue
        th = a["th"]
        p_lo, p_hi = a["phi_lo"], a["phi_hi"]
        lo = th if a["two_way"] else p_lo
        rr = r_out + 0.6
        u = lo + 0.15 / rr
        while u + 0.5 / rr <= p_hi - 0.2 / rr:
            t = np.array([u, u + 0.5 / rr])           # a dash: 0.5 m along the ring, 0.3 m deep
            U = np.c_[np.cos(t), np.sin(t)]
            _strip(B, S, c + U * rr, U, 0.3)
            u += 1.0 / rr


def _signs(B, rb, CT):
    c = rb["c"]
    for a in rb["arms"]:
        if not a["entering"]:
            continue
        e_hi = a["E"][a["hi"]]                       # the arm's right-hand edge, seen driving in
        out = a["C"] - c
        out = out / max(float(np.linalg.norm(out)), 1e-9)
        side = e_hi - a["C"]
        side = side / max(float(np.linalg.norm(side)), 1e-9)
        q = e_hi + side * 1.0 + out * 0.5
        if B.road_dist(float(q[0]), float(q[1])) > B.hw + 0.3:
            CT.sign(B, q, out, ["det_sg_yield", "det_sg_r_roundabout"], h_top=2.6, size=0.6)


def road_cells(S, step=1.0):
    """(points, heights rel. to nothing) of the roundabout surfaces, for detail_build's nothing-on-the-road cut"""
    import streets as ST
    out = []
    for rb in S.get("rbs", ()):
        O = rb["outline"]
        x0, y0 = O.min(0)
        x1, y1 = O.max(0)
        gx, gy = np.meshgrid(np.arange(x0, x1, step), np.arange(y0, y1, step))
        G = np.c_[gx.ravel(), gy.ravel()]
        G = G[_in_poly(G[:, 0], G[:, 1], O) & (np.hypot(G[:, 0] - rb["c"][0], G[:, 1] - rb["c"][1]) > rb["r_in"] + 0.3)]
        if len(G):
            out.append((G, ST._z_fill(S, G)))
    return out
