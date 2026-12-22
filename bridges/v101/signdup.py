"""signdup.py: read only. The loop's Mapillary signs in Veszprem: why board_spot leaves some out"""
import json, sys, collections, math, numpy as np
sys.path[:0] = ['.']
import detail_textures as DT
from pyproj import Transformer
tr = Transformer.from_crs(4326, 32633, always_xy=True)
R = json.load(open("cache_veszprem/route.json", encoding="utf-8"))
p = np.array(R.get("coordinates") or R["geometry"]["coordinates"] if isinstance(R, dict) else R, float)
x, y = tr.transform(p[:, 0], p[:, 1]); L = np.c_[np.array(x) - 689700, np.array(y) - 5220500]
s = np.r_[0, np.cumsum(np.hypot(*np.diff(L, axis=0).T))]; S = np.arange(0, s[-1], 2.0)
P = np.c_[np.interp(S, s, L[:, 0]), np.interp(S, s, L[:, 1])]; T = np.gradient(P, axis=0)
F = json.load(open("cache_veszprem/mly_loop_features.json", encoding="utf-8"))
F = F if isinstance(F, list) else F.get("features") or F.get("data") or list(F.values())[0]
print(len(F), str(F[0])[:200])
n = collections.Counter(); old = []; ex = collections.Counter()
for f in F:
    v, (lo, la) = f[1], f[2]
    if not str(v).startswith(("regulatory", "warning", "information", "complementary")): continue
    k = DT.mly_sign_key(v)
    if not k: continue
    a, b = tr.transform(lo, la); q = np.array([a - 689700, b - 5220500])
    i = int(np.argmin(np.hypot(*(P - q).T))); d = np.hypot(*(P[i] - q))
    if d > 25: continue
    sd = 1 if T[i][0] * (q - P[i])[1] - T[i][1] * (q - P[i])[0] > 0 else -1
    w = DT.mly_sign_size(k)[0]; c = S[i]; chev = k.startswith("chev"); n["all"] += 1
    if not chev and any(o[2] == k and o[1] == sd and abs(o[0] - c) < 25 for o in old):
        n["same sign within 25 m"] += 1; ex[k] += 1; continue
    for m in (0, -3, 3, -6, 6, -9, 9, -12, 12, -16, 16, -20, 20, -24, 24):
        if all(o[1] != sd or abs(o[0] - c - m) >= (3.0 if chev and o[4] else 3.0 + 2.0 * max(o[3], w, 1.0)) for o in old):
            old.append((c + m, sd, k, w, chev)); n["placed"] += 1; n["moved"] += m != 0; break
    else: n["no room"] += 1
print(n); print(ex.most_common(12))
