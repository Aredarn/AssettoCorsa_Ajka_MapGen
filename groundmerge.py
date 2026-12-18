"""
groundmerge.py - fewer draw calls (v100): the drawn ground of a finished kn5 (GRASS / TERRAIN meshes, cut small for the
collision) is put together by material in 2 km tiles. The GRASS pieces stay as collision only (not drawn), the TERRAIN
pieces, which have no collision, are left out.   groundmerge.py out.kn5 in.kn5
"""
import collections
import mmap
import re
import struct
import sys

import numpy as np

TILE = 2000.0
LIMIT = 64000
REC = 44


def u4(m, p):
    return struct.unpack_from("<I", m, p)[0]


def st(m, p):
    n = u4(m, p)
    return bytes(m[p + 4:p + 4 + n]), p + 4 + n


def nodes(m):
    """(materials, root: start, offset of its child count, end; meshes: (start, end, name, nv, vo, ni, io, mi, tail))"""
    v = u4(m, 6)
    p = 10 + (4 if v > 5 else 0)
    n = u4(m, p); p += 4
    for _ in range(n):
        p += 4
        _, p = st(m, p)
        p += 4 + u4(m, p)
    n = u4(m, p); p += 4
    mats = []
    for _ in range(n):
        nm, p = st(m, p)
        _, p = st(m, p)
        mats.append(nm.decode()); p += 2 + (4 if v > 4 else 0)
        for q in (0, 1):
            c = u4(m, p); p += 4
            for _ in range(c):
                _, p = st(m, p); p += 40 if q == 0 else 4
                if q:
                    _, p = st(m, p)
    assert u4(m, p) == 1
    _, kc = st(m, p + 4)
    kids = u4(m, kc)
    head_end = kc + 4 + 1 + 64
    p = head_end
    L = []
    for _ in range(kids):
        s = p
        c = u4(m, p)
        nm, p = st(m, p + 4)
        assert u4(m, p) == 0, "a node with children below the root: " + nm.decode()
        p += 5
        if c == 1:
            p += 64
            L.append((s, p, nm.decode(), None)); continue
        p += 3
        nv = u4(m, p); vo = p + 4; p = vo + nv * REC
        ni = u4(m, p); io = p + 4; p = io + ni * 2
        L.append((s, p + 33, nm.decode(), (nv, vo, ni, io, u4(m, p), p)))
        p += 33
    assert p == len(m), (p, len(m))
    return mats, kc, head_end, L


def main(out, src):
    f = open(src, "rb")
    m = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    mats, kc, he, L = nodes(m)
    G = collections.defaultdict(list)
    n_keep = 0
    stat = collections.Counter()
    with open(out, "wb") as o:
        o.write(m[:he])
        for s, e, nm, d in L:
            k = re.match(r"^(\d*)([A-Za-z]+)", nm)
            if d and k and mats[d[4]].startswith("terrain_") and m[e - 1] and (k[2] == "TERRAIN" or (k[1] and k[2] == "GRASS")):
                nv, vo, ni, io, mi, t = d
                A = np.ndarray((nv, 11), "<f4", m, vo).copy()
                F = np.ndarray((ni // 3, 3), "<u2", m, io).astype(np.int64)
                cen = A[:, [0, 2]][F].mean(1)
                tile = np.floor(cen / TILE).astype(np.int64)
                for c in np.unique(tile, axis=0):
                    q = F[(tile == c).all(1)]
                    u, inv = np.unique(q, return_inverse=True)
                    G[mi, int(c[0]), int(c[1])].append((A[u], inv.reshape(-1, 3)))
                stat["in"] += 1
                stat["tris"] += len(F)
                if k[2] == "GRASS":                       # collision only from now on
                    b = bytearray(m[s:e]); b[-1] = 0
                    o.write(b); n_keep += 1
                continue
            o.write(m[s:e]); n_keep += 1
        new = 0
        for (mi, cx, cy), P in sorted(G.items()):
            packs = [[]]
            n = 0
            for A, F in P:
                if n + len(A) > LIMIT and packs[-1]:
                    packs.append([]); n = 0
                packs[-1].append((A, F)); n += len(A)
            for pk in packs:
                off = np.cumsum([0] + [len(a) for a, _ in pk])
                A = np.concatenate([a for a, _ in pk]); F = np.concatenate([q + k for (_, q), k in zip(pk, off)])
                assert len(A) <= 65535
                stat["out tris"] += len(F)
                parts = [F[i:i + 21800] for i in range(0, len(F), 21800)]     # (no index count past 65535)
                for F in parts:
                    u, inv = np.unique(F, return_inverse=True)
                    B, I = A[u], inv.astype("<u2")
                    lo, hi = B[:, :3].min(0), B[:, :3].max(0); c = (lo + hi) / 2
                    r = float(np.sqrt(((B[:, :3] - c) ** 2).sum(1).max()))
                    nm = ("DRAWN_%s_%05d" % (mats[mi].upper(), new)).encode(); new += 1
                    o.write(struct.pack("<I", 2) + struct.pack("<I", len(nm)) + nm + struct.pack("<I", 0) + b"\x01" + b"\x00\x01\x00"
                            + struct.pack("<I", len(B)) + B.astype("<f4").tobytes() + struct.pack("<I", I.size) + I.tobytes()
                            + struct.pack("<II", mi, 0) + struct.pack("<ff", 0.0, 0.0) + struct.pack("<ffff", *c, r) + b"\x01")
        o.seek(kc); o.write(struct.pack("<I", n_keep + new))
    assert stat["tris"] == stat["out tris"]
    print("%s: %d drawn ground meshes -> %d, %.2f M triangles, meshes now %d" % (src, stat["in"], new, stat["tris"] / 1e6, n_keep + new), flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
