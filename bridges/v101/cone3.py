"""cone3.py <kn5> x0,y0 x1,y1 half: read only. Ground vertices along a line: along, across, height"""
import sys, numpy as np
sys.path[:0] = ['.', 'bridges']
import kn5r
a = np.array([float(v) for v in sys.argv[2].split(",")]); b = np.array([float(v) for v in sys.argv[3].split(",")]); H = float(sys.argv[4])
t = (b - a) / np.hypot(*(b - a)); n = np.array([-t[1], t[0]]); L = np.hypot(*(b - a)); S = []
for nm, mt, fl, A, I, lod, rend, bs in kn5r.meshes(sys.argv[1]):
    if "GRASS" not in nm.upper() or not rend or np.hypot(bs[0] - a[0], -bs[2] - a[1]) > bs[3] + 150: continue
    V = kn5r.xyz(A); d = V[:, :2] - a; m = (d @ t > -5) & (d @ t < L + 5) & (np.abs(d @ n) < H)
    S.append(np.c_[d[m] @ t, d[m] @ n, V[m, 2], V[m, 0], V[m, 1]])
S = np.unique(np.round(np.vstack(S), 2), axis=0)
for r in S: print("  along %6.1f across %6.1f z %.2f  (%.1f, %.1f)" % tuple(r))
