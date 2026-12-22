"""zat.py <kn5> x,y[,r] ...: read only. Drawn road / street surface heights near points: per mesh name pattern and material."""
import collections, re, sys
import numpy as np
sys.path[:0] = ['.', 'bridges']
import kn5r
Q = [tuple(float(v) for v in a.split(",")) for a in sys.argv[2:]]
out = collections.defaultdict(list)
for nm, mt, fl, A, I, lod, rend, bs in kn5r.meshes(sys.argv[1]):
    c = np.array([bs[0], -bs[2]])
    for k, q in enumerate(Q):
        r = q[2] if len(q) > 2 else 4.0
        if np.hypot(*(c - q[:2])) > bs[3] + r:
            continue
        V = kn5r.xyz(A); m = np.hypot(V[:, 0] - q[0], V[:, 1] - q[1]) < r
        if m.any():
            out[k].append((re.sub(r"\d+", "#", nm), mt, rend, float(np.median(V[m, 2])), float(V[m, 2].min()), float(V[m, 2].max()), int(m.sum())))
for k, q in enumerate(Q):
    print("==", q)
    for r in sorted(out[k], key=lambda r: r[3]):
        print("   %-22s %-20s drawn %d  z med %.2f  (%.2f..%.2f) n %d" % r)
