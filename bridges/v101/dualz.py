"""dualz.py <kn5> x,y ...: read only. dual.json axis height (absolute) near each point and its arc s, the axis point,
the carriageway points (axis +- sep/2); then zat-like kn5 heights there -> the build's base offset."""
import json, sys
import numpy as np
sys.path[:0] = ['.', 'bridges']
import kn5r
c = json.load(open("cache_shared/dual.json"))[0]
P, z, sep = np.array(c["P"]), np.array(c["z"]), np.array(c["sep"])
L = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]; N = np.c_[-T[:, 1], T[:, 0]]
Q = []
for a in sys.argv[2:]:
    q = np.array([float(v) for v in a.split(",")])
    i = int(np.argmin(np.hypot(*(P - q).T)))
    Q.append((a, i))
    print(a, "axis s %.1f z %.2f sep %.1f axis %s" % (L[i], z[i], sep[i], P[i].round(1)), "sides", (P[i] + N[i] * sep[i] / 2).round(1), (P[i] - N[i] * sep[i] / 2).round(1))
pts = [P[i] + N[i] * sep[i] / 2 for _, i in Q] + [P[i] - N[i] * sep[i] / 2 for _, i in Q]
acc = [[] for _ in pts]
for nm, mt, fl, A, I, lod, rend, bs in kn5r.meshes(sys.argv[1]):
    if not rend or mt not in ("det_street", "det_street_old", "road_asphalt", "road_asphalt_b"):
        continue
    c_ = np.array([bs[0], -bs[2]])
    for k, p in enumerate(pts):
        if np.hypot(*(c_ - p)) > bs[3] + 3:
            continue
        V = kn5r.xyz(A); m = np.hypot(V[:, 0] - p[0], V[:, 1] - p[1]) < 2.0
        if m.any():
            acc[k].append(float(np.median(V[m, 2])))
for k, p in enumerate(pts):
    i = Q[k % len(Q)][1]
    print("  side", p.round(1), "kn5 z", [round(v, 2) for v in acc[k]], "dual z %.2f -> base %s" % (z[i], [round(z[i] - v, 2) for v in acc[k]]))
