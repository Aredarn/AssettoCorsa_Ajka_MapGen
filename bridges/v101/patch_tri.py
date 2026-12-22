import ast
s=open("bridges/v101/onroad.py",encoding="utf-8").read()
def r(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a[:80]); s=s.replace(a,b)
r('''out, files = av[0], av[1:]''','''TRI = None                                          # --tri file.npz: the offending triangles themselves (mesh number, triangle, 1 = a metre in, lowest dz), for offroad.py
if "--tri" in av: i = av.index("--tri"); TRI = av[i + 1]; del av[i:i + 2]
out, files = av[0], av[1:]; BADT = []''')
r('''    for nm, mt, fl, A, F, lod, rend, bs in kn5r.meshes(f):
        if not rend or not len(F) or mt.startswith(SKIP): continue
''','''    for im, (nm, mt, fl, A, F, lod, rend, bs) in enumerate(kn5r.meshes(f)):
        if not rend or not len(F) or mt.startswith(SKIP): continue
''')
r('''        T = T[near]
        if not len(T): continue
''','''        T = T[near]; TN = np.nonzero(near)[0]; t0 = 0
        if not len(T): continue
''')
r('''            P, I = samples(t, h)
''','''            P, I = samples(t, h); I = TN[I + t0]; t0 += len(t)
''')
r('''            for kd2, m in ((kd, ~lot''','''            if TRI and kd[0] in HARD:
                m = ~lot & ~med; u, v = np.unique(I[q][m], return_inverse=True); v = v.ravel(); a, b = np.full(len(u), 1e9), np.zeros(len(u)); np.minimum.at(a, v, R[m, 3]); np.maximum.at(b, v, R[m, 4])
                if len(u): BADT.append(np.c_[np.full(len(u), im), u, b, a])
            for kd2, m in ((kd, ~lot''')
r('''open(out, "w", encoding="utf-8").write(''','''if TRI: np.savez_compressed(TRI, T=np.concatenate(BADT) if BADT else np.zeros((0, 4)))
open(out, "w", encoding="utf-8").write(''')
ast.parse(s); open("bridges/v101/onroad_t.py","w",encoding="utf-8",newline="\n").write(s); print("ok")
