"""dupgeo.py <kn5> [<kn5> ...]: read only (v101 point 9). Drawn triangles that are there twice: the same triangle (centre
within 5 cm, same material) in two meshes of one kn5, or in two different kn5s (regions built over each other)."""
import collections
import itertools
import os
import sys
import zlib

import numpy as np

sys.path[:0] = ['.', 'bridges']
import kn5r  # noqa: E402


def keys(f):
    out, mats = [], collections.Counter()
    for nm, mt, fl, A, I, lod, rend, bs in kn5r.meshes(f):
        if not rend or not len(I):
            continue
        P = np.asarray(A[:, :3], np.float64)
        c = P[np.asarray(I, np.int64)].mean(1)
        q = np.round(c / 0.05).astype(np.int64)
        m = zlib.crc32(mt.encode()) % 31
        k = (((q[:, 0] + (1 << 21)) << 38) | ((q[:, 2] + (1 << 21)) << 17) | (q[:, 1] + (1 << 16))) << 5 | m
        out.append(k.astype(np.uint64))
        mats[mt] += len(I)
    k = np.concatenate(out)
    u, cnt = np.unique(k, return_counts=True)
    return u, int(len(k) - len(u)), len(k)


R = {}
for f in sys.argv[1:]:
    u, dup, n = keys(f)
    R[os.path.basename(f)] = u
    print("%-34s triangles %.2f M, the same triangle twice in one file: %d (%.1f %%)" % (os.path.basename(f), n / 1e6, dup, 100 * dup / max(n, 1)), flush=True)
for a, b in itertools.combinations(R, 2):
    c = len(np.intersect1d(R[a], R[b], assume_unique=True))
    if c:
        print("%-34s & %-34s same triangles: %d (~%.0f MB)" % (a, b, c, c * (3 * 44 * 0.6 + 6) / 2 ** 20))
print("done")
