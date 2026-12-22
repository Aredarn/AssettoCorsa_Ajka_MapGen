s = open("bridges/v101/jers.py", encoding="utf-8").read()
s = s.replace("from scipy.spatial import cKDTree\n", "").replace("; T = cKDTree(C)", "")
s = s.replace('V = kn5r.xyz(A); d, i = T.query(V[:, :2], distance_upper_bound=0.12)\n        ok = np.isfinite(d); hit[i[ok]] = True',
 '''V = kn5r.xyz(A)[:, :2]
        for q0 in range(0, len(V), 400):
            v = V[q0:q0 + 400]
            near = np.nonzero(((C > v.min(0) - 1) & (C < v.max(0) + 1)).all(1))[0]
            if len(near):
                d = np.hypot(v[:, None, 0] - C[near, 0][None], v[:, None, 1] - C[near, 1][None]); i = d.argmin(1)
                hit[near[i[d.min(1) < 0.15]]] = True''')
open("bridges/v101/jers.py", "w", encoding="utf-8").write(s)
