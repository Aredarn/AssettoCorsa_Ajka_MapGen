"""dupgeo2.py <kn5>: read only. The same triangle (centre within 5 cm, same facing within ~0.1, same material) twice in
one kn5, per material: true copies (a two-sided face's back has the other facing and is not counted)."""
import collections
import sys
import zlib

import numpy as np

sys.path[:0] = ['.', 'bridges']
import kn5r  # noqa: E402

K, M, NM = [], [], []
names = {}
for nm, mt, fl, A, I, lod, rend, bs in kn5r.meshes(sys.argv[1]):
    if not rend or not len(I):
        continue
    P = np.asarray(A[:, :3], np.float64)
    T = P[np.asarray(I, np.int64)]
    c = T.mean(1)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    qn = np.round(n * 4).astype(np.int64) + 4                   # 0..8 each
    q = np.round(c / 0.05).astype(np.int64)
    mi = names.setdefault(mt, len(names))
    k = (((q[:, 0] + (1 << 20)) << 37) | ((q[:, 2] + (1 << 20)) << 16) | (q[:, 1] + (1 << 15))) * 1 
    k = k * 729 + qn[:, 0] * 81 + qn[:, 1] * 9 + qn[:, 2]
    K.append(k.astype(np.uint64)); M.append(np.full(len(k), mi, np.int32)); NM.append(np.full(len(k), len(NM), np.int32))
k = np.concatenate(K); m = np.concatenate(M)
key = np.stack([k, m.astype(np.uint64)], 1)
o = np.lexsort((key[:, 1], key[:, 0])); ks = key[o]
dup = np.r_[False, (ks[1:] == ks[:-1]).all(1)]
inv = {v: k_ for k_, v in names.items()}
c = collections.Counter(inv[int(x)] for x in ks[dup, 1])
print("triangles %d, true copies %d" % (len(k), int(dup.sum())))
for mt, n in c.most_common(25):
    print("  %-26s %8d" % (mt, n))
