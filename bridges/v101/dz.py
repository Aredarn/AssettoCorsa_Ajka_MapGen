"""dz.py <kn5> <base> [s0 s1]: read only. Road surface height each 10 m on both carriageways of the dual road against dual.json"""
import sys, numpy as np
sys.path[:0] = ['.', 'bridges']
import kn5r, dual
c = dual.corridors()[0]; L = c["L"]; base = float(sys.argv[2]); s0, s1 = float(sys.argv[3]), float(sys.argv[4])
S = np.arange(s0, s1, 8.0)
P = np.c_[np.interp(S, L, c["P"][:, 0]), np.interp(S, L, c["P"][:, 1])]; N = np.c_[np.interp(S, L, c["n"][:, 0]), np.interp(S, L, c["n"][:, 1])]
sep = np.interp(S, L, c["sep"]); Z = np.interp(S, L, c["z"]) - base
W = []
for nm, mt, fl, A, I, lod, rend, bs in kn5r.meshes(sys.argv[1]):
    if not rend or mt not in ("det_street", "road_asphalt", "det_asphalt", "det_streetm", "det_streetr") or np.abs(P - (bs[0], -bs[2])).max(1).min() > bs[3] + 40: continue
    W.append(kn5r.xyz(A))
W = np.vstack(W)
def at(p):
    d = np.hypot(W[:, 0] - p[0], W[:, 1] - p[1]); k = d < 4.0
    return "%7.2f..%7.2f" % (W[k, 2].min(), W[k, 2].max()) if k.any() else "      -        "
print("   s      x       y     dual z  +side              -side")
for k in range(len(S)):
    print("%6.0f %7.0f %6.0f %7.2f  %s  %s" % (S[k], P[k, 0], P[k, 1], Z[k], at(P[k] + N[k] * sep[k] / 2), at(P[k] - N[k] * sep[k] / 2)))
