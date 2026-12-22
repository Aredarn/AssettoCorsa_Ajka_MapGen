"""matstat.py <kn5> [top]: geometry per material (v101 point 9, read only): meshes, vertices, triangles, MB, and how many
vertices are the same vertex again (same position, normal, uv, tangent within 1 mm / 0.001): what welding would save.
Also the drawn triangles that lie wholly under the ground of the terrain meshes (none of that is checked here: see under)."""
import collections
import sys

import numpy as np

sys.path[:0] = ['.', 'bridges']
import kn5r  # noqa: E402

f = sys.argv[1]
top = int(sys.argv[2]) if len(sys.argv) > 2 else 40
S = collections.defaultdict(lambda: np.zeros(5))     # mat -> meshes, nv, ntri, nv welded, not drawn meshes
for nm, mt, fl, A, I, lod, rend, bs in kn5r.meshes(f):
    if not len(A):
        continue
    q = np.round(np.asarray(A, np.float32) * np.array([1000, 1000, 1000, 1000, 1000, 1000, 10000, 10000, 1000, 1000, 1000],
                                                      np.float32)).astype(np.int64)
    nw = len(np.unique(q, axis=0))
    key = mt + ("" if rend else " (not drawn)")
    s = S[key]
    s += (1, len(A), len(I), nw, 0 if rend else 1)
MB = 44 / 2 ** 20
tot = np.sum(list(S.values()), axis=0)
print("all: meshes %d, vertices %.1f M (%.0f MB), triangles %.1f M (%.0f MB index), welded vertices %.1f M (%.0f MB, -%.0f MB)" % (
    tot[0], tot[1] / 1e6, tot[1] * MB, tot[2] / 1e6, tot[2] * 6 / 2 ** 20, tot[3] / 1e6, tot[3] * MB, (tot[1] - tot[3]) * MB))
print("%-34s %7s %10s %10s %6s %9s %9s" % ("material", "meshes", "vertices", "tris", "v/tri", "MB", "weld -MB"))
for k, s in sorted(S.items(), key=lambda kv: -kv[1][1])[:top]:
    print("%-34s %7d %10d %10d %6.2f %9.1f %9.1f" % (k[:34], s[0], s[1], s[2], s[1] / max(s[2], 1), s[1] * MB + s[2] * 6 / 2 ** 20, (s[1] - s[3]) * MB))
