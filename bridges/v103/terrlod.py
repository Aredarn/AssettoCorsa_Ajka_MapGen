"""terrlod.py cut <out.kn5> <in.kn5> <part.npz> [report.json]      then      terrlod.py far <far_ground.kn5> <part.npz>...
the ground in two versions (v103, points 7 and 13).

Every region's ground had no draw distance: from any place the game drew all of it, 17 of the 20-26 million triangles in range, 1500 draw calls. Here ("cut") the
drawn ground of a file goes into cells of 2.4 km, the triangles as they are, drawn up to 1800 m from the cell's edge; a piece that is a collision mesh too stays one
mesh and gets a draw distance that reaches at least as far as its cell's (nothing is stored twice). Beyond that far_ground.kn5 ("far") takes over: one mesh a cell, points about 30 m apart
(13 m near roads, 60 m where no road is within 300 m), one picture for the whole map with the mean colour of each ground material. A cell's near and far version carry the same bounding sphere, lodOut =
lodIn, so there is never none and never both, whichever way the game measures. The far one reaches one point's distance over the edge and lies 0.6 m lower: no slits.
Shoulders of the road: a draw distance of 3000 m. Everything else, the collision meshes too, stays byte for byte (checked)."""
import json, mmap, os, struct, sys, time
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "v101"))
import drawmerge as D

CELL, NEAR, LOW = 2400.0, 1800.0, 0.6
PX0, PZ0, PXM, PN = -28000.0, -52000.0, 20.0, 4096       # the picture: its corner in the game's x, z, metres a pixel, pixels
DARK = {"terrain_forest": 0.86, "terrain_canopy": 0.86, "terrain_paving": 1.2}                        # (their ksAmbient / ksDiffuse against the grass's)
G_ROAD, G_LAND, G_WILD, ROAD_M, WILD_M = 13.0, 32.0, 60.0, 45.0, 300.0
SHOULDER = 3000.0
NVMAX = 60000


def key(q, g):
    return (np.floor(q[:, 0] / g).astype(np.int64) + 200000) * 1000003 + np.floor(q[:, 1] / g).astype(np.int64) + 200000


def write_mesh(o, nm, act_cast, mat, layer, lin, lout, c, r, A, F):
    b = nm.encode()
    o.write(struct.pack("<II", 2, len(b)) + b + struct.pack("<IB3B", 0, 1, act_cast, 1, 0) + struct.pack("<I", len(A)))
    o.write(A.astype("<f4").tobytes()); o.write(struct.pack("<I", F.size)); o.write(F.astype("<u2").tobytes())
    o.write(struct.pack("<Ii2f4fB", mat, layer, lin, lout, *map(float, c), float(r), 1))


def pieces(A, F):
    """compact vertices, at most NVMAX a piece (cut along the longer side)"""
    u, inv = np.unique(F, return_inverse=True)
    if len(u) <= NVMAX and len(F) * 3 <= 4 * NVMAX * 3:
        yield A[u], inv.reshape(-1, 3)
        return
    c = A[F][:, :, [0, 2]].mean(1)
    k = int(np.argmax(np.ptp(c, axis=0)))
    m = c[:, k] <= np.median(c[:, k])
    yield from pieces(A, F[m]); yield from pieces(A, F[~m])


def cut(out, src, part, rep=None):
    t0 = time.time()
    f = open(src, "rb"); m = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    mats, kc, head, L = D.nodes(m)
    take, shoulder, road = [], [], []
    for i, (s, e, nm, d) in enumerate(L):
        if not d:
            continue
        h, mt = d[2], mats[d[2][7]]
        drawn = h[15] and h[3] and h[1]
        if drawn and mt.startswith(("det_street", "road_asphalt")):
            road.append(np.ndarray((h[5], 11), "<f4", m, d[0])[:, [0, 2]].astype(float))
        if drawn and not h[4] and h[10] <= 0 and h[6] and mt.startswith("terrain_"):
            take.append(i)
        elif drawn and h[10] <= 0 and mt == "road_shoulder" and not nm[:1].isdigit():
            shoulder.append(i)
    if not take:
        sys.exit("STOP: %s has no ground without a draw distance (done already?)" % src)
    # all of it in one table
    VA, FA, MA, LY, CA, off = [], [], [], [], [], 0
    OW = []
    for i in take:
        OW.append(np.full(L[i][3][2][6], i if L[i][2][:1].isdigit() else -1))
        vo, io, h = L[i][3]
        VA.append(np.ndarray((h[5], 11), "<f4", m, vo)); FA.append(np.ndarray((h[6], 3), "<u2", m, io).astype(np.int64) + off); off += h[5]
        MA.append(np.full(h[6], h[7])); CA.append(np.full(h[6], h[2])); LY.append(np.full(h[6], h[8]))
    V, F, M, CS, LY = np.vstack(VA), np.vstack(FA), np.concatenate(MA), np.concatenate(CA), np.concatenate(LY)
    P = V[:, :3].astype(float)
    X = P[:, [0, 2]]
    # near a road: finer
    R = np.unique(key(np.vstack(road), ROAD_M / 2)) if road else np.zeros(0, np.int64)
    base = np.floor(X / (ROAD_M / 2)).astype(np.int64) + 200000
    nearroad = np.zeros(len(X), bool)
    for a in (-2, -1, 0, 1, 2):
        for b in (-2, -1, 0, 1, 2):
            k = (base[:, 0] + a) * 1000003 + base[:, 1] + b
            j = np.clip(np.searchsorted(R, k), 0, max(len(R) - 1, 0))
            if len(R):
                nearroad |= R[j] == k
    R2 = np.unique(key(np.vstack(road), WILD_M / 2)) if road else np.zeros(0, np.int64)
    base = np.floor(X / (WILD_M / 2)).astype(np.int64) + 200000
    land = np.zeros(len(X), bool)
    for a in (-2, -1, 0, 1, 2):
        for b in (-2, -1, 0, 1, 2):
            k = (base[:, 0] + a) * 1000003 + base[:, 1] + b
            if len(R2):
                land |= R2[np.clip(np.searchsorted(R2, k), 0, len(R2) - 1)] == k
    # clusters over every material alike, so that their borders stay closed
    ck = np.where(nearroad, key(X, G_ROAD) * 4 + 1, np.where(land, key(X, G_LAND) * 4, key(X, G_WILD) * 4 + 2))
    u, cl = np.unique(ck, return_inverse=True); del ck, base, k, j, nearroad, land
    n = np.bincount(cl).astype(float)
    mean = np.stack([np.bincount(cl, P[:, q]) / n for q in range(3)], 1)
    nrm = np.stack([np.bincount(cl, V[:, 3 + q].astype(float)) / n for q in range(3)], 1)
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
    # the region's outer edge keeps its points (a cluster with an edge point sits on it)
    pos = np.unique(np.round(P * 100).astype(np.int64), axis=0, return_inverse=True)[1].ravel()
    E = np.sort(pos[np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])], axis=1)
    ek = E[:, 0] * (pos.max() + 1) + E[:, 1]
    eu, ec = np.unique(ek, return_counts=True)
    edge_pos = np.zeros(pos.max() + 1, bool)
    q = eu[ec == 1]; edge_pos[q // (pos.max() + 1)] = True; edge_pos[q % (pos.max() + 1)] = True
    on = edge_pos[pos]; del E, ek, eu, ec, q, edge_pos, pos          # (Ajka: 2 GB)
    if on.any():
        ne = np.bincount(cl[on], minlength=len(u)).astype(float)
        g = ne > 0
        for q in range(3):
            mean[g, q] = (np.bincount(cl[on], P[on, q], minlength=len(u)) / np.maximum(ne, 1))[g]
    # an example point of each cluster for the picture's coordinates
    ex = np.zeros(len(u), np.int64); ex[cl[::-1]] = np.arange(len(cl))[::-1]
    W = V[ex].copy()
    W[:, 0], W[:, 1], W[:, 2] = mean[:, 0], mean[:, 1] - LOW, mean[:, 2]
    W[:, 3:6] = nrm
    OW = np.concatenate(OW)
    # triangles
    cen = X[F].mean(1)
    cell = np.floor(cen / CELL).astype(np.int64)
    ckey = (cell[:, 0] + 5000) * 100003 + cell[:, 1] + 5000
    C = cl[F]
    good = (C[:, 0] != C[:, 1]) & (C[:, 1] != C[:, 2]) & (C[:, 0] != C[:, 2])
    # narrow strips (the patches between two regions) would shrink to nothing: they stay as they are, drawn at any distance
    pa = lambda t: 0.5 * np.abs((t[:, 1, 0] - t[:, 0, 0]) * (t[:, 2, 2] - t[:, 0, 2]) - (t[:, 2, 0] - t[:, 0, 0]) * (t[:, 1, 2] - t[:, 0, 2]))      # noqa: E731
    near_a = pa(P[F]); keep_t = np.zeros(len(F), bool); left_a = 0.0
    for i in np.unique(OW[OW >= 0]):
        t = np.nonzero(OW == i)[0]; g_ = t[good[t]]
        T = np.unique(np.sort(C[g_], axis=1), axis=0) if len(g_) else np.zeros((0, 3), np.int64)
        fa = float(pa(W[T][:, :, :3].astype(float)).sum()) if len(T) else 0.0
        if fa < 0.75 * float(near_a[t].sum()) and len(t) < 40000:
            keep_t[t] = True; left_a += float(near_a[t].sum()); take.remove(int(i))
    if keep_t.any():
        k_ = ~keep_t; F, M, CS, LY, OW, C, good, cen, ckey = (q[k_] for q in (F, M, CS, LY, OW, C, good, cen, ckey))
    tmp = out + ".lod.tmp"
    gone = set(take); sh = set(shoulder)
    n_near = n_far = t_near = t_far = v_far = 0
    order = np.argsort(ckey, kind="stable"); cu, cs = np.unique(ckey[order], return_index=True); ce = np.r_[cs[1:], len(order)]
    rows = {int(k): order[a:b] for k, a, b in zip(cu, cs, ce)}
    gt = np.nonzero(good)[0]                                       # cluster -> the good triangles on it (for the rim)
    ct = C[gt].ravel(); co = np.argsort(ct, kind="stable"); ctri = np.repeat(gt, 3)[co]; cstart = np.searchsorted(ct[co], np.arange(len(u) + 1))
    own_lod, FAR = {}, []
    ball = {}
    for k, ix in rows.items():
        g_ = ix[good[ix]]
        t = np.zeros(0, np.int64)
        if len(g_):
            q = np.unique(C[g_]); t = np.unique(np.concatenate([ctri[cstart[w]:cstart[w + 1]] for w in q]))
            T = C[t]; s_ = np.sort(T, axis=1)
            _, w = np.unique((s_[:, 0] * len(u) + s_[:, 1]) * 1.0 * len(u) + s_[:, 2], return_index=True)
            t, T = t[w], T[w]
            p = W[T][:, :, :3].astype(float)
            ny = (p[:, 1, 2] - p[:, 0, 2]) * (p[:, 2, 0] - p[:, 0, 0]) - (p[:, 1, 0] - p[:, 0, 0]) * (p[:, 2, 2] - p[:, 0, 2])      # up?
            ok = np.abs(ny) > 1.0
            t, T, ny = t[ok], T[ok].copy(), ny[ok]
            T[ny < 0] = T[ny < 0][:, [0, 2, 1]]
        Q = P[np.unique(F[ix])]
        if len(t):
            Q = np.vstack([Q, W[np.unique(T)][:, :3].astype(float)])
        lo, hi = Q.min(0), Q.max(0)
        c = ((lo + hi) / 2).astype(np.float32); r = float(np.linalg.norm((hi - lo) / 2)) * 1.0001 + 0.5; lod = float(np.float32(NEAR + r))
        ball[k] = (c, r, lod)
        for i in np.unique(OW[ix][OW[ix] >= 0]):
            h = L[i][3][2]
            own_lod[int(i)] = max(own_lod.get(int(i), 0.0), lod + float(np.linalg.norm(np.array(h[11:14]) - c)) + max(0.0, r - h[14]) + 1.0)
        if len(t):
            for A, G in pieces(W, T):
                FAR.append((A, G, c, r, lod)); n_far += 1; t_far += len(G); v_far += len(A)
    with open(tmp, "wb") as o:
        a = 0
        def upto(e):
            nonlocal a
            while a < e:
                k = min(e, a + (1 << 24)); o.write(m[a:k]); a = k
        for i, (s, e, nm, d) in enumerate(L):
            if i in gone and nm[:1].isdigit():          # stays, with a draw distance
                upto(e - 21); o.write(struct.pack("<f", own_lod[i])); a = e - 17
            elif i in gone:
                upto(s); a = e
            elif i in sh:
                upto(e - 21); o.write(struct.pack("<f", SHOULDER + d[2][14])); a = e - 17
        upto(len(m))
        kept = sum(1 for i in take if L[i][2][:1].isdigit())
        for k, ix in rows.items():
            c, r, lod = ball[k]
            t_near += len(ix); ix = ix[OW[ix] < 0]
            for mt in np.unique(M[ix]):
                t = ix[M[ix] == mt]
                for A, G in pieces(V, F[t]):
                    write_mesh(o, "TLN_%05d" % n_near, int(CS[t[0]]), int(mt), int(LY[t[0]]), 0.0, lod, c, r, A, G); n_near += 1
        o.seek(kc); o.write(struct.pack("<I", len(L) - (len(take) - kept) + n_near))
    # which material lies where: points of every triangle, about one per 60 m2
    del rows, order, good, C, ctri, co, ct, gt
    un, iv = np.unique(M, return_inverse=True); rg = np.random.default_rng(5); KU, WS = [], []
    for q0 in range(0, len(F), 1000000):                           # a million triangles at a time (all at once ran out of memory for Ajka)
        f_ = F[q0:q0 + 1000000]; iv_ = iv[q0:q0 + 1000000]
        ar = np.linalg.norm(np.cross(P[f_[:, 1]] - P[f_[:, 0]], P[f_[:, 2]] - P[f_[:, 0]]), axis=1) / 2
        num = np.clip((ar / 60.0).astype(int) + 1, 1, 400); ti = np.repeat(np.arange(len(f_)), num)
        a1, a2 = rg.random(len(ti)), rg.random(len(ti)); fl = a1 + a2 > 1; a1[fl], a2[fl] = 1 - a1[fl], 1 - a2[fl]
        x = X[f_[ti, 0]] + (X[f_[ti, 1]] - X[f_[ti, 0]]) * a1[:, None] + (X[f_[ti, 2]] - X[f_[ti, 0]]) * a2[:, None]
        px = np.floor((x - (PX0, PZ0)) / PXM).astype(np.int64)
        assert (px >= 0).all() and (px < PN).all(), "the picture is too small for the map: %s %s" % (x.min(0), x.max(0))
        k1, i1 = np.unique((px[:, 1] * PN + px[:, 0]) * len(un) + iv_[ti], return_inverse=True); KU.append(k1); WS.append(np.bincount(i1, (ar / num)[ti]))
    ku, ki = np.unique(np.concatenate(KU), return_inverse=True); wsum = np.bincount(ki, np.concatenate(WS)); del KU, WS, P, X, F, ti, x, px, a1, a2, fl
    np.savez(part, A=np.vstack([q[0] for q in FAR]).astype(np.float32), nA=[len(q[0]) for q in FAR], G=np.vstack([q[1] for q in FAR]).astype(np.uint16), nG=[len(q[1]) for q in FAR],
             c=np.array([q[2] for q in FAR]), r=[q[3] for q in FAR], lod=[q[4] for q in FAR], cell=ku // len(un), mat=ku % len(un), w=wsum, names=[mats[q] for q in un])
    # check: everything else byte for byte, the near ground triangle for triangle
    f2 = open(tmp, "rb"); m2 = mmap.mmap(f2.fileno(), 0, access=mmap.ACCESS_READ)
    mats2, kc2, head2, L2 = D.nodes(m2)
    assert mats2 == mats and m2[:kc2] == m[:kc]
    rest = [q for i, q in enumerate(L) if i not in gone or q[2][:1].isdigit()]; rest2 = [q for q in L2 if not q[2].startswith("TLN_")]
    assert len(rest) == len(rest2), (len(rest), len(rest2))
    for q, w in zip(rest, rest2):
        assert m[q[0]:q[1] - 21] == m2[w[0]:w[1] - 21], q[2]
    s1 = sum(D.tri_sum(m, L[i][3]) for i in take if not L[i][2][:1].isdigit()) & (2 ** 64 - 1); s2 = sum(D.tri_sum(m2, q[3]) for q in L2 if q[2].startswith("TLN_")) & (2 ** 64 - 1)
    if s1 != s2:
        sys.exit("STOP: %s: the near ground is not the same" % src)
    r_ = dict(file=os.path.basename(src), near=[n_near + kept, int(t_near)], far=[n_far, int(t_far), int(v_far)], shoulders=len(shoulder), strips=[int(keep_t.sum()), round(left_a)], mb=[round(len(m) / 2 ** 20), round(len(m2) / 2 ** 20)])
    m2.close(); f2.close(); os.replace(tmp, out)
    print("%s: ground in two versions: near %d meshes %.2f M triangles (the same ones), far %d meshes %.2f M triangles, %d -> %d MB, narrow strips left as they are: %d triangles, %.0f s" % (r_["file"], n_near + kept, t_near / 1e6, n_far, t_far / 1e6, *r_["mb"], int(keep_t.sum()), time.time() - t0), flush=True)
    if rep:
        open(rep, "a", encoding="utf-8").write(json.dumps(r_) + "\n")


def far(out, *parts):
    """far_ground.kn5: every region's far ground, one material"""
    sys.path[:0] = ["."]
    from PIL import Image
    import kn5_writer as K
    Image.MAX_IMAGE_PIXELS = None
    col, wt = np.zeros((PN * PN, 3)), np.zeros(PN * PN)
    stem = lambda n: {"terrain_paving": "det_concrete"}.get(n, n if n.split("_")[1] not in ("grass", "forest", "rock", "canopy") else n.split("_")[1])      # noqa: E731
    mean = {}
    w = K.KN5Writer("farground")
    N = []
    for p in parts:
        d = np.load(p, allow_pickle=False)
        nm = [str(q) for q in d["names"]]
        for n in nm:
            if n not in mean:
                mean[n] = np.asarray(Image.open("textures/%s_diff.png" % stem(n)).convert("RGB"), float).reshape(-1, 3).mean(0) * DARK.get(n, 1.0)
        cm = np.array([mean[n] for n in nm])
        for q in range(3):
            np.add.at(col[:, q], d["cell"], d["w"] * cm[d["mat"], q])
        np.add.at(wt, d["cell"], d["w"]); N.append(d)
    im = (col / np.maximum(wt, 1e-9)[:, None]).reshape(PN, PN, 3); have = (wt > 0).reshape(PN, PN)
    for _ in range(12):                                # over the edges, so that no black creeps in
        p, h = np.pad(im * have[:, :, None], ((1, 1), (1, 1), (0, 0))), np.pad(have.astype(float), 1)
        s, n = p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:], h[:-2, 1:-1] + h[2:, 1:-1] + h[1:-1, :-2] + h[1:-1, 2:]
        new = ~have & (n > 0); im[new] = s[new] / n[new][:, None]; have |= new
    im[~have] = mean.get("terrain_grass", (90, 100, 60))
    pic = Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)); pic.save(out[:-4] + ".png")
    w.add_texture("far_ground.dds", K.make_dds(pic, "DXT1"))
    w.add_material("far_ground", "ksPerPixel", K.PERPIXEL_PROPS(0.26, 0.22), [("txDiffuse", "far_ground.dds")])
    w.write(out)                                       # head and material; the meshes behind it with their own spheres
    with open(out, "rb") as f0:
        b = f0.read()
    mats, kc, head, L = D.nodes(b)
    n = t = 0
    with open(out + ".tmp", "wb") as o:
        o.write(b)
        for d in N:
            a = np.r_[0, np.cumsum(d["nA"])]; g = np.r_[0, np.cumsum(d["nG"])]
            for q in range(len(d["nA"])):
                A = d["A"][a[q]:a[q + 1]].copy(); G = d["G"][g[q]:g[q + 1]]
                A[:, 6], A[:, 7] = (A[:, 0] - PX0) / (PXM * PN), (A[:, 2] - PZ0) / (PXM * PN)
                A[:, 8:11] = (1, 0, 0)
                write_mesh(o, "FARG_%05d" % n, 0, 0, 0, float(d["lod"][q]), 100000.0, d["c"][q], float(d["r"][q]), A, G); n += 1; t += len(G)
        o.seek(kc); o.write(struct.pack("<I", len(L) + n))
    os.replace(out + ".tmp", out)
    with open(out, "rb") as f1:
        assert len(D.nodes(mmap.mmap(f1.fileno(), 0, access=mmap.ACCESS_READ))[3]) == len(L) + n
    print("%s: %d meshes, %.2f M triangles, %.1f MB, colours: %s" % (os.path.basename(out), n, t / 1e6, os.path.getsize(out) / 1e6, {k: tuple(int(q) for q in v) for k, v in mean.items()}))


if __name__ == "__main__":
    dict(cut=cut, far=far)[sys.argv[1]](*sys.argv[2:])
