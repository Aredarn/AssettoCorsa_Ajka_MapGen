"""papa_check.py - the built road along the whole Devecser - Noszlop - Papa - Farkasgyepu - Varoslod ring, measured on the
kn5s: road height minus LiDAR (cache_papa/dtm_profile.json), steps and grades between 10 m samples, and the height of
two regions where both have the road (the seams).
python papa_check.py out.json <kn5 ...>      (the regions in build order)"""
import json, os, re, sys
import numpy as np
from pyproj import Transformer
import seam_fit as SF
HERE = os.path.dirname(os.path.abspath(__file__)); B = 145.0
R = np.array(json.load(open(os.path.join(HERE, "cache_papa", "route.json")))); D = json.load(open(os.path.join(HERE, "cache_papa", "dtm_profile.json")))
P = np.c_[Transformer.from_crs(4326, 32633, always_xy=True).transform(R[:, 0], R[:, 1])] - (689700.0, 5220500.0)
s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; q = np.array(D["s_m"]); zd = np.array(D["z"])
Q = np.c_[np.interp(q, s, P[:, 0]), np.interp(q, s, P[:, 1])]
back = Transformer.from_crs(32633, 4326, always_xy=True)
def where(i): lo, la = back.transform(Q[i, 0] + 689700.0, Q[i, 1] + 5220500.0); return "km %6.2f  %.5f,%.5f" % (q[i] / 1000, la, lo)
Z = []
for F in sys.argv[2:]:
    V = []
    for nm, mt, get, _ in SF.kn5_meshes(F):
        m = re.match(r"^\d*([A-Za-z]+)", nm)
        if m and m[1].upper() == "ROAD" and mt != "tree_collision":
            v = np.asarray(get()[0], float); V.append(v[(v[:, 0] > P[:, 0].min() - 50) & (v[:, 0] < P[:, 0].max() + 50) & (v[:, 1] > P[:, 1].min() - 50) & (v[:, 1] < P[:, 1].max() + 50)])
    V = np.concatenate(V); g = {}
    for i, k in enumerate(map(tuple, np.floor(V[:, :2] / 10).astype(int))): g.setdefault(k, []).append(i)
    z = np.full(len(q), np.nan)
    for i, (x, y) in enumerate(Q):
        a, b = int(np.floor(x / 10)), int(np.floor(y / 10)); n = [j for u in (-1, 0, 1) for w in (-1, 0, 1) for j in g.get((a + u, b + w), ())]
        if n:
            W = V[n]; d = np.hypot(W[:, 0] - x, W[:, 1] - y); k = d < max(6.0, d.min() + 1.0)
            if d.min() < 8.0: z[i] = np.average(W[k, 2], weights=1 / (d[k] + .3) ** 2) + B
    Z.append(z); print("%-34s road under %.1f %% of the route (%d samples)" % (os.path.basename(F), 100 * np.isfinite(z).mean(), np.isfinite(z).sum()))
Z = np.array(Z); first = np.where(np.isfinite(Z).any(0), np.isfinite(Z).argmax(0), -1); z = np.where(first >= 0, Z[np.maximum(first, 0), np.arange(len(q))], np.nan)
miss = np.flatnonzero(first < 0); print("no road at %d samples" % len(miss), [where(i) for i in miss[:: max(1, len(miss) // 8)]][:8])
d = z - zd; ok = np.isfinite(d)
for nm, k in [("whole route", ok)] + [(os.path.basename(F), ok & (first == i)) for i, F in enumerate(sys.argv[2:])]:
    if k.any(): a = abs(d[k]); print("%-34s road - DTM: bias %+.2f  median %.2f  90 %% %.2f  99 %% %.2f  max %.2f m | within 1 m %.1f %%" % (nm, np.median(d[k]), np.median(a), np.quantile(a, .9), np.quantile(a, .99), a.max(), 100 * (a < 1).mean()))
def top(v, n=12, gap=30):
    used = np.zeros(len(v), bool)
    for i in np.argsort(-np.nan_to_num(abs(v))):
        if not used[max(0, i - gap):i + gap].any(): used[i] = True; print("    %s  %+.2f" % (where(i), v[i]))
        if used.sum() >= n: break
print("largest road - DTM:"); top(d)
g = np.r_[np.diff(z), np.nan] * 10.0; print("steepest (%, over 10 m):"); top(g, 6)
for i in range(len(Z)):
    for j in range(i + 1, len(Z)):
        k = np.isfinite(Z[i]) & np.isfinite(Z[j])
        if k.any(): e = (Z[j] - Z[i])[k]; print("both %d and %d have the road at %d samples (km %.2f-%.2f): height difference median %+.3f, max %.3f m" % (i, j, k.sum(), q[k].min() / 1000, q[k].max() / 1000, np.median(e), abs(e).max()))
for i in np.flatnonzero((first[1:] != first[:-1]) & (first[1:] >= 0) & (first[:-1] >= 0)): print("seam %s: %d -> %d, z %.2f -> %.2f, 10 m before %+.2f, after %+.2f m" % (where(i), first[i], first[i + 1], z[i], z[i + 1], z[i] - z[i - 1], z[i + 2] - z[i + 1]))
json.dump(dict(s_m=q.tolist(), z=[None if np.isnan(v) else round(float(v), 3) for v in z], region=first.tolist()), open(sys.argv[1], "w"))
