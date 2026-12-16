"""papa_dtm.py - the Lechner LiDAR DTM (25 m, EOV) along cache_papa/route.json: cover, height range, grades, and how far
a smoothed road would leave it. -> cache_papa/dtm_profile.json (s_m, z) = the reference for the check after the build."""
import json, os
import numpy as np
from PIL import Image
from pyproj import Transformer
HERE = os.path.dirname(os.path.abspath(__file__))
Image.MAX_IMAGE_PIXELS = None
D = os.path.join(HERE, "cache_ajka", "lechner", "Veszprem_DTM_25m_opendata_V1")
Z = np.array(Image.open(D + ".tif"), float)
a, _, _, e, x0, y0 = [float(v) for v in open(D + ".tfw").read().split()]
R = np.array(json.load(open(os.path.join(HERE, "cache_papa", "route.json"))))
P = np.c_[Transformer.from_crs(4326, 32633, always_xy=True).transform(R[:, 0], R[:, 1])]
s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
q = np.arange(0, s[-1], 10.0)
Q = np.c_[np.interp(q, s, P[:, 0]), np.interp(q, s, P[:, 1])]
X, Y = Transformer.from_crs(32633, 23700, always_xy=True).transform(Q[:, 0], Q[:, 1])
c, r = (np.asarray(X) - x0) / a, (np.asarray(Y) - y0) / e
c0, r0 = np.floor(c).astype(int), np.floor(r).astype(int); u, v = c - c0, r - r0
N = [Z[r0, c0], Z[r0, c0 + 1], Z[r0 + 1, c0], Z[r0 + 1, c0 + 1]]
z = (N[0] * (1 - u) + N[1] * u) * (1 - v) + (N[2] * (1 - u) + N[3] * u) * v
print("no-data samples:", int((np.min(N, 0) <= 0).sum()), "of", len(q), "| z %.0f-%.0f m" % (z.min(), z.max()))
k = np.exp(-0.5 * (np.arange(-30, 31) / 8.0) ** 2); k /= k.sum()
zs = np.convolve(np.pad(z, 30, mode="edge"), k, "valid")
g = 100 * np.gradient(np.convolve(np.pad(z, 5, mode="edge"), np.ones(11) / 11, "valid"), 10.0)
new = (q > 1860) & (q < 52000)
print("new part: |grade| p95 %.1f %%, max %.1f %% at km %.2f" % (np.percentile(abs(g[new]), 95), abs(g[new]).max(), q[new][abs(g[new]).argmax()] / 1000))
d = np.where(new, z - zs, 0); print("DTM minus itself smoothed (sigma 80 m): RMS %.2f m; largest:" % np.sqrt((d[new] ** 2).mean()))
used = np.zeros(len(q), bool)
for i in np.argsort(-abs(d)):
    if not used[max(0, i - 30):i + 30].any():
        used[i] = True; print("   km %.2f %+.1f m  %.5f,%.5f" % ((q[i] / 1000, d[i]) + Transformer.from_crs(32633, 4326, always_xy=True).transform(*Q[i])[::-1]))
    if used.sum() >= 10: break
json.dump(dict(s_m=q.tolist(), z=np.round(z, 2).tolist()), open(os.path.join(HERE, "cache_papa", "dtm_profile.json"), "w"))
