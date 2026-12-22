"""cones2.py <kn5>: read only. Which ground meshes / triangles make the cones under BK's deck"""
import sys, re, numpy as np
sys.path[:0] = ['.', 'bridges']
import kn5r
c = np.array([32880.0, -110.0]); t = np.array([-0.27, 0.963]); t /= np.hypot(*t); n = np.array([-t[1], t[0]])
for nm, mt, fl, A, I, lod, rend, bs in kn5r.meshes(sys.argv[1]):
    if "GRASS" not in nm.upper() or np.hypot(bs[0] - c[0], -bs[2] - c[1]) > bs[3] + 60:
        continue
    V = kn5r.xyz(A); d = V[:, :2] - c; a, o = d @ t, d @ n
    m = (np.abs(a) < 33) & (np.abs(o) < 14) & (V[:, 2] > 118)
    if not m.any(): continue
    F = np.asarray(I).reshape(-1, 3); top = m & (V[:, 2] > 121.5)
    print(nm, mt, "drawn", rend, "high", m.sum(), "top", top.sum())
    f = F[top[F].any(1)]
    for tr in f[:14]:
        print("   ", " | ".join("%.1f %.1f %.2f" % (a[k], o[k], V[k, 2]) for k in tr))
