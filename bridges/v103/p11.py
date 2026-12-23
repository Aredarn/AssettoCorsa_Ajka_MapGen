f="bridges/v103/terrlod.py"; s=open(f,encoding="utf-8").read()
def rep(a,b):
    global s; assert s.count(a)==1,(s.count(a),a[:80]); s=s.replace(a,b)
rep('CELL, NEAR, LOW = 1200.0, 2000.0, 0.6','CELL, NEAR, LOW = 2400.0, 1800.0, 0.6\nFEW = 60               # a material with fewer far triangles in a piece takes the look of the piece\'s main one (a draw call each)')
rep('cells of 1.2 km. Near version: the triangles as they are, drawn up to 2000 m','cells of 2.4 km. Near version: the triangles as they are, drawn up to 1800 m')
rep('''            for mt in np.unique(M[t]):
                for A, G in pieces(W, T[M[t] == mt]):''','''            Mt = M[t].copy()
            own_ = np.isin(t, ix)
            mu, mc = np.unique(Mt[own_], return_counts=True) if own_.any() else np.unique(Mt, return_counts=True)
            main_ = mu[mc.argmax()]
            Mt[~own_ | ~np.isin(Mt, mu[mc >= FEW])] = main_
            for mt in np.unique(Mt):
                for A, G in pieces(W, T[Mt == mt]):''')
open(f,"w",encoding="utf-8").write(s); compile(s,f,"exec"); print("ok")
