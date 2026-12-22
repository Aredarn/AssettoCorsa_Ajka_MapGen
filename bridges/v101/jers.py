"""jers.py <kn5>...: read only. Concrete barrier (det_concrete within 0.33 m of a dual corridor's axis): stretches"""
import sys, re, numpy as np
sys.path[:0] = ['.', 'bridges']
import kn5r, dual as D
c = D.corridors()[0]; s = np.arange(0.0, c["L"][-1], 0.25); C = D._pos(c, s, np.zeros(len(s)))
sep = np.interp(s, c["L"], c["sep"]) - D.W
for f in sys.argv[1:]:
    hit = np.zeros(len(s), bool)
    for nm, mt, fl, A, I, lod, rend, bs in kn5r.meshes(f):
        if "concrete" not in mt or not rend: continue
        V = kn5r.xyz(A)[:, :2]
        for q0 in range(0, len(V), 400):
            v = V[q0:q0 + 400]
            near = np.nonzero(((C > v.min(0) - 1) & (C < v.max(0) + 1)).all(1))[0]
            if len(near):
                d = np.hypot(v[:, None, 0] - C[near, 0][None], v[:, None, 1] - C[near, 1][None]); i = d.argmin(1)
                hit[near[i[d.min(1) < 0.15]]] = True
    q = np.nonzero(hit)[0]
    if not len(q): print(f, "none"); continue
    br = np.nonzero(np.diff(q) > 40)[0]
    for a, b in zip(np.r_[0, br + 1], np.r_[br, len(q) - 1]):
        print(f.split("/")[1:3], "s %.0f-%.0f (%.0f,%.0f)->(%.0f,%.0f) gap %.1f -> %.1f" % (s[q[a]], s[q[b]], *C[q[a]], *C[q[b]], sep[q[a]], sep[q[b]]))
