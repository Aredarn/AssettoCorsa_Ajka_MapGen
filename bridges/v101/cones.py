"""cones.py <kn5>: read only. Ground vertices round BK's deck that stand high, with offset along / across the deck axis"""
import sys, re, numpy as np
sys.path[:0] = ['.', 'bridges']
import kn5r
c = np.array([32880.0, -110.0]); t = np.array([-0.27, 0.963]); t /= np.hypot(*t); n = np.array([-t[1], t[0]])
S = []
for nm, mt, fl, A, I, lod, rend, bs in kn5r.meshes(sys.argv[1]):
    if "GRASS" not in nm.upper() or not rend or np.hypot(bs[0] - c[0], -bs[2] - c[1]) > bs[3] + 60:
        continue
    V = kn5r.xyz(A); d = V[:, :2] - c
    a, o = d @ t, d @ n
    m = (np.abs(a) < 45) & (np.abs(o) < 30)
    S.append(np.c_[a[m], o[m], V[m, 2]])
S = np.unique(np.round(np.vstack(S), 2), axis=0)
print(len(S), "verts; high (>118):", (S[:, 2] > 118).sum())
h = S[S[:, 2] > 118]
print("offsets of high ones:", np.unique(np.round(np.abs(h[:, 1]), 0), return_counts=True))
print("offsets of low ones :", np.unique(np.round(np.abs(S[S[:, 2] <= 118][:, 1]), 0), return_counts=True))
for r in h[np.argsort(h[:, 0])]:
    print("  along %6.1f across %6.1f z %.2f" % tuple(r))
