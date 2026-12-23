p='bridges/v103/terrlod.py'; s=open(p,encoding='utf8').read()
def rep(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a[:60]); s=s.replace(a,b)
rep("""    u, cl = np.unique(ck, return_inverse=True)
    n = np.bincount(cl)""","""    u, cl = np.unique(ck, return_inverse=True); del ck, base, k, j, nearroad, land
    n = np.bincount(cl)""")
rep("""    on = edge_pos[pos]
""","""    on = edge_pos[pos]; del E, ek, eu, ec, q, edge_pos, pos          # (Ajka: 2 GB)
""")
a=s.index("    ar = np.linalg.norm(np.cross("); b=s.index("    np.savez(part,")
s=s[:a]+"""    del rows, order, good, C, ctri, co, ct, gt
    un, iv = np.unique(M, return_inverse=True); rg = np.random.default_rng(5); KU, WS = [], []
    for q0 in range(0, len(F), 1000000):                           # a million triangles at a time (all at once ran out of memory for Ajka)
        f_ = F[q0:q0 + 1000000]; iv_ = iv[q0:q0 + 1000000]
        ar = np.linalg.norm(np.cross(P[f_[:, 1]] - P[f_[:, 0]], P[f_[:, 2]] - P[f_[:, 0]]), axis=1) / 2
        num = np.clip((ar / 60.0).astype(int) + 1, 1, 400); ti = np.repeat(np.arange(len(f_)), num)
        a1, a2 = rg.random(len(ti)), rg.random(len(ti)); fl = a1 + a2 > 1; a1[fl], a2[fl] = 1 - a1[fl], 1 - a2[fl]
        x = X[f_[ti, 0]] + (X[f_[ti, 1]] - X[f_[ti, 0]]) * a1[:, None] + (X[f_[ti, 2]] - X[f_[ti, 0]]) * a2[:, None]
        px = np.floor((x - (PX0, PZ0)) / PXM).astype(np.int64)
        assert (px >= 0).all() and (px < PN).all(), "the picture is too small for the map: %s %s" % (x.min(0), x.max(0))
        k1, i1 = np.unique((px[:, 1] * PN + px[:, 0]) * len(un) + iv_[ti], return_inverse=True); KU.append(k1); WS.append(np.bincount(i1, (ar / num)[ti]))
    ku, ki = np.unique(np.concatenate(KU), return_inverse=True); wsum = np.bincount(ki, np.concatenate(WS)); del KU, WS, P, X, F, ti, x, px, a1, a2, fl
"""+s[b:]
open(p,'w',encoding='utf8',newline='\n').write(s)
