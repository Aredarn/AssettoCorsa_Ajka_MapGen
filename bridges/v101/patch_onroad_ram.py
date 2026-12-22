import ast
f="bridges/v101/onroad.py"; s=open(f,encoding="utf-8").read()
def r(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a[:80]); s=s.replace(a,b)
r('One line per spot (pieces of one kind within 3 m).', '''One line per spot (pieces of one kind within 3 m).
Memory (2026-12-22, the whole Ajka region ran the PC out of it): every mesh is brought down at once to one row per 0.5 m cell and material
(sums, lowest and highest), big triangles are only looked at where a road is within their box, and never more than ~1.5 M points at a time.''')
# --- samples in portions
r('''def samples(T, h):''', '''def portions(T, h, most=1500000):
    """T in runs of triangles with at most ~most sample points together"""
    e = np.max([np.hypot(*(T[:, a, :2] - T[:, b, :2]).T) for a, b in ((0, 1), (1, 2), (2, 0))], axis=0)
    n = np.clip(np.ceil(e / h), 1, 120); b = (np.cumsum(n * n) // most).astype(int)
    for a, z in zip(np.r_[0, np.nonzero(np.diff(b))[0] + 1], np.r_[np.nonzero(np.diff(b))[0] + 1, len(T)]): yield T[a:z]
def samples(T, h):''')
# --- lots and medians: only those whose box meets the points
i=s.index("def in_lot(P):"); j=s.index("tot = collections.Counter()")
s=s[:i]+'''def boxed(name, cnt, w):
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
'''+s[j:]
r('''    H = collections.defaultdict(list)
''','''    cx, cy = coarse // 2 ** 18, coarse % 2 ** 18; ox, oy = cx.min(), cy.min(); SAT = np.zeros((cx.max() - ox + 2, cy.max() - oy + 2), np.int32); SAT[cx - ox + 1, cy - oy + 1] = 1
    SAT = SAT.cumsum(0, dtype=np.int32).cumsum(1, dtype=np.int32)
    def meets(T):
        """does a 16 m block with a road lie within the triangles' boxes"""
        lo = (np.floor(T[:, :, :2].min(1) / C).astype(np.int64) + 2 ** 17) // 32 - (ox, oy); hi = (np.floor(T[:, :, :2].max(1) / C).astype(np.int64) + 2 ** 17) // 32 - (ox, oy) + 1
        lo, hi = np.clip(lo, 0, np.array(SAT.shape) - 1), np.clip(hi, 0, np.array(SAT.shape) - 1)
        return SAT[hi[:, 0], hi[:, 1]] - SAT[lo[:, 0], hi[:, 1]] - SAT[hi[:, 0], lo[:, 1]] + SAT[lo[:, 0], lo[:, 1]] > 0
    del deep, keep, gx, gy, ki, kk, zz, dk, SKall
    H = collections.defaultdict(list); HN = collections.Counter()
''')
i=s.index("        near = np.isin((g[:, 0] // 32)"); j=s.index('    print(f, "road cells", len(K), flush=True)')
s=s[:i]+'''        near = np.isin((g[:, 0] // 32) * 2 ** 18 + g[:, 1] // 32, coarse); b = np.nonzero(big & ~near)[0]
        if len(b): near[b] = meets(T[b])
        T = T[near]
        if not len(T): continue
        h = 0.4 if not mt.startswith("det_bld") else 1.0; mi = MATS.setdefault(mt, len(MATS)); kd = kind(mt)
        for t in portions(T, h):
            P, I = samples(t, h)
            k = key(np.floor(P[:, 0] / C).astype(np.int64), np.floor(P[:, 1] / C).astype(np.int64)); ok, zr, dp = at(K, Z, k, P[:, 2], 0.0, DEEP)
            dz = P[:, 2] - zr; q = ok & (dz > (0.005 if mt.startswith(FLAT) else 0.06)) & (dz < TOP)
            if not q.any(): continue
            R = np.c_[P[q], dz[q], dp[q]]; k = k[q]; lot = in_lot(R[:, :2]) if kd[0] in HARD + ("5",) else np.zeros(len(R), bool)
            med = on_median(R[:, :2], 0.75) & ~lot if mt.startswith(("det_metal", "det_concrete", "det_delin")) and kd[0] in HARD else np.zeros(len(R), bool)
            for kd2, m in ((kd, ~lot & ~med), ("8 explained: barrier in the middle of a dual carriageway", med), ("9 explained: on a car park", lot)):
                if not m.any(): continue
                H[kd2].append(rows(k[m], mi, R[m])); HN[kd2] += len(H[kd2][-1][0])
                if HN[kd2] > 600000 and len(H[kd2]) > 1: H[kd2] = [join(H[kd2])]; HN[kd2] = -len(H[kd2][0][0])      # (again after 600000 new ones and as many as there are)
'''+s[j:]
i=s.index("        P = np.concatenate([a for a, _ in H[kd]])"); j=s.index("        idx = {tuple(v)")
s=s[:i]+'''        G, M, W = join(H.pop(kd)); gx, gy = G // 2 ** 18 - 2 ** 17, G % 2 ** 18 - 2 ** 17
        c = np.c_[gx // 6, gy // 6]; u, inv = np.unique(c, axis=0, return_inverse=True); inv = inv.ravel()          # (3 m squares: 6 cells)
'''+s[j:]
i=s.index("            p = P[o[a:b]]; m = collections.Counter"); j=s.index("        L.sort(key=lambda t: -t[0])")
s=s[:i]+'''            q = o[a:b]; w = W[q]; n = w[:, 0].sum(); m = np.bincount(M[q], w[:, 0]); m = [NAMES[x] for x in np.argsort(-m, kind="stable")[:np.count_nonzero(m)]]
            cells = len(np.unique(G[q])) * C * C
            isdeep = bool(w[:, 9].max() > 0); nd += isdeep
            L.append((cells, "  %-26s (%.1f, %.1f) %5.1f x %5.1f m  %6.2f m2  %.2f..%.2f m up  %s  %s" % (kd[2:], w[:, 1].sum() / n, w[:, 2].sum() / n, w[:, 4].max() - w[:, 3].min(), w[:, 6].max() - w[:, 5].min(), cells, w[:, 7].min(), w[:, 8].max(), "IN THE LANE" if isdeep else "at the edge", ", ".join(m))))
'''+s[j:]
r('    for kd in sorted(H):\n','    NAMES = list(MATS)\n    for kd in sorted(H):\n')
ast.parse(s); open(f,"w",encoding="utf-8",newline="\n").write(s); print("ok")
