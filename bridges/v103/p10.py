f="bridges/v103/terrlod.py"; s=open(f,encoding="utf-8").read()
def rep(a,b):
    global s; assert s.count(a)==1,(s.count(a),a[:80]); s=s.replace(a,b)
rep('''gaps''' if False else '''both carry''' if False else '''Both carry the same bounding sphere''','''(A piece that is a collision mesh too stays
one mesh, with that draw distance, and gets a far twin: nothing is stored twice.) Both carry the same bounding sphere''')
rep('''The far one reaches 40 m over the cell's edge and lies 0.6 m lower''','''The far one reaches one point's distance over the edge and lies 0.6 m lower''')
rep('''CELL, NEAR, OVER, LOW = 1200.0, 2000.0, 40.0, 0.6''','''CELL, NEAR, LOW = 1200.0, 2000.0, 0.6''')
# table: which triangles belong to which own mesh
rep('''    VA, FA, MA, LY, CA, off = [], [], [], [], [], 0
    for i in take:
''','''    VA, FA, MA, LY, CA, off = [], [], [], [], [], 0
    OW = []
    for i in take:
        OW.append(np.full(L[i][3][2][6], i if L[i][2][:1].isdigit() else -1))
''')
rep('''    # triangles
    cen = X[F].mean(1)''','''    OW = np.concatenate(OW)
    # triangles
    cen = X[F].mean(1)''')
rep('''    order = np.argsort(ckey, kind="stable"); cu, cs = np.unique(ckey[order], return_index=True); ce = np.r_[cs[1:], len(order)]
    rows = {int(k): order[a:b] for k, a, b in zip(cu, cs, ce)}
''','''    ckey = np.where(OW >= 0, -1 - OW, ckey)                       # (below zero: a piece of its own)
    order = np.argsort(ckey, kind="stable"); cu, cs = np.unique(ckey[order], return_index=True); ce = np.r_[cs[1:], len(order)]
    rows = {int(k): order[a:b] for k, a, b in zip(cu, cs, ce)}
    # cluster -> the good triangles on it (for the rim)
    gt = np.nonzero(good)[0]
    ct = C[gt].ravel(); co = np.argsort(ct, kind="stable"); ctri = np.repeat(gt, 3)[co]; cstart = np.searchsorted(ct[co], np.arange(len(u) + 1))
''')
rep('''            if i in gone:
                upto(s)
                if nm[:1].isdigit():                    # its collision stays, only not drawn any more
                    o.write(m[s:e - 1]); o.write(b"\\x00")
                a = e
''','''            if i in gone and nm[:1].isdigit():          # stays, with a draw distance
                upto(e - 21); o.write(struct.pack("<f", NEAR + d[2][14])); a = e - 17
            elif i in gone:
                upto(s); a = e
''')
a=s.index("        for k, ix in rows.items():"); b=s.index("            if not len(t):\n                continue\n")
s=s[:a]+'''        for k, ix in rows.items():
            if k < 0:                                       # the far twin has this mesh's own sphere
                h = L[-1 - k][3][2]
                c, r = np.array(h[11:14], np.float32), float(h[14]); lod = float(np.float32(NEAR + r)); t_near += len(ix)
            else:
                Q = P[np.unique(F[ix])]
                lo, hi = Q.min(0), Q.max(0)
                c = ((lo + hi) / 2).astype(np.float32); r = float(np.linalg.norm((hi - lo) / 2)) * 1.0001 + 0.5
                lod = float(np.float32(NEAR + r))
                for mt in np.unique(M[ix]):
                    t = ix[M[ix] == mt]
                    for A, G in pieces(V, F[t]):
                        write_mesh(o, "TLN_%05d" % n_near, int(CS[t[0]]), int(mt), int(LY[t[0]]), 0.0, lod, c, r, A, G); n_near += 1; t_near += len(G)
            # far: these triangles and every one that shares a point with them
            g_ = ix[good[ix]]
            if not len(g_):
                continue
            q = np.unique(C[g_]); t = np.unique(np.concatenate([ctri[cstart[w]:cstart[w + 1]] for w in q]))
'''+s[b:]
rep('''r = float(np.linalg.norm((hi - lo) / 2)) * 1.0001 + 0.5
                lod''','''r = float(np.linalg.norm((hi - lo) / 2)) * 1.0001 + 0.5
                lod''')
rep("len(L) - len(take) + kept + n_near + n_far","len(L) - (len(take) - kept) + n_near + n_far")
rep('''    s1 = sum(D.tri_sum(m, L[i][3]) for i in take) & (2 ** 64 - 1)''','''    s1 = sum(D.tri_sum(m, L[i][3]) for i in take if not L[i][2][:1].isdigit()) & (2 ** 64 - 1)''')
open(f,"w",encoding="utf-8").write(s); compile(s,f,"exec"); print("ok")
