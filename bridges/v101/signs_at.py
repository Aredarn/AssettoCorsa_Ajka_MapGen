"""signs_at.py <kn5> x,y r: read only. Sign meshes near a point: centre, size and facing of each connected plate, by material"""
import sys, numpy as np
sys.path[:0] = ['.', 'bridges']
import kn5r
q = np.array([float(v) for v in sys.argv[2].split(",")]); R = float(sys.argv[3])
for nm, mt, fl, A, I, lod, rend, bs in kn5r.meshes(sys.argv[1]):
    if not rend or not ("sign" in mt or "_sg" in mt or "dir" in mt or "chev" in mt): continue
    if np.hypot(bs[0] - q[0], -bs[2] - q[1]) > bs[3] + R: continue
    V = kn5r.xyz(A); F = np.asarray(I).reshape(-1, 3)
    k = np.hypot(*(V[F].mean(1)[:, :2] - q).T) < R
    F = F[k]
    if not len(F): continue
    par = {}
    key = [tuple(np.round(v, 2)) for v in V]
    def f(a):
        while par.setdefault(a, a) != a: a = par[a]
        return a
    for t in F:
        a = f(key[t[0]]); 
        for j in (1, 2): par[f(key[t[j]])] = a
    G = {}
    for t in F: G.setdefault(f(key[t[0]]), []).extend(t)
    for g in G.values():
        P = V[np.unique(g)]; print("%-26s centre %8.1f %7.1f z %.1f  size %.1f x %.1f x %.1f" % (mt, *P.mean(0), *(np.ptp(P, 0))))
