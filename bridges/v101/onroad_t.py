"""onroad.py <out.txt> <scenery kn5...>: everything that lies or stands on a carriageway (decks included), up to 4.5 m above it.
read only. A carriageway = the road surface's triangles (road_asphalt*, det_street*), 0.5 m cells, one cell in from the edge; every
level counts by itself (a deck and the road under it). Each piece is given to the road right below it.
 flat things (kerb, paving, concrete, lawn): from 5 mm over the asphalt; the rest: from 6 cm.
Explained and counted apart: the barrier on the middle line of a dual carriageway, things on a car park (<out>/onroad_ref.npz of the
region's build, road_clear.write_ref; --ref file).
One line per spot (pieces of one kind within 3 m).
Memory (2026-12-22, the whole Ajka region ran the PC out of it): every mesh is brought down at once to one row per 0.5 m cell and material
(sums, lowest and highest), big triangles are only looked at where a road is within their box, and never more than ~1.5 M points at a time. Exit code 1 when a kerb / island / pavement / pole / sign / barrier / house is left."""
import sys, collections, numpy as np
sys.path.insert(0, "bridges"); import kn5r
C = 0.5; TOP = 4.5
ROAD = ("road_asphalt", "det_street")
SKIP = ("det_paint", "det_patch", "det_pothole", "det_iron", "det_edge", "det_rail", "det_ballast", "det_xing_panel", "det_street", "road_", "det_speedbump",
        "layout_", "det_water")
FLAT = ("det_kerb", "det_paver", "det_concrete", "det_lawn", "det_asphalt", "det_gravel", "det_track", "det_yard", "det_stone", "terrain_")
def kind(m):
    if m.startswith(("det_kerb", "det_paver", "det_lawn", "det_asphalt", "det_gravel", "det_track", "det_yard")): return "1 kerb / pavement / island"
    if m.startswith("det_concrete"): return "1 concrete"
    if m.startswith(("det_sg_", "det_sign", "det_warn", "det_chevron", "det_priority", "det_busstop", "det_delineator", "det_adboard")): return "2 sign / delineator"
    if m.startswith(("det_metal", "det_wood", "det_lamp", "det_red_light", "det_green_light", "det_sig")): return "2 pole / rail / lamp"
    if m.startswith("det_wire"): return "4 wire"
    if m.startswith("det_car"): return "5 parked car"
    if m.startswith(("tree_", "crop_")): return "6 plants"
    if m.startswith("terrain_"): return "7 ground"
    return "3 house / fence / other"
HARD = ("1", "2", "3")
def key(ix, iy): return (ix + 2 ** 17) * 2 ** 18 + (iy + 2 ** 17)
def portions(T, h, most=1500000):
    """T in runs of triangles with at most ~most sample points together"""
    e = np.max([np.hypot(*(T[:, a, :2] - T[:, b, :2]).T) for a, b in ((0, 1), (1, 2), (2, 0))], axis=0)
    n = np.clip(np.ceil(e / h), 1, 120); b = (np.cumsum(n * n) // most).astype(int)
    for a, z in zip(np.r_[0, np.nonzero(np.diff(b))[0] + 1], np.r_[np.nonzero(np.diff(b))[0] + 1, len(T)]): yield T[a:z]
def samples(T, h):
    """points inside the triangles T (n, 3, 3), no farther apart than ~h; (points, triangle index)"""
    e = np.max([np.hypot(*(T[:, a, :2] - T[:, b, :2]).T) for a, b in ((0, 1), (1, 2), (2, 0))], axis=0)
    n = np.clip(np.ceil(e / h), 1, 120).astype(int); P, I = [], []
    for k in np.unique(n):
        i = np.nonzero(n == k)[0]
        a, b = np.meshgrid(np.arange(k), np.arange(k), indexing="ij"); a, b = a.ravel(), b.ravel(); q = a + b < k
        u, v = (a[q] + 1 / 3) / k, (b[q] + 1 / 3) / k
        if k > 1: q2 = a + b < k - 1; u, v = np.r_[u, (a[q2] + 2 / 3) / k], np.r_[v, (b[q2] + 2 / 3) / k]
        W = np.c_[1 - u - v, u, v]
        for s in range(0, len(i), max(1, 400000 // len(W))):
            j = i[s:s + max(1, 400000 // len(W))]
            P.append(np.einsum("wk,nkd->nwd", W, T[j]).reshape(-1, 3)); I.append(np.repeat(j, len(W)))
    return np.concatenate(P), np.concatenate(I)
def road_raster(files):
    K, Z = [], []
    for f in files:
        for nm, mt, fl, A, F, lod, rend, bs in kn5r.meshes(f):
            if not rend or not len(F) or not mt.startswith(ROAD): continue
            T = kn5r.xyz(A)[np.asarray(F, np.int64)]
            nz = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); T = T[np.abs(nz[:, 2]) > 0.7 * np.linalg.norm(nz, axis=1)]
            if not len(T): continue
            # the cell centres inside each triangle
            lo, hi = np.ceil(T[:, :, :2].min(1) / C - 0.5).astype(np.int64), np.floor(T[:, :, :2].max(1) / C - 0.5).astype(np.int64)
            sz = np.maximum(hi - lo + 1, 0); cnt = sz[:, 0] * sz[:, 1]; T, lo, sz, cnt = T[cnt > 0], lo[cnt > 0], sz[cnt > 0], cnt[cnt > 0]
            for s in range(0, len(T), 200000):
                t, l, z_, c = T[s:s + 200000], lo[s:s + 200000], sz[s:s + 200000], cnt[s:s + 200000]
                i = np.repeat(np.arange(len(t)), c); r = np.arange(c.sum()) - np.repeat(np.cumsum(c) - c, c)
                gx, gy = l[i, 0] + r // z_[i, 1], l[i, 1] + r % z_[i, 1]; px, py = (gx + 0.5) * C, (gy + 0.5) * C
                a, b, d = t[i, 0], t[i, 1] - t[i, 0], t[i, 2] - t[i, 0]; den = b[:, 0] * d[:, 1] - d[:, 0] * b[:, 1]; den = np.where(np.abs(den) < 1e-9, np.inf, den)
                u = ((px - a[:, 0]) * d[:, 1] - d[:, 0] * (py - a[:, 1])) / den; v = (b[:, 0] * (py - a[:, 1]) - (px - a[:, 0]) * b[:, 1]) / den
                q = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
                K.append(key(gx[q], gy[q])); Z.append((a[:, 2] + u * b[:, 2] + v * d[:, 2])[q].astype(np.float32))
    K, Z = np.concatenate(K), np.concatenate(Z)
    o = np.lexsort((Z, K)); return K[o], Z[o]
def at(K, Z, k, z, up, D=None):
    """the highest road surface in cell k not above z + up: (found, its height)"""
    full = np.searchsorted(SK, k.astype(np.float64) * 4096.0 + np.clip(z + up + 1000.0, 0, 4000.0), "right") - 1
    ok = full >= 0; full = np.maximum(full, 0); ok &= K[full] == k
    return (ok, Z[full]) if D is None else (ok, Z[full], D[full])
av = sys.argv[1:]; REF = None
if "--ref" in av: i = av.index("--ref"); REF = np.load(av[i + 1]); del av[i:i + 2]
TRI = None                                          # --tri file.npz: the offending triangles themselves (mesh number, triangle, 1 = a metre in, lowest dz), for offroad.py
if "--tri" in av: i = av.index("--tri"); TRI = av[i + 1]; del av[i:i + 2]
out, files = av[0], av[1:]; BADT = []
def boxed(name, cnt, w):
    if REF is None or not len(REF[cnt]): return [], np.zeros((0, 4))
    L = [q.astype(float) for q in np.split(REF[name], np.cumsum(REF[cnt])[:-1])]
    return L, np.array([np.r_[q.min(0) - w, q.max(0) + w] if len(q) else [1e30, 1e30, -1e30, -1e30] for q in L])
def meet(B, P):
    lo, hi = P.min(0), P.max(0); return np.nonzero((B[:, 0] < hi[0]) & (B[:, 1] < hi[1]) & (B[:, 2] > lo[0]) & (B[:, 3] > lo[1]))[0]
LOTS, LOTB = boxed("lots", "lot_n", 1.0); MEDS, MEDB = boxed("med", "med_n", 0.75)
def in_lot(P):
    r = np.zeros(len(P), bool)
    if not len(LOTB) or not len(P): return r
    for n in meet(LOTB, P):
        Q = LOTS[n]; k = np.nonzero(((P > Q.min(0) - 1) & (P < Q.max(0) + 1)).all(1) & ~r)[0]
        if not len(k): continue
        p = P[k]; c = np.zeros(len(k), bool); d = np.full(len(k), 1e9)
        for a, b in zip(Q, np.roll(Q, -1, axis=0)):
            m = (a[1] > p[:, 1]) != (b[1] > p[:, 1])
            if m.any(): c[m] ^= p[m, 0] < (b[0] - a[0]) * (p[m, 1] - a[1]) / (b[1] - a[1]) + a[0]
            e = b - a; t = np.clip(((p - a) @ e) / max(float(e @ e), 1e-9), 0, 1); d = np.minimum(d, np.hypot(*(p - a - t[:, None] * e).T))
        r[k[c | (d < 1.0)]] = True
    return r
def on_median(P, w):
    r = np.zeros(len(P), bool)
    if not len(MEDB) or not len(P): return r
    for n in meet(MEDB, P):
        M = MEDS[n]; k = np.nonzero(((P > M.min(0) - w) & (P < M.max(0) + w)).all(1) & ~r)[0]
        for s in range(0, len(k), 3000):
            q = P[k[s:s + 3000]]; d = np.full(len(q), 1e9); N = M[((M > q.min(0) - 30) & (M < q.max(0) + 30)).all(1)]
            if len(N) < 2: continue
            for a, b in zip(N[:-1], N[1:]):
                e = b - a
                if e @ e > 900: continue
                t = np.clip(((q - a) @ e) / max(float(e @ e), 1e-9), 0, 1); d = np.minimum(d, np.hypot(*(q - a - t[:, None] * e).T))
            r[k[s:s + 3000][d < w]] = True
    return r
# one row per cell and material: cell key, material number, points, sum x, sum y, x lo, x hi, y lo, y hi, dz lo, dz hi, deep
MATS = {}
def rows(k, mi, R):
    u, v = np.unique(k, return_inverse=True); v = v.ravel(); n = len(u); W = np.empty((n, 10)); W[:, 0] = np.bincount(v, minlength=n)
    W[:, 1] = np.bincount(v, R[:, 0], n); W[:, 2] = np.bincount(v, R[:, 1], n)
    for c, q, a in ((3, 0, np.minimum), (4, 0, np.maximum), (5, 1, np.minimum), (6, 1, np.maximum), (7, 3, np.minimum), (8, 3, np.maximum), (9, 4, np.maximum)):
        W[:, c] = 1e30 if a is np.minimum else -1e30; a.at(W[:, c], v, R[:, q])
    return u, np.full(n, mi, np.int32), W
def join(L):
    """rows of many meshes: those of the same cell and material together"""
    K = np.concatenate([a for a, _, _ in L]); M = np.concatenate([b for _, b, _ in L]); W = np.concatenate([c for _, _, c in L])
    o = np.lexsort((M, K)); K, M, W = K[o], M[o], W[o]; a = np.r_[0, np.nonzero((np.diff(K) != 0) | (np.diff(M) != 0))[0] + 1]; X = np.empty((len(a), 10))
    for c in (0, 1, 2): X[:, c] = np.add.reduceat(W[:, c], a)
    for c in (3, 5, 7): X[:, c] = np.minimum.reduceat(W[:, c], a)
    for c in (4, 6, 8, 9): X[:, c] = np.maximum.reduceat(W[:, c], a)
    return K[a], M[a], X
tot = collections.Counter(); edge = collections.Counter(); lines = []
for f in files:
    K, Z = road_raster([f])
    SK = K.astype(np.float64) * 4096.0 + (Z + 1000.0)          # (2^36 * 2^12 = 2^48: 4 mm of the height left in a double)
    keep = np.ones(len(K), bool); gx, gy = K // 2 ** 18, K % 2 ** 18
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        k2 = (gx + dx) * 2 ** 18 + gy + dy; ok, z2 = at(K, Z, k2, Z, 0.25); keep &= ok & (np.abs(z2 - Z) < 0.25)
    deep = keep.copy()                                         # (1 m and more in from the edge)
    ki = np.nonzero(keep)[0]; kk, zz = K[ki], Z[ki]; Kk, Zk, SKk = K[ki], Z[ki], SK[ki]; SKall = SK; SK = SKk; dk = np.ones(len(ki), bool)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        ok, z2 = at(Kk, Zk, (gx[ki] + dx) * 2 ** 18 + gy[ki] + dy, zz, 0.25); dk &= ok & (np.abs(z2 - zz) < 0.25)
    K, Z, DEEP = Kk, Zk, dk; coarse = np.unique(((K // 2 ** 18) // 32) * 2 ** 18 + (K % 2 ** 18) // 32)
    cx, cy = coarse // 2 ** 18, coarse % 2 ** 18; ox, oy = cx.min(), cy.min(); SAT = np.zeros((cx.max() - ox + 2, cy.max() - oy + 2), np.int32); SAT[cx - ox + 1, cy - oy + 1] = 1
    SAT = SAT.cumsum(0, dtype=np.int32).cumsum(1, dtype=np.int32)
    def meets(T):
        """does a 16 m block with a road lie within the triangles' boxes"""
        lo = (np.floor(T[:, :, :2].min(1) / C).astype(np.int64) + 2 ** 17) // 32 - (ox, oy); hi = (np.floor(T[:, :, :2].max(1) / C).astype(np.int64) + 2 ** 17) // 32 - (ox, oy) + 1
        lo, hi = np.clip(lo, 0, np.array(SAT.shape) - 1), np.clip(hi, 0, np.array(SAT.shape) - 1)
        return SAT[hi[:, 0], hi[:, 1]] - SAT[lo[:, 0], hi[:, 1]] - SAT[hi[:, 0], lo[:, 1]] + SAT[lo[:, 0], lo[:, 1]] > 0
    del deep, keep, gx, gy, ki, kk, zz, dk, SKall
    H = collections.defaultdict(list); HN = collections.Counter()
    for im, (nm, mt, fl, A, F, lod, rend, bs) in enumerate(kn5r.meshes(f)):
        if not rend or not len(F) or mt.startswith(SKIP): continue
        T = kn5r.xyz(A)[np.asarray(F, np.int64)]; g = np.floor(T[:, :, :2].mean(1) / C).astype(np.int64) + 2 ** 17
        big = (T[:, :, :2].max(1) - T[:, :, :2].min(1)).max(1) > 8.0
        near = np.isin((g[:, 0] // 32) * 2 ** 18 + g[:, 1] // 32, coarse); b = np.nonzero(big & ~near)[0]
        if len(b): near[b] = meets(T[b])
        T = T[near]; TN = np.nonzero(near)[0]; t0 = 0
        if not len(T): continue
        h = 0.4 if not mt.startswith("det_bld") else 1.0; mi = MATS.setdefault(mt, len(MATS)); kd = kind(mt)
        for t in portions(T, h):
            P, I = samples(t, h); I = TN[I + t0]; t0 += len(t)
            k = key(np.floor(P[:, 0] / C).astype(np.int64), np.floor(P[:, 1] / C).astype(np.int64)); ok, zr, dp = at(K, Z, k, P[:, 2], 0.0, DEEP)
            dz = P[:, 2] - zr; q = ok & (dz > (0.005 if mt.startswith(FLAT) else 0.06)) & (dz < TOP)
            if not q.any(): continue
            R = np.c_[P[q], dz[q], dp[q]]; k = k[q]; lot = in_lot(R[:, :2]) if kd[0] in HARD + ("5",) else np.zeros(len(R), bool)
            med = on_median(R[:, :2], 0.75) & ~lot if mt.startswith(("det_metal", "det_concrete", "det_delin")) and kd[0] in HARD else np.zeros(len(R), bool)
            if TRI and kd[0] in HARD:
                m = ~lot & ~med; u, v = np.unique(I[q][m], return_inverse=True); v = v.ravel(); a, b = np.full(len(u), 1e9), np.zeros(len(u)); np.minimum.at(a, v, R[m, 3]); np.maximum.at(b, v, R[m, 4])
                if len(u): BADT.append(np.c_[np.full(len(u), im), u, b, a])
            for kd2, m in ((kd, ~lot & ~med), ("8 explained: barrier in the middle of a dual carriageway", med), ("9 explained: on a car park", lot)):
                if not m.any(): continue
                H[kd2].append(rows(k[m], mi, R[m])); HN[kd2] += len(H[kd2][-1][0])
                if HN[kd2] > 600000 and len(H[kd2]) > 1: H[kd2] = [join(H[kd2])]; HN[kd2] = -len(H[kd2][0][0])      # (again after 600000 new ones and as many as there are)
    print(f, "road cells", len(K), flush=True)
    NAMES = list(MATS)
    for kd in sorted(H):
        G, M, W = join(H.pop(kd)); gx, gy = G // 2 ** 18 - 2 ** 17, G % 2 ** 18 - 2 ** 17
        c = np.c_[gx // 6, gy // 6]; u, inv = np.unique(c, axis=0, return_inverse=True); inv = inv.ravel()          # (3 m squares: 6 cells)
        idx = {tuple(v): i for i, v in enumerate(u.tolist())}; lab = -np.ones(len(u), int); n = 0
        for i in range(len(u)):
            if lab[i] >= 0: continue
            st = [i]; lab[i] = n
            while st:
                a, b = u[st.pop()]
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        j = idx.get((a + dx, b + dy))
                        if j is not None and lab[j] < 0: lab[j] = n; st.append(j)
            n += 1
        lp = lab[inv]; o = np.argsort(lp, kind="stable"); cut = np.r_[0, np.nonzero(np.diff(lp[o]))[0] + 1, len(o)]
        L = []; nd = 0
        for a, b in zip(cut[:-1], cut[1:]):
            q = o[a:b]; w = W[q]; n = w[:, 0].sum(); m = np.bincount(M[q], w[:, 0]); m = [NAMES[x] for x in np.argsort(-m, kind="stable")[:np.count_nonzero(m)]]
            cells = len(np.unique(G[q])) * C * C
            isdeep = bool(w[:, 9].max() > 0); nd += isdeep
            L.append((cells, "  %-26s (%.1f, %.1f) %5.1f x %5.1f m  %6.2f m2  %.2f..%.2f m up  %s  %s" % (kd[2:], w[:, 1].sum() / n, w[:, 2].sum() / n, w[:, 4].max() - w[:, 3].min(), w[:, 6].max() - w[:, 5].min(), cells, w[:, 7].min(), w[:, 8].max(), "IN THE LANE" if isdeep else "at the edge", ", ".join(m))))
        L.sort(key=lambda t: -t[0]); tot[kd] += nd; edge[kd] += len(L) - nd; lines.append("== %s  %s: %d spots, %.0f m2; %d of them 1 m or more in from the edge" % (f.replace("\\", "/").split("/")[-1], kd[2:], len(L), sum(a for a, _ in L), nd)); lines += [b for _, b in L]
if TRI: np.savez_compressed(TRI, T=np.concatenate(BADT) if BADT else np.zeros((0, 4)))
open(out, "w", encoding="utf-8").write("\n".join(lines) + "\n")
for l in lines:
    if l.startswith("=="): print(l)
hard = sum(v for k, v in tot.items() if k[0] in HARD); print("ON ROAD: %d spots of kerbs, islands, pavements, poles, signs, barriers, houses in a lane, %d more touch the outer metre" % (hard, sum(v for k, v in edge.items() if k[0] in HARD))); sys.exit(1 if hard else 0)
