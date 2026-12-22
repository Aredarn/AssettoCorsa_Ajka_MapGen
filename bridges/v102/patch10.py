import ast,re
f="roadnet.py"; s=open(f,encoding="utf-8").read()
a='''        ok &= (cnt_[inv_] >= 2).any(0)
    Fw = Fw[ok]
'''
b='''        ok &= (cnt_[inv_] >= 2).any(0)
    if TC.T.get("main_roads") and ok.any():                  # v102: no scraps of pavement on the islands and corners of a junction
        small = _patch_area(Fw[ok], Vw) < 16.0
        B.notes["pavement_scraps_left_out"] = B.notes.get("pavement_scraps_left_out", 0) + int(small.sum())
        ok[np.nonzero(ok)[0][small]] = False
    Fw = Fw[ok]
'''
assert s.count(a)==1; s=s.replace(a,b)
c='def _footpath_band(B, S, net, key, main, mat, tile):\n'; assert s.count(c)==1
s=s.replace(c,'''def _patch_area(F, V):
    """per triangle: the area of the connected patch it belongs to"""
    F = np.asarray(F, np.int64)
    lab = np.arange(len(V))
    while True:
        r = lab[F]
        m = r.min(1)
        l2 = lab.copy()
        np.minimum.at(l2, r.ravel(), np.repeat(m, 3))         # (hook the roots, then jump to them: a few rounds, however long a patch is)
        while (l2[l2] != l2).any():
            l2 = l2[l2]
        if (l2 == lab).all():
            break
        lab = l2
    a, b = V[F[:, 1], :2] - V[F[:, 0], :2], V[F[:, 2], :2] - V[F[:, 0], :2]
    ar = np.bincount(lab[F[:, 0]], np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) / 2, len(V))
    return ar[lab[F[:, 0]]]


'''+c)
if "import trackcfg as TC" not in s: s=s.replace("import numpy as np\n","import numpy as np\n\nimport trackcfg as TC\n",1)
ast.parse(s); open(f,"w",encoding="utf-8",newline="\n").write(s); print("ok")
