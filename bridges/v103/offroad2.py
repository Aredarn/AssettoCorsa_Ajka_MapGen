"""offroad.py <out.kn5> <in.kn5> <tri.npz from onroad.py --tri> <spots.json> <region>: takes things off the carriageway in a finished kn5.
spots.json: {region: [[x, y, radius, what, why], ...]}
  what "post": every small piece (up to 3.5 m across: a sign, its post, a lamp, a pole) that onroad.py found in the lane within the radius goes, and the other
               small pieces that touch it (the post of a sign, the pole of a lamp's arm);
       "cut":  only the triangles found on the lane go (a rail or fence end, a strip of paving);
       "curb": the kerb faces (meshes CURB_*) found on a side road's asphalt, in the whole region: the village pavements' kerb of the main road ran on,
               3-9 cm high, across the mouths of the side roads;
       "piece": like post, for one bigger thing (up to 12 m, a solar panel): only the pieces found in the lane;
       "shrink", f: the piece found in the lane (a mast's foundation slab) made smaller round its own middle, f times;
       "move", dx, dy [, materials]: every piece inside the square of +-radius goes dx, dy metres further (the hospital's helipad);
       "cars": the parked cars whose middle is within the radius go, nothing else;
       "all":  every piece whose middle is within the radius goes, whatever its size (a bus shelter).
Nothing else changes: other meshes byte for byte. The input is only read."""
import json, mmap, os, struct, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "v101"))
import drawmerge as D
SMALL = ("det_metal", "det_wood", "det_lamp", "det_sg_", "det_sign", "det_warn", "det_chevron", "det_priority", "det_busstop", "det_delineator", "det_adboard", "det_sig", "det_red_light",
         "det_green_light", "det_andrew", "det_limit", "det_concrete", "det_wire", "det_glass", "det_xing", "det_rs", "det_beacon", "det_stone")
ANY = SMALL + ("det_roof", "det_bench", "det_wall", "det_socle", "det_shop", "det_bus", "det_clad", "det_kerb", "det_paver", "det_door", "det_window", "det_car", "det_lm_helipad")
def comps(X, F):
    """a label per triangle: pieces joined by common corners"""
    _, w = np.unique(np.round(X * 500).astype(np.int64), axis=0, return_inverse=True); G = w.ravel()[F]; lab = np.arange(G.max() + 1)
    while True:
        m = lab[G].min(1); new = lab.copy(); np.minimum.at(new, G.ravel(), np.repeat(m, 3)); new = new[new]
        if (new == lab).all(): return lab[G[:, 0]]
        lab = new
def main(out, src, tri, spots, region):
    S = json.load(open(spots, encoding="utf-8")).get(region, []); B = np.load(tri)["T"]; f = open(src, "rb"); m = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    mats, kc, head, L = D.nodes(m); N = [i for i, q in enumerate(L) if q[3]]                    # (onroad.py counts the meshes only)
    Q = np.array([s[:2] for s in S], float).reshape(-1, 2); drop = {}; note = [[] for _ in S]; anchor = [[] for _ in S]
    def geo(i):
        vo, io, h = L[i][3]; A = np.ndarray((h[5], 11), "<f4", m, vo); X = np.c_[A[:, 0], -A[:, 2], A[:, 1]].astype(float); return X, np.ndarray((h[6], 3), "<u2", m, io).astype(np.int64)
    def cut(i, t, k, X, F):
        d = drop.setdefault(i, set()); t = [q for q in t.tolist() if q not in d]; d.update(t)
        if t: p = X[F[t]].reshape(-1, 3); note[k].append("%s %d tris %.1fx%.1fx%.1f m" % (mats[L[i][3][2][7]], len(t), *np.ptp(p, axis=0)))
    vmod = {}
    def kindof(mt): return mt.startswith(("det_metal", "det_wood", "det_fence", "det_kerb", "det_paver", "det_concrete", "det_asphalt", "det_gravel"))      # (v103: a cycle path's slab is det_asphalt)
    def shift(i, F_, k, c, fac, d, size):
        w = vmod.setdefault(i, {}); u = [q for q in np.unique(F_).tolist() if q not in w]
        for q in u: w[q] = (c, fac, d)
        if u: note[k].append("%s %d corners of a piece %.1f x %.1f m" % (mats[L[i][3][2][7]], len(u), *size[:2]))
    # the pieces found in the lane
    for im in np.unique(B[:, 0]).astype(int):
        i = N[im]; b = B[B[:, 0] == im]; X, F = geo(i); t = b[:, 1].astype(int); c = X[F[t]].mean(1); mt = mats[L[i][3][2][7]]; lb = None
        for k, s in enumerate(S):
            if s[3] == "all": continue
            if s[3] == "curb":
                if L[i][2].startswith("CURB"): cut(i, t, k, X, F)
                continue
            q = (np.hypot(*(c[:, :2] - Q[k]).T) < s[2]) | ((X[F[t]][:, :, :2] - Q[k] < s[2]).all((1, 2)) & (X[F[t]][:, :, :2] - Q[k] > -s[2]).all((1, 2)))
            if not q.any(): continue
            if s[3] == "cut":
                if kindof(mt): cut(i, t[q], k, X, F)
                continue
            if s[3] in ("move", "all", "cars"): continue
            if s[3] in ("piece", "shrink"):
                if not mt.startswith(ANY): continue
                if lb is None: lb = comps(X, F)
                for l in np.unique(lb[t[q]]):
                    tt = np.nonzero(lb == l)[0]; p = X[F[tt]].reshape(-1, 3); lo, hi = p.min(0), p.max(0)
                    if np.hypot(*(hi - lo)[:2]) > (12 if s[3] == "piece" else 20): continue
                    if s[3] == "piece": cut(i, tt, k, X, F)
                    else: shift(i, F[tt], k, ((lo + hi) / 2)[:2], s[5], (0, 0), hi - lo)
                continue
            if not mt.startswith(SMALL): continue
            if lb is None: lb = comps(X, F)
            for l in np.unique(lb[t[q]]):
                tt = np.nonzero(lb == l)[0]; p = X[F[tt]].reshape(-1, 3); lo, hi = p.min(0), p.max(0)
                if np.hypot(*(hi - lo)[:2]) <= 3.5: cut(i, tt, k, X, F); anchor[k].append((lo, hi))
    # the rest of the same post, and whole things: every small piece round the spot first, then those that touch what has gone
    P = [[] for _ in S]
    for i in N:
        h = L[i][3][2]; mt = mats[h[7]]
        if not mt.startswith(ANY) or not h[6] or not len(S): continue
        near = np.nonzero(np.hypot(Q[:, 0] - h[11], Q[:, 1] + h[13]) < h[14] + np.array([s[2] for s in S]) + 4)[0]
        X = None
        for k in near:
            s = S[k]
            if s[3] in ("cut", "curb", "piece", "shrink") or (s[3] == "post" and (not anchor[k] or not mt.startswith(SMALL))): continue
            if X is None: X, F = geo(i); c = X[F].mean(1); lb = None
            w = np.hypot(*(c[:, :2] - Q[k]).T) < s[2] + 4
            if not w.any(): continue
            if lb is None: lb = comps(X, F)
            for l in np.unique(lb[w]):
                tt = np.nonzero(lb == l)[0]; p = X[F[tt]].reshape(-1, 3); lo, hi = p.min(0), p.max(0); size = np.hypot(*(hi - lo)[:2])
                if s[3] == "cars":
                    if mt.startswith("det_car") and np.hypot(*((lo + hi)[:2] / 2 - Q[k])) < s[2] and size < 7: cut(i, tt, k, X, F)
                elif s[3] == "move":
                    if (np.abs(lo[:2] - Q[k]) < s[2]).all() and (np.abs(hi[:2] - Q[k]) < s[2]).all() and mt.startswith(tuple(s[7]) if len(s) > 7 else ("det_concrete", "det_lm_helipad")): shift(i, F[tt], k, (0, 0), 1.0, s[5:7], hi - lo)
                elif s[3] == "all":
                    if np.hypot(*((lo + hi)[:2] / 2 - Q[k])) < s[2] and size < 2 * s[2] + 1: cut(i, tt, k, X, F)
                elif size <= 3.5: P[k].append((i, tt, lo, hi))
    for k in range(len(S)):
        grow = True
        while grow:
            grow = False
            for q in list(P[k]):
                stone = mats[L[q[0]][3][2][7]].startswith(("det_stone", "det_concrete")) and np.hypot(*(q[3] - q[2])[:2]) < 3.4 and (q[3] - q[2])[2] < 2
                if stone and not (np.hypot(*(q[3] - q[2])[:2]) < 1.2 and any(np.hypot(*((q[2] + q[3] - a - b)[:2] / 2)) < 1.3 and np.hypot(*(b - a)[:2]) > 1.5 for a, b in anchor[k])): continue
                if any((q[2] < b + 0.12).all() and (q[3] > a - 0.12).all() for a, b in anchor[k]):
                    X, F = geo(q[0]); cut(q[0], q[1], k, X, F); anchor[k].append((q[2], q[3])); P[k] = [z for z in P[k] if z is not q]; grow = True
    tmp = out + ".off.tmp"; gone = 0; n = 0
    with open(tmp, "wb") as o:
        a = 0
        def upto(e):
            nonlocal a
            while a < e: z = min(e, a + (1 << 24)); o.write(m[a:z]); a = z
        for i in sorted(set(drop) | set(vmod)):
            s, e, nm, d = L[i]; vo, io, h = d; F = np.ndarray((h[6], 3), "<u2", m, io); k = np.ones(h[6], bool); k[list(drop.get(i, ()))] = False; n += (~k).sum()
            if not k.any(): upto(s); a = e; gone += 1; continue
            tail = bytearray(m[io + h[6] * 6:e])
            if i in vmod:
                A = np.ndarray((h[5], 11), "<f4", m, vo).copy()
                for q, (c, fac, dd) in vmod[i].items():                     # (AC axes: x, height, -y)
                    A[q, 0] = c[0] + (A[q, 0] - c[0]) * fac + dd[0]; A[q, 2] = -(c[1] + (-A[q, 2] - c[1]) * fac + dd[1])
                upto(vo); o.write(A.tobytes()); a = io - 4
                lo, hi = A[:, :3].min(0), A[:, :3].max(0); c = (lo + hi) / 2; struct.pack_into("<4f", tail, 16, *map(float, c), float(np.sqrt(((A[:, :3] - c) ** 2).sum(1).max())) * 1.0001)
            upto(io - 4); o.write(struct.pack("<I", int(k.sum()) * 3) + F[k].tobytes() + bytes(tail)); a = e
        upto(len(m)); o.seek(kc); o.write(struct.pack("<I", len(L) - gone))
    with open(tmp, "rb") as g: m2 = mmap.mmap(g.fileno(), 0, access=mmap.ACCESS_READ); L2 = D.nodes(m2)[3]
    t1, t2 = sum(q[3][2][6] for q in L if q[3]), sum(q[3][2][6] for q in L2 if q[3]); assert t1 - t2 == n and len(L2) == len(L) - gone, (t1, t2, n); m2.close()
    os.replace(tmp, out)
    for s, q in zip(S, note): print("  %-5s (%.1f, %.1f) %s: %s" % (s[3], s[0], s[1], s[4], "; ".join(q) or "NOTHING FOUND"))
    print("%s: %d triangles off the road, %d meshes gone, %d left" % (os.path.basename(src), n, gone, len(L2)))
if __name__ == "__main__": main(*sys.argv[1:6])
