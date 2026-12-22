"""drawmerge.py <out.kn5> <in.kn5>: the same picture with far fewer draw calls (v101 point 11).

Assetto Corsa draws every mesh with a call of its own, and the processor waits on that: v100 has 153381 drawn meshes, 12000-17000
of them within their draw distance from any one place, most of them a few triangles. Here drawn meshes of one kn5 with the same
material, shadow flag, layer and draw distance class are joined (plan_merge.py says which): vertices and triangles as they are,
one index list, a new bounding sphere, and lodOut = the farthest a member was drawn, measured from the new middle: nothing
disappears earlier than before.
  - collision meshes (name begins with a digit): name and geometry untouched; the ones whose drawn part went into a joined mesh are
    only marked "not drawn" (as the trunk colliders always were);
  - things without a draw distance (towers, halls, landmarks; not terrain, not roads): one where they are under a pixel high
    (1500 m per metre of height, at least 5500 m; none if that is past 30 km);
  - water, the radio towers' red lamps, transparent and hidden meshes: as they were.
The input is only read. The result is checked before it gets its name: the same drawn triangles vertex for vertex (a sum over
all of them, per material), the same collision meshes byte for byte."""
import collections
import json
import mmap
import os
import struct
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plan_merge as P

REC = 44
PX, NEAR, FAR = 1500.0, 5500.0, 30000.0


def u4(m, p):
    return struct.unpack_from("<I", m, p)[0]


def st(m, p):
    n = u4(m, p)
    return bytes(m[p + 4:p + 4 + n]), p + 4 + n


def nodes(m):
    """materials, offset of the root's child count, end of the root's head, [(start, end, name, d)], d = None for an empty node"""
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
        mats.append(nm.decode("utf8", "replace")); p += 2 + (4 if v > 4 else 0)
        for q in (0, 1):
            c = u4(m, p); p += 4
            for _ in range(c):
                _, p = st(m, p); p += 40 if q == 0 else 4
                if q:
                    _, p = st(m, p)
    assert u4(m, p) == 1
    _, kc = st(m, p + 4)
    kids = u4(m, kc)
    p = head = kc + 4 + 1 + 64
    L = []
    for _ in range(kids):
        s = p
        c = u4(m, p)
        nm, p = st(m, p + 4)
        assert u4(m, p) == 0, "a node with children below the root: %r" % nm
        act = m[p + 4]; p += 5
        if c == 1:
            p += 64
            L.append((s, p, nm.decode("utf8", "replace"), None)); continue
        assert c == 2, c
        fl = tuple(m[p:p + 3]); p += 3
        nv = u4(m, p); vo = p + 4; p = vo + nv * REC
        ni = u4(m, p); io = p + 4; p = io + ni * 2
        mi, ly = struct.unpack_from("<Ii", m, p); t = struct.unpack_from("<6f", m, p + 8); p += 33
        L.append((s, p, nm.decode("utf8", "replace"), (vo, io, (1, act, *fl, nv, ni // 3, mi, ly, *t, m[p - 1]))))
    assert p == len(m), (p, len(m))
    return mats, kc, head, L


MUL = np.random.default_rng(101).integers(1, 2 ** 63, (3, 11), dtype=np.uint64) | np.uint64(1)


def tri_sum(m, d):
    """a sum over the mesh's triangles that does not depend on their order or on the vertex numbers"""
    vo, io, h = d
    if not h[6]:
        return 0
    A = np.ndarray((h[5], 11), "<u4", m, vo).astype(np.uint64)
    F = np.ndarray((h[6], 3), "<u2", m, io)
    s = np.zeros(h[6], np.uint64)
    with np.errstate(over="ignore"):
        for k in range(3):
            v = (A * MUL[k]).sum(1, dtype=np.uint64)
            v ^= v >> np.uint64(31)
            s = s * np.uint64(0x9E3779B97F4A7C15) + v[F[:, k]]
        s ^= s >> np.uint64(29)
        s = s * np.uint64(0xBF58476D1CE4E5B9)
        return int(s.sum(dtype=np.uint64))


def account(m, mats, L):
    """per material: drawn meshes, vertices, triangles, sum; and the collision meshes' (name, bytes without the drawn mark) sum"""
    import hashlib
    D = collections.defaultdict(lambda: [0, 0, 0, 0])
    ph = hashlib.md5()
    nph = 0
    for s, e, nm, d in L:
        if nm[:1].isdigit() or d is None or not (d[2][15] and d[2][3]):
            if nm[:1].isdigit() or d is None:
                ph.update(m[s:e - 1] if d else m[s:e]); nph += 1
        if d and d[2][15] and d[2][3]:
            q = D[mats[d[2][7]]]
            q[0] += 1; q[1] += d[2][5]; q[2] += d[2][6]; q[3] = (q[3] + tri_sum(m, d)) & (2 ** 64 - 1)
    return D, (nph, ph.hexdigest())


def main(out, src):
    t0 = time.time()
    f = open(src, "rb")
    m = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    mats, kc, head, L = nodes(m)
    H = np.zeros((len(L), 16))
    for i, (s, e, nm, d) in enumerate(L):
        if d:
            H[i] = d[2]
    # a draw distance for what has none and is under a pixel high beyond it
    n_far = 0
    for i, (s, e, nm, d) in enumerate(L):
        if d and H[i, 10] <= 0 and H[i, 15] and H[i, 3] and mats[d[2][7]].startswith(("det_", "crop_")) and mats[d[2][7]] not in P.KEEP \
                and not nm[:1].isdigit():
            y = np.ndarray((d[2][5], 11), "<f4", m, d[0])[:, 1]
            far = max(NEAR, PX * float(np.ptp(y)))
            if far < FAR:
                H[i, 10] = far + H[i, 14]; n_far += 1
    names = [q[2] for q in L]
    groups = P.plan(names, H, mats)
    gone, mark = set(), set()
    spare = 1e9
    for _, g in groups:
        for i in g:
            (mark if names[i][:1].isdigit() else gone).add(int(i))
    tmp = out + ".draw.tmp"
    with open(tmp, "wb") as o:
        a = 0                                                  # (runs of untouched bytes are copied in one go)

        def upto(e):
            nonlocal a
            while a < e:
                k = min(e, a + (1 << 24)); o.write(m[a:k]); a = k
        for i, (s, e, nm, d) in enumerate(L):
            if i in gone:
                upto(s); a = e
            elif i in mark:
                upto(e - 1); o.write(b"\x00"); a = e
            elif d and H[i, 10] != d[2][10]:                 # its new draw distance
                upto(e - 21); o.write(struct.pack("<f", H[i, 10])); a = e - 17
        upto(len(m))
        for n, (k, g) in enumerate(groups):
            VB, IB, off, lo, hi = [], [], 0, np.full(3, 1e30), np.full(3, -1e30)
            for i in g:
                vo, io, h = L[i][3]
                A = np.ndarray((h[5], 11), "<f4", m, vo)
                VB.append(A); IB.append((np.ndarray(h[6] * 3, "<u2", m, io).astype(np.int64) + off).astype("<u2")); off += h[5]
                lo = np.minimum(lo, A[:, :3].min(0)); hi = np.maximum(hi, A[:, :3].max(0))
            assert off <= 65535
            c = ((lo + hi) / 2).astype(np.float32)
            r = max(float(np.sqrt(((A[:, :3].astype(float) - c) ** 2).sum(1).max())) for A in VB)
            lod = P.group_lod(H, g, c.astype(float), r)
            if lod > 0:                                       # (proof that nothing goes earlier than before: metres to spare)
                q = np.sqrt(((H[g][:, 11:14] - c) ** 2).sum(1)) + H[g, 10]
                spare = min(spare, float((np.float32(lod) - q).min()), float((np.float32(lod) + r - q - H[g, 14]).min()))
            h = L[g[0]][3][2]
            nm = ("DRAW_%s_%05d" % (mats[k[0]].upper(), n)).encode()
            o.write(struct.pack("<II", 2, len(nm)) + nm + struct.pack("<IB3B", 0, 1, h[2], 1, h[4]) + struct.pack("<I", off))
            for A in VB:
                o.write(A.tobytes())
            o.write(struct.pack("<I", sum(len(q) for q in IB)))
            for q in IB:
                o.write(q.tobytes())
            o.write(struct.pack("<Ii2f4fB", k[0], h[8], h[9], lod, *map(float, c), r * 1.0001, 1))
        o.seek(kc); o.write(struct.pack("<I", len(L) - len(gone) + len(groups)))
    # the check: the finished file read again
    f2 = open(tmp, "rb")
    m2 = mmap.mmap(f2.fileno(), 0, access=mmap.ACCESS_READ)
    mats2, kc2, head2, L2 = nodes(m2)
    assert mats2 == mats and m2[:kc2] == m[:kc] and head2 == head
    D1, ph1 = account(m, mats, L); D2, ph2 = account(m2, mats, L2)
    if spare < 0:
        sys.exit("STOP: %s: something would vanish %.2f m earlier than before" % (src, -spare))
    bad = [k for k in set(D1) | set(D2) if D1[k][1:] != D2[k][1:]]
    if bad or ph1 != ph2:
        sys.exit("STOP: %s: not the same after joining: materials %s, collision %s" % (src, bad[:8], ph1 == ph2))
    s1, s2 = np.sum([v[:3] for v in D1.values()], 0), np.sum([v[:3] for v in D2.values()], 0)
    rep = dict(file=os.path.basename(src), drawn=[int(s1[0]), int(s2[0])], vertices=[int(s1[1]), int(s2[1])], triangles=[int(s1[2]), int(s2[2])],
               collision_meshes=ph1[0], collision_only_now=len(mark), new_distance=n_far, mb=[round(len(m) / 2 ** 20), round(len(m2) / 2 ** 20)])
    m2.close(); f2.close()
    os.replace(tmp, out)
    print("%s: drawn meshes %d -> %d, the same %d triangles and %d vertices (checked one by one), %d collision meshes the same (%d not drawn "
          "any more), %d got a draw distance, %.0f -> %.0f MB, %.0f s" % (rep["file"], *rep["drawn"], s1[2], s1[1], ph1[0], len(mark), n_far, *rep["mb"], time.time() - t0), flush=True)
    return rep


if __name__ == "__main__":
    r = main(sys.argv[1], sys.argv[2])
    if len(sys.argv) > 3:
        with open(sys.argv[3], "a", encoding="utf-8") as g:
            g.write(json.dumps(r) + "\n")
