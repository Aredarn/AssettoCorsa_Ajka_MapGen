"""farcut.py <out dir> <kn5 dir>: the coarse far ground (TERRAIN_FAR, 30 m triangles from the map's edge inwards, drawn only) lay over roads and car parks in places: a strip
of grass across road 8 at (11354, 5074), a green hill in a car park at (30022, -516). Every such triangle that passes above a road (any region's) is cut fine, down to
~1 m, and the parts under which any other ground, road or paving is drawn go; where nothing else lies the far ground stays, so no hole opens.
Writes only the files that change. Reads the others."""
import glob, mmap, os, struct, sys, collections, time
import numpy as np
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), "bridges"]
import drawmerge as D, kn5r
C = 0.5; ROAD = ("road_asphalt", "det_street"); GROUND = ("terrain_", "road_", "det_street", "det_asphalt", "det_paver", "det_gravel", "det_track", "det_yard", "det_concrete", "det_kerb", "det_edge", "det_ballast", "det_water", "det_lawn", "det_fs_paver")
key = lambda ix, iy: (ix + 2 ** 17) * 2 ** 18 + (iy + 2 ** 17)
def cells(T, want=None):
    """(cell, height) for the 0.5 m cell middles inside the triangles T; want: sorted keys, only these"""
    lo, hi = np.ceil(T[:, :, :2].min(1) / C - 0.5).astype(np.int64), np.floor(T[:, :, :2].max(1) / C - 0.5).astype(np.int64); sz = np.maximum(hi - lo + 1, 0); cnt = sz[:, 0] * sz[:, 1]
    T, lo, sz, cnt = T[cnt > 0], lo[cnt > 0], sz[cnt > 0], cnt[cnt > 0]; b = np.cumsum(cnt) // 2000000
    for g in np.unique(b):
        m = b == g; t, l, z_, c = T[m], lo[m], sz[m], cnt[m]; i = np.repeat(np.arange(len(t)), c); r = np.arange(c.sum()) - np.repeat(np.cumsum(c) - c, c)
        gx, gy = l[i, 0] + r // z_[i, 1], l[i, 1] + r % z_[i, 1]
        if want is not None:
            k = key(gx, gy); p = np.minimum(np.searchsorted(want, k), len(want) - 1); q = want[p] == k; gx, gy, i = gx[q], gy[q], i[q]
        px, py = (gx + 0.5) * C, (gy + 0.5) * C; a, b_, d = t[i, 0], t[i, 1] - t[i, 0], t[i, 2] - t[i, 0]; den = b_[:, 0] * d[:, 1] - d[:, 0] * b_[:, 1]; den = np.where(np.abs(den) < 1e-9, np.inf, den)
        u = ((px - a[:, 0]) * d[:, 1] - d[:, 0] * (py - a[:, 1])) / den; v = (b_[:, 0] * (py - a[:, 1]) - (px - a[:, 0]) * b_[:, 1]) / den; q = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
        yield key(gx[q], gy[q]), (a[:, 2] + u * b_[:, 2] + v * d[:, 2])[q].astype(np.float32), i[q] + np.nonzero(m)[0][0]
def isfar(nm): return nm.startswith("TERRAIN_FAR")
def main(out, src):
    t0 = time.time(); F = sorted(glob.glob(src + "/*scenery.kn5")); K, Z = [], []
    for f in F:
        for nm, mt, fl, A, I, lod, rend, bs in kn5r.meshes(f):
            if not rend or not len(I) or not mt.startswith(ROAD): continue
            T = kn5r.xyz(A)[np.asarray(I, np.int64)]; n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); T = T[np.abs(n[:, 2]) > 0.5 * np.linalg.norm(n, axis=1)]
            for k, z, _ in cells(T): K.append(k); Z.append(z)
    K, Z = np.concatenate(K), np.concatenate(Z); o = np.lexsort((-Z, K)); K, Z = K[o], Z[o]; q = np.r_[True, np.diff(K) != 0]; K, Z = K[q], Z[q]      # (the highest road of a cell: under a bridge the far ground may lie)
    print("road cells %d, %.0f s" % (len(K), time.time() - t0), flush=True)
    # which far triangles pass above a road
    B = np.unique(((K // 2 ** 18) // 16) * 2 ** 18 + (K % 2 ** 18) // 16); bx, by = B // 2 ** 18, B % 2 ** 18; o0 = np.array([bx.min(), by.min()])      # (8 m blocks with a road, summed up)
    S = np.zeros((bx.max() - o0[0] + 2, by.max() - o0[1] + 2), np.int32); S[bx - o0[0] + 1, by - o0[1] + 1] = 1; S = S.cumsum(0, dtype=np.int32).cumsum(1, dtype=np.int32); hit = {}; lim = np.array(S.shape) - 1
    def meets(T):
        a = np.clip((np.floor(T[:, :, :2].min(1) / C).astype(np.int64) + 2 ** 17) // 16 - o0, 0, lim); b = np.clip((np.floor(T[:, :, :2].max(1) / C).astype(np.int64) + 2 ** 17) // 16 - o0 + 1, 0, lim)
        return S[b[:, 0], b[:, 1]] - S[a[:, 0], b[:, 1]] - S[b[:, 0], a[:, 1]] + S[a[:, 0], a[:, 1]] > 0
    for f in F:
        for im, (nm, mt, fl, A, I, lod, rend, bs) in enumerate(kn5r.meshes(f)):
            if not isfar(nm) or not rend: continue
            T = kn5r.xyz(A)[np.asarray(I, np.int64)]; bad = np.zeros(len(T), bool)
            w = np.nonzero(meets(T))[0]
            for s in range(0, len(w), 3000):
                for k, z, i in cells(T[w[s:s + 3000]], K):
                    p = np.searchsorted(K, k); d = z - Z[p]; g = (d > 0.005) & (d < 12.0); bad[w[np.unique(i[g]) + s]] = True
            if bad.any(): hit[f, im] = np.nonzero(bad)[0]
    print("far triangles above a road:", {os.path.basename(f)[:14]: sum(len(v) for (g, _), v in hit.items() if g == f) for f in F}, "%.0f s" % (time.time() - t0), flush=True)
    if not hit: return
    # what else is drawn under (or over) them
    want = []
    for (f, im), t in hit.items():
        for j, q in enumerate(kn5r.meshes(f)):
            if j == im: T = kn5r.xyz(q[3])[np.asarray(q[4], np.int64)[t]]; want += [k for k, _, _ in cells(T)]; break
    want = np.unique(np.concatenate(want)); cov = np.zeros(len(want), bool); gx, gy = want // 2 ** 18, want % 2 ** 18; box = np.unique((gx // 64) * 2 ** 18 + gy // 64)
    for f in F:
        for nm, mt, fl, A, I, lod, rend, bs in kn5r.meshes(f):
            if not rend or not len(I) or isfar(nm) or not mt.startswith(GROUND): continue
            x0, x1, y0, y1 = [int(np.floor(v / C / 64)) + 2048 for v in (bs[0] - bs[3], bs[0] + bs[3], -bs[2] - bs[3], -bs[2] + bs[3])]
            if (x1 - x0) * (y1 - y0) < 4000 and not np.isin((np.arange(x0, x1 + 1)[:, None] * 2 ** 18 + np.arange(y0, y1 + 1)[None]).ravel(), box).any(): continue
            T = kn5r.xyz(A)[np.asarray(I, np.int64)]; n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); T = T[np.abs(n[:, 2]) > 0.2 * np.linalg.norm(n, axis=1)]
            if not len(T): continue
            lo, hi = (np.floor(T[:, :, :2].min(1) / C).astype(np.int64) + 2 ** 17) // 64, (np.floor(T[:, :, :2].max(1) / C).astype(np.int64) + 2 ** 17) // 64
            near = np.zeros(len(T), bool)
            for a in (0, 1):
                for b in (0, 1): near |= np.isin((hi if a else lo)[:, 0] * 2 ** 18 + (hi if b else lo)[:, 1], box)
            for k, _, _ in cells(T[near], want): cov[np.searchsorted(want, k)] = True
    print("cells of these triangles %d, other ground under %.1f %%" % (len(want), 100 * cov.mean()), "%.0f s" % (time.time() - t0), flush=True)
    isroad = np.isin(want, K)
    for f in F:
        M = {im: t for (g, im), t in hit.items() if g == f}
        if not M: continue
        fh = open(f, "rb"); m = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ); mats, kc, head, L = D.nodes(m); N = [i for i, q in enumerate(L) if q[3]]; new = {}; extra = 0; st = collections.Counter()
        for im, t in M.items():
            i = N[im]; vo, io, h = L[i][3]; A = np.ndarray((h[5], 11), "<f4", m, vo).astype(np.float64); I = np.ndarray((h[6], 3), "<u2", m, io).astype(np.int64); keep = np.ones(len(I), bool); keep[t] = False
            VN, FN = [], []; todo = [(A[I[q]], 0) for q in t]
            while todo:
                T, dep = todo.pop(); xy = np.c_[T[:, 0], -T[:, 2]]; k = [q for q, _, _ in cells(np.c_[xy, T[:, 1]][None])]; k = np.concatenate(k) if k else np.zeros(0, np.int64)
                if not len(k): p = np.floor(xy.mean(0) / C).astype(np.int64); k = np.array([key(p[0], p[1])]); k = k[np.isin(k, want)]
                w = np.searchsorted(want, k); c = cov[w]
                if len(k) and c.all(): st["gone"] += 1; continue
                if len(k) and c.any() and dep < 5:
                    a, b, d = T; ab, bd, da = (a + b) / 2, (b + d) / 2, (d + a) / 2; todo += [(np.array(q), dep + 1) for q in ((a, ab, da), (ab, b, bd), (da, bd, d), (ab, bd, da))]; continue
                if len(k) and isroad[w].any(): st["gone"] += 1; continue
                FN.append(np.arange(3) + 3 * len(VN)); VN.append(T); st["kept"] += 1
            # the cut edges get a wall of the same ground 5 m down: the far ground ends up to some metres above the asphalt, and one saw through under it
            E = collections.defaultdict(list)
            for T in VN:
                for a, b in ((0, 1), (1, 2), (2, 0)): E[tuple(sorted((tuple(np.round(T[a][:3], 2)), tuple(np.round(T[b][:3], 2)))))].append((T[a], T[b]))
            for e in [v[0] for v in E.values() if len(v) == 1]:
                a, b = e; a2, b2 = a.copy(), b.copy(); a2[1] -= 5.0; b2[1] -= 5.0; a2[7] += 1.2; b2[7] += 1.2
                for T in ((a, b, b2), (a, b2, a2), (a, b2, b), (a, a2, b2)): FN.append(np.arange(3) + 3 * len(VN)); VN.append(np.array(T))
                st["walls"] += 1
            V = np.concatenate([A, np.concatenate(VN)]) if VN else A; G = np.concatenate([I[keep], np.array(FN).reshape(-1, 3) + len(A)]) if VN else I[keep]
            V, inv = np.unique(np.ascontiguousarray(V.astype("<f4")).view(np.dtype((np.void, 44))).ravel(), return_inverse=True); G = inv.ravel()[G]; u, G2 = np.unique(G, return_inverse=True); V = V[u].view("<f4").reshape(-1, 11); G = G2.reshape(-1, 3)
            P = []; s = 0
            while s < len(G):                                              # (at most 57000 corners to a mesh)
                e = min(len(G), s + 19000) if len(V) > 57000 else len(G); u, g = np.unique(G[s:e], return_inverse=True); P.append((V[u], g.reshape(-1, 3))); s = e
            new[i] = P; extra += len(P) - 1
        dst = os.path.join(out, os.path.basename(f)); tmp = dst + ".far.tmp"
        with open(tmp, "wb") as o:
            a = 0
            def upto(e):
                nonlocal a
                while a < e: z = min(e, a + (1 << 24)); o.write(m[a:z]); a = z
            for i in sorted(new):
                s, e, nm, d = L[i]; vo, io, h = d; upto(s); tail = m[io + h[6] * 6:e]
                for n, (V, G) in enumerate(new[i]):
                    nn = (nm + ("" if not n else "_c%d" % n)).encode(); lo, hi = V[:, :3].min(0), V[:, :3].max(0); c = (lo + hi) / 2; tl = bytearray(tail); struct.pack_into("<4f", tl, 16, *map(float, c), float(np.sqrt(((V[:, :3] - c) ** 2).sum(1).max())) * 1.0001)
                    o.write(struct.pack("<II", 2, len(nn)) + nn + struct.pack("<IB3B", 0, h[1], h[2], h[3], h[4]) + struct.pack("<I", len(V)) + V.tobytes() + struct.pack("<I", G.size) + G.astype("<u2").tobytes() + bytes(tl))
                a = e
            upto(len(m)); o.seek(kc); o.write(struct.pack("<I", len(L) + extra))
        with open(tmp, "rb") as g: m2 = mmap.mmap(g.fileno(), 0, access=mmap.ACCESS_READ); L2 = D.nodes(m2)[3]
        assert len(L2) == len(L) + extra; m2.close(); os.replace(tmp, dst)
        print("%s: %d far triangles cut, pieces kept %d, gone %d, walls along the cut %d" % (os.path.basename(f), sum(map(len, M.values())), st["kept"], st["gone"], st["walls"]), flush=True)
if __name__ == "__main__": main(sys.argv[1], sys.argv[2])
