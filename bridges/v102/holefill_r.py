"""
holefill.py - holes in the drawn ground beside the roads (v99: strips of sky at the kerb corners, 1-30 m2) closed on the finished
kn5s: a 0.2 m raster of everything that faces up within NEAR m of a road, the open spots inside it filled with a small mesh of
the material around them, tucked 4 cm under its neighbours, drawn and solid.
    holefill.py <kn5 dir> <out dir> [x y r]     writes patched copies (only files that get a patch) and <out>/holefill.json
"""
import collections
import glob
import json
import mmap
import os
import re
import struct
import sys
import time

import numpy as np

H = "G:/SteamLibrary/steamapps/common/Blender/bakony_ac"; REG = sys.argv[3]
sys.path[:0] = [H, os.path.join(H, "bridges")]
import groundmerge as GM  # noqa: E402
import kn5r  # noqa: E402
import kn5_writer as KW  # noqa: E402

G, TILE, NEAR, MAX_M2, MIN_M2 = 0.2, 800.0, 9.0, 120.0, 0.06
GROUND = ("terrain_", "det_street", "road_asphalt", "det_asphalt", "det_paver", "det_gravel", "det_concrete", "det_fs_paver", "road_shoulder", "det_kerb")


def up(T):
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    n2 = np.linalg.norm(n, axis=1)
    return (n[:, 2] > 0.25 * n2) & (n2 > 1e-7)


def sample(T, step):
    """points closer than `step` over the triangles, as chunks of (points, index of the triangle)"""
    e = np.max([np.linalg.norm(T[:, a, :2] - T[:, b, :2], axis=1) for a, b in ((0, 1), (1, 2), (2, 0))], axis=0)
    n = np.maximum(np.ceil(e / step), 1).astype(int)
    n = np.where(n > 6, np.ceil(1.25 ** np.ceil(np.log(n) / np.log(1.25))).astype(int), n)
    for k in np.unique(n):
        w = np.nonzero(n == k)[0]
        i, j = np.meshgrid(np.arange(k + 1), np.arange(k + 1))
        q = i + j <= k
        a, b = i[q] / k, j[q] / k
        c = 1 - a - b
        m = max(1, 2000000 // len(a))
        for s in range(0, len(w), m):
            u = T[w[s:s + m]]
            yield (u[:, None, 0] * a[None, :, None] + u[:, None, 1] * b[None, :, None] + u[:, None, 2] * c[None, :, None]).reshape(-1, 3), np.repeat(w[s:s + m], len(a))


def grow(m, n):
    for _ in range(n):
        o = m.copy()
        o[1:] |= m[:-1]; o[:-1] |= m[1:]; o[:, 1:] |= m[:, :-1]; o[:, :-1] |= m[:, 1:]
        m = o
    return m


def clip(T, x0, y0, s):
    """triangles that touch the tile; the big ones cut down by halving so that little is sampled outside it"""
    k = (T[:, :, 0].max(1) > x0) & (T[:, :, 0].min(1) < x0 + s) & (T[:, :, 1].max(1) > y0) & (T[:, :, 1].min(1) < y0 + s)
    T = T[k]
    for _ in range(14):
        L = np.stack([np.linalg.norm(T[:, a, :2] - T[:, b, :2], axis=1) for a, b in ((0, 1), (1, 2), (2, 0))], 1)
        big = L.max(1) > 60.0
        if not big.any():
            break
        B, j = T[big], L[big].argmax(1)
        r = np.arange(len(B))
        a, b, c = B[r, j], B[r, (j + 1) % 3], B[r, (j + 2) % 3]
        m = (a + b) / 2
        N = np.concatenate([np.stack([a, m, c], 1), np.stack([m, b, c], 1)])
        k = (N[:, :, 0].max(1) > x0) & (N[:, :, 0].min(1) < x0 + s) & (N[:, :, 1].max(1) > y0) & (N[:, :, 1].min(1) < y0 + s)
        T = np.concatenate([T[~big], N[k]])
    return T


def components(m):
    """labels of 8-connected cells of a sparse mask"""
    I, J = np.nonzero(m)
    key = {(i, j): k for k, (i, j) in enumerate(zip(I.tolist(), J.tolist()))}
    lab = -np.ones(len(I), int)
    n = 0
    for s in range(len(I)):
        if lab[s] >= 0:
            continue
        st = [s]; lab[s] = n
        while st:
            a, b = I[st[-1]], J[st.pop()]
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    q = key.get((int(a) + dx, int(b) + dy))
                    if q is not None and lab[q] < 0:
                        lab[q] = n; st.append(q)
        n += 1
    return I, J, lab, n


def main(src, out, only=None):
    t0 = time.time()
    files = sorted(glob.glob(src + "/*scenery.kn5"))
    ME = []                                                       # (file, mesh tuple, kind)
    tiles = collections.defaultdict(list)
    roads = set()
    for fi, f in enumerate(files):
        for q in kn5r.meshes(f):
            nm, mt, fl, A, I, lod, rend, bs = q
            if not rend or lod[0] > 0 or mt.startswith(("tree", "crop")) or "FAR" in nm or "SKIRT" in nm or re.match(r"^\d*(PLANT|TREE)", nm):
                continue
            rd = bool(re.match(r"^\d+ROAD", nm))
            k = len(ME)
            ME.append((fi, mt, A, I, rd))
            x, y, r = bs[0], -bs[2], bs[3]
            for a in range(int((x - r) // TILE), int((x + r) // TILE) + 1):
                for b in range(int((y - r) // TILE), int((y + r) // TILE) + 1):
                    tiles[a, b].append(k)
            if rd and REG in os.path.basename(f):
                V = kn5r.xyz(A)
                roads |= set(map(tuple, np.unique(np.floor(V[:, :2] / TILE).astype(int), axis=0).tolist()))
    if only:
        roads = {t for t in roads if abs((t[0] + .5) * TILE - only[0]) < only[2] + TILE / 2 and abs((t[1] + .5) * TILE - only[1]) < only[2] + TILE / 2}
    print(len(ME), "meshes,", len(roads), "tiles with roads", flush=True)
    mats = sorted({m[1] for m in ME})
    mid = {m: i for i, m in enumerate(mats)}
    pad = 12.0
    N = int(round((TILE + 2 * pad) / G))
    P = collections.defaultdict(list)                             # (file, material, road) -> [(V, F)]
    rep = []
    for tn, (a, b) in enumerate(sorted(roads)):
        x0, y0 = a * TILE - pad, b * TILE - pad
        Z = np.full((N, N), -1e9, np.float32); W = np.full((N, N), -1, np.int16); FI = np.zeros((N, N), np.int8)
        cov, R = np.zeros((N, N), bool), np.zeros((N, N), bool)
        for pa in (0, 1):                                         # first the roads (they say where to look), then all else
            if pa:
                near = grow(R[::5, ::5], int(NEAR / (5 * G)))
                near = np.repeat(np.repeat(near, 5, 0), 5, 1)[:N, :N]
            for k in tiles[a, b]:
                fi, mt, A, I, rd = ME[k]
                if rd != (pa == 0):
                    continue
                T = kn5r.xyz(A)[np.asarray(I).astype(np.int64)]
                T = clip(T[up(T)], x0, y0, N * G)
                if not len(T):
                    continue
                gr = mt.startswith(GROUND)
                for p, _ in sample(T, G * 0.8):
                    i, j = np.floor((p[:, 0] - x0) / G).astype(np.int64), np.floor((p[:, 1] - y0) / G).astype(np.int64)
                    o = (i >= 0) & (j >= 0) & (i < N) & (j < N)
                    if pa:
                        o[o] = near[i[o], j[o]]
                    i, j, z = i[o], j[o], p[o, 2]
                    if not len(i):
                        continue
                    cov[i, j] = True
                    if rd:
                        R[i, j] = True
                    if gr:
                        g = z > Z[i, j]
                        Z[i[g], j[g]] = z[g]; W[i[g], j[g]] = mid[mt]; FI[i[g], j[g]] = fi
        hole = near & ~cov
        c = int(round(pad / G))
        I, J, lab, n = components(hole)
        for q in range(n):
            w = lab == q
            i, j = I[w], J[w]
            ci, cj = i.mean(), j.mean()
            m2 = len(i) * G * G
            if not (c <= ci < N - c and c <= cj < N - c) or m2 < MIN_M2 or m2 > MAX_M2:
                continue
            i0, i1, j0, j1 = max(i.min() - 4, 0), min(i.max() + 5, N), max(j.min() - 4, 0), min(j.max() + 5, N)
            h = np.zeros((i1 - i0, j1 - j0), bool); h[i - i0, j - j0] = True
            if (~near[i0:i1, j0:j1] & grow(h, 1)).any():          # open towards the part not looked at
                continue
            ring = grow(h, 2) & ~h
            z, mt, fi = Z[i0:i1, j0:j1], W[i0:i1, j0:j1], FI[i0:i1, j0:j1]
            ok = ring & (z > -1e8)
            if ok.sum() < 0.8 * ring.sum() or np.ptp(z[ok]) > 2.5:    # not open ground (a yard inside a house, a wall's foot)
                rep.append((round(float(x0 + ci * G), 1), round(float(y0 + cj * G), 1), round(m2, 2), "left"))
                continue
            f = np.where(ok, z, np.nan).astype(float)
            fixed = ok.copy()
            use = grow(h, 2) & (ok | h)
            for _ in range(400):                                  # heights in the hole: the mean of the neighbours
                s = np.zeros_like(f); cn = np.zeros_like(f)
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    r_ = np.roll(f, (dx, dy), (0, 1)); g_ = np.isfinite(r_)
                    s += np.where(g_, r_, 0); cn += g_
                new = np.where(fixed, f, np.where(h & (cn > 0), s / np.maximum(cn, 1), np.nan))
                d = np.nanmax(np.abs(new - f)[h]) if np.isfinite(f[h]).all() else 1.0
                f = new
                if d < 1e-3:
                    break
            low = f.copy()                                        # under its neighbours at the rim
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    low = np.fmin(low, np.roll(f, (dx, dy), (0, 1)))
            f = np.where(fixed, low - 0.04, f)
            ii, jj = np.nonzero(use)
            ix = -np.ones(use.shape, int); ix[ii, jj] = np.arange(len(ii))
            V = np.c_[x0 + (i0 + ii + .5) * G, y0 + (j0 + jj + .5) * G, f[ii, jj]]
            A_, B_, C_, D_ = ix[:-1, :-1], ix[1:, :-1], ix[1:, 1:], ix[:-1, 1:]
            g = (A_ >= 0) & (B_ >= 0) & (C_ >= 0) & (D_ >= 0)
            F = np.concatenate([np.c_[A_[g], B_[g], C_[g]], np.c_[A_[g], C_[g], D_[g]]])
            if not len(F):
                continue
            t_ = [q_ for q_ in mt[ok].astype(int).tolist() if mats[q_].startswith("terrain_")]   # (between kerb and path: grass)
            mm = mats[np.bincount(t_).argmax()] if t_ else "terrain_grass"
            ff = int(np.bincount(fi[ok].astype(int)).argmax())
            P[ff, mm].append((V, F))
            rep.append((round(float(x0 + ci * G), 1), round(float(y0 + cj * G), 1), round(m2, 2), mm))
        if tn % 25 == 0:
            print("  tile %d, %.0f s, filled %d" % (tn, time.time() - t0, sum(len(v) for v in P.values())), flush=True)
    os.makedirs(out, exist_ok=True)
    json.dump(rep, open(out + "/holefill.json", "w"))
    L = [r for r in rep if r[3] != "left"]
    print("filled %d holes, %.0f m2; left %d (%.0f m2); by material %s" % (len(L), sum(r[2] for r in L), len(rep) - len(L), sum(r[2] for r in rep if r[3] == "left"),
                                                                           dict(collections.Counter(r[3] for r in L).most_common(8))))
    for ff in sorted({k[0] for k in P}):
        if REG not in os.path.basename(files[ff]):
            print("left alone (another region's):", os.path.basename(files[ff]), sum(len(v) for k, v in P.items() if k[0] == ff)); continue
        fh = open(files[ff], "rb")
        m = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)
        names, kc, he, nodes = GM.nodes(m)
        have = {q[2] for q in nodes}
        add, i = [], 0
        for (f_, mm), parts in sorted(P.items()):
            if f_ != ff:
                continue
            cells = collections.defaultdict(list)                 # one mesh per 500 m: few draw calls, small colliders
            for V, F in parts:
                cells[tuple((V[0, :2] // 500.0).astype(int))].append((V, F))
            for q in cells.values():
                off = np.cumsum([0] + [len(v) for v, _ in q])
                V = np.concatenate([v for v, _ in q]); F = np.concatenate([g + o for (_, g), o in zip(q, off)])
                Y = np.c_[V[:, 0], V[:, 2], -V[:, 1]]
                for part in KW.split_spatial(F, Y):
                    s, inv = np.unique(F[part], return_inverse=True)
                    T = inv.reshape(-1, 3); uv = V[s][:, :2] / 4.0; uv = np.c_[uv[:, 0], -uv[:, 1]] - np.floor(uv.min(0)) * [1, -1]
                    Nn, Tg = KW.normals_tangents(Y[s], T, uv)
                    key = "GRASS" if mm.startswith("terrain_") else "ROAD"
                    i += 1
                    while "%02d%s%03d" % (i % 100, key, i // 100 + 900) in have:
                        i += 1
                    nm = ("%02d%s%03d" % (i % 100, key, i // 100 + 900)).encode()
                    B = np.c_[Y[s], Nn, uv, Tg].astype("<f4")
                    ce = (Y[s].min(0) + Y[s].max(0)) / 2
                    add.append(struct.pack("<II", 2, len(nm)) + nm + struct.pack("<I", 0) + b"\x01\x00\x01\x00" + struct.pack("<I", len(B)) + B.tobytes()
                               + struct.pack("<I", T.size) + T.astype("<u2").tobytes() + struct.pack("<II", names.index(mm), 0) + struct.pack("<ff", 0, 0)
                               + struct.pack("<ffff", *ce, float(np.linalg.norm(Y[s] - ce, axis=1).max())) + b"\x01")
        t = out + "/" + os.path.basename(files[ff])
        with open(t, "wb") as o:
            o.write(m[:]); [o.write(q) for q in add]; o.seek(kc); o.write(struct.pack("<I", len(nodes) + len(add)))
        print(t, "+%d meshes" % len(add), flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
