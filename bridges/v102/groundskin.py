"""groundskin.py <kn5 dir> <out.kn5> [--stat]: a collision ground where a car can get to and there was none (the user fell through the map at (31136, -1860)).
Every drawn or empty spot within REACH m of a road without collision ground under it gets one: at the height of the ground that is drawn there, else levelled
in from its surroundings, tucked 0.3 m under the collision ground beside it. Not drawn. Reads all *scenery.kn5 of the folder; prints the numbers per region.
4 m squares, joined to 8, 16, 32 and 64 m where they are flat to 0.25 m."""
import glob, os, re, sys, collections, time
import numpy as np
sys.path[:0] = [".", "bridges", "bridges/v101"]
import kn5r, kn5_writer as K
C, REACH, TILE, PAD = 2.0, 60.0, 2048.0, 96.0
FLAT = 0.25          # m
BOX = [float(v) for v in os.environ['SKINBOX'].split(',')] if os.environ.get('SKINBOX') else None      # (tests: only tiles that touch x0,y0,x1,y1)
PHYS = re.compile(r"^\d+(ROAD|GRASS|SAND|KERB|CONCRETE|PIT|ASPH)")
def raster(T, x0, y0, n, Z):
    """highest z of the triangles T at the cell middles of the n x n raster, into Z"""
    lo = np.ceil((T[:, :, :2].min(1) - (x0, y0)) / C - 0.5).astype(np.int64); hi = np.floor((T[:, :, :2].max(1) - (x0, y0)) / C - 0.5).astype(np.int64)
    lo = np.maximum(lo, 0); hi = np.minimum(hi, n - 1); sz = np.maximum(hi - lo + 1, 0); cnt = sz[:, 0] * sz[:, 1]; m = cnt > 0; T, lo, sz, cnt = T[m], lo[m], sz[m], cnt[m]
    if not len(T): return
    b = np.cumsum(cnt) // 1500000
    for g in np.unique(b):
        q = b == g; t, l, s, c = T[q], lo[q], sz[q], cnt[q]; i = np.repeat(np.arange(len(t)), c); r = np.arange(c.sum()) - np.repeat(np.cumsum(c) - c, c); gx, gy = l[i, 0] + r // s[i, 1], l[i, 1] + r % s[i, 1]
        px, py = x0 + (gx + 0.5) * C, y0 + (gy + 0.5) * C; a, e, d = t[i, 0], t[i, 1] - t[i, 0], t[i, 2] - t[i, 0]; den = e[:, 0] * d[:, 1] - d[:, 0] * e[:, 1]; den = np.where(np.abs(den) < 1e-9, np.inf, den)
        u = ((px - a[:, 0]) * d[:, 1] - d[:, 0] * (py - a[:, 1])) / den; v = (e[:, 0] * (py - a[:, 1]) - (px - a[:, 0]) * e[:, 1]) / den; k = (u >= -1e-3) & (v >= -1e-3) & (u + v <= 1.001)
        np.maximum.at(Z, (gy[k], gx[k]), (a[:, 2] + u * e[:, 2] + v * d[:, 2])[k].astype(np.float32))
def dil(M, n=1):
    for _ in range(n):
        R = M.copy(); R[1:] |= M[:-1]; R[:-1] |= M[1:]; R[:, 1:] |= M[:, :-1]; R[:, :-1] |= M[:, 1:]; M = R
    return M
def main(d, out, stat=False):
    t0 = time.time(); F = sorted(glob.glob(d + "/*scenery.kn5")); ME = []
    for r, f in enumerate(F):
        for nm, mt, fl, A, I, lod, rend, bs in kn5r.meshes(f):
            if not len(I) or mt.startswith(("tree_", "crop_")) and not PHYS.match(nm): continue
            ph = bool(PHYS.match(nm)); rd = bool(rend and mt.startswith(("road_asphalt", "det_street")) and ph) or (ph and "ROAD" in nm and mt == "tree_collision"); dr = bool(rend and mt.startswith("terrain"))
            if ph or dr: ME.append((r, ph, rd, dr, A, I, bs[0], -bs[2], bs[3]))
    X = np.array([(m[6], m[7], m[8]) for m in ME]); tiles = set()
    for m in ME:
        if m[2]:
            V = kn5r.xyz(m[4])[:, :2]; tiles |= set(map(tuple, np.unique(np.floor(V / TILE).astype(int), axis=0).tolist()))
    print("%d meshes, %d tiles with roads, %.0f s" % (len(ME), len(tiles), time.time() - t0), flush=True)
    n = int((TILE + 2 * PAD) / C); p0 = int(PAD / C); P_, F_ = collections.defaultdict(list), collections.defaultdict(list); S = collections.Counter()
    if BOX: tiles = {(a, b) for a, b in tiles if a * TILE < BOX[2] and (a + 1) * TILE > BOX[0] and b * TILE < BOX[3] and (b + 1) * TILE > BOX[1]}
    for tn, (a, b) in enumerate(sorted(tiles)):
        x0, y0 = a * TILE - PAD, b * TILE - PAD; k = np.nonzero((np.abs(X[:, 0] - x0 - n * C / 2) < X[:, 2] + n * C / 2) & (np.abs(X[:, 1] - y0 - n * C / 2) < X[:, 2] + n * C / 2))[0]
        Zp, Zd = np.full((n, n), -1e9, np.float32), np.full((n, n), -1e9, np.float32); R = np.zeros((n, n), np.int8) - 1
        for i in k:
            r, ph, rd, dr, A, I, *_ = ME[i]; V = kn5r.xyz(A); T = V[np.asarray(I, np.int64)]; m = (T[:, :, 0].max(1) > x0) & (T[:, :, 0].min(1) < x0 + n * C) & (T[:, :, 1].max(1) > y0) & (T[:, :, 1].min(1) < y0 + n * C); T = T[m]
            if not len(T): continue
            if rd: q = np.full((n, n), -1e9, np.float32); raster(T, x0, y0, n, q); R[q > -1e8] = r; Zp = np.maximum(Zp, q)
            elif ph: raster(T, x0, y0, n, Zp)
            if dr: raster(T, x0, y0, n, Zd)
        G = Zp > -1e8; G2 = ~dil(~dil(G)) | G; near = R >= 0; own = R.copy()
        for _ in range(int(REACH / C)):                        # (and whose road it is nearest to)
            o2 = own.copy()
            for sl, sr in (((slice(1, None), slice(None)), (slice(None, -1), slice(None))), ((slice(None, -1), slice(None)), (slice(1, None), slice(None))), ((slice(None), slice(1, None)), (slice(None), slice(None, -1))), ((slice(None), slice(None, -1)), (slice(None), slice(1, None)))):
                m = (o2[sl] < 0) & (own[sr] >= 0); o2[sl] = np.where(m, own[sr], o2[sl])
            own = o2
        hole = (own >= 0) & ~G2; core = np.zeros((n, n), bool); core[p0:-p0, p0:-p0] = True; asph = dil(R >= 0, 3)
        for r in range(len(F)):
            q = core & (own == r); S[r, "near"] += int(q.sum()); S[r, "hole"] += int((q & hole).sum()); S[r, "kerb"] += int((q & hole & asph).sum()); S[r, "empty"] += int((q & hole & (Zd < -1e8)).sum())
        if stat or not hole.any(): continue
        # heights: the drawn ground, under the collision ground's rim a little lower, the rest levelled in
        fill = dil(hole, 2); Z = np.where(hole, Zd, np.where(G, Zp - 0.3, Zd)); known = Z > -1e8; Z = np.where(known, Z, 0.0).astype(np.float64); w = known.astype(np.float64); need = dil(hole, 6) & ~known
        for _ in range(60):
            if not need.any(): break
            s = np.zeros_like(Z); c = np.zeros_like(Z)
            for ax in (0, 1):
                for sh in (1, -1): s += np.roll(Z * w, sh, ax); c += np.roll(w, sh, ax)
            m = need & (c > 0); Z[m] = s[m] / c[m]; w[m] = 1.0; need &= ~m
        # corner heights on the 2 m lattice (mean of the four cells), squares of 4 m and more
        s = np.zeros((n + 1, n + 1)); c = np.zeros((n + 1, n + 1))
        for dy in (0, 1):
            for dx in (0, 1): s[dy:n + dy, dx:n + dx] += Z * w; c[dy:n + dy, dx:n + dx] += w
        H = np.where(c > 0, s / np.maximum(c, 1), np.nan); done = np.zeros((n, n), bool); fill[:p0] = fill[-p0:] = False; fill[:, :p0] = fill[:, -p0:] = False
        for q in (32, 16, 8, 4, 2):                             # cells to a side: 64, 32, 16, 8, 4 m
            m = (n - 2 * p0) // q; B = fill[p0:p0 + m * q, p0:p0 + m * q].reshape(m, q, m, q); D_ = done[p0:p0 + m * q, p0:p0 + m * q].reshape(m, q, m, q)
            use = (B.all((1, 3)) if q > 2 else B.any((1, 3))) & ~D_.any((1, 3)); J, I_ = np.nonzero(use); y, x = p0 + J * q, p0 + I_ * q
            h = np.stack([H[y, x], H[y, x + q], H[y + q, x + q], H[y + q, x]], 1); ok = np.isfinite(h).all(1)
            if q > 2 and ok.any():                             # flat enough: nowhere more than FLAT off the square's own plane
                k_ = np.nonzero(ok)[0]; u = np.arange(q + 1) / q; dev = np.zeros(len(k_))
                for a_ in range(q + 1):
                    for b_ in range(q + 1):
                        d_ = np.abs(H[y[k_] + a_, x[k_] + b_] - ((h[k_, 0] * (1 - u[b_]) + h[k_, 1] * u[b_]) * (1 - u[a_]) + (h[k_, 3] * (1 - u[b_]) + h[k_, 2] * u[b_]) * u[a_])); dev = np.maximum(dev, np.where(np.isfinite(d_), d_, 9.0))
                ok[k_] = dev < FLAT
            for yy, xx, hh in zip(y[ok], x[ok], h[ok]):
                done[yy:yy + q, xx:xx + q] = True; X0, Y0, L = x0 + xx * C, y0 + yy * C, q * C; key = (int(X0 // 500), int(Y0 // 500)); o = sum(len(v) for v in P_[key]); P_[key].append(np.array([(X0, Y0, hh[0]), (X0 + L, Y0, hh[1]), (X0 + L, Y0 + L, hh[2]), (X0, Y0 + L, hh[3])]))
        if tn % 40 == 0: print("  tile %d of %d, %.0f s" % (tn, len(tiles), time.time() - t0), flush=True)
    print("within %.0f m of a road, per region: km2 | without collision ground | of it within 6 m of the asphalt | with nothing drawn either" % REACH)
    for r, f in enumerate(F): print("  %-30s %7.2f km2 | %6.3f km2 (%.2f %%) | %7d m2 | %7d m2" % (os.path.basename(f), S[r, "near"] * C * C / 1e6, S[r, "hole"] * C * C / 1e6, 100 * S[r, "hole"] / max(S[r, "near"], 1), S[r, "kerb"] * C * C, S[r, "empty"] * C * C))
    if stat: return
    import ac_package as AP
    w = K.KN5Writer("FBX: far_groundskin.fbx"); w.add_texture("invisible.dds", K.dds_cached("textures/invisible.png", "cache_shared/dds_spots", "DXT5")); w.add_material("groundskin", "ksPerPixel", K.PERPIXEL_PROPS(0.5, 0.5), [("txDiffuse", "invisible.dds")], alpha_test=True)
    i = nt = 0
    for key in sorted(P_):
        V = np.concatenate(P_[key]); q = np.arange(len(V) // 4) * 4; T = np.concatenate([np.c_[q, q + 1, q + 2], np.c_[q, q + 2, q + 3]])
        for s in range(0, len(T), 16000):
            u, l = np.unique(T[s:s + 16000], return_inverse=True); W = AP.to_ac(V[u]); i += 1; nt += l.size // 3
            w.add_mesh("%02dGRASS" % (i % 100) + ("%03d" % (900 + i // 100) if True else ""), W, np.tile([0.0, 1.0, 0.0], (len(W), 1)), V[u][:, :2] / 10, np.tile([1.0, 0, 0], (len(W), 1)), l.reshape(-1, 3), "groundskin", renderable=0)
    size = w.write(out); print("%s: %d pieces, %d triangles, %.1f MB, %.0f s" % (out, i, nt, size / 1e6, time.time() - t0))
if __name__ == "__main__": main(sys.argv[1], sys.argv[2], "--stat" in sys.argv)
