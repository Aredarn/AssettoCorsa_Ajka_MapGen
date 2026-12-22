import sys,numpy as np; sys.path[:0]=['bridges','bridges/v101']; import kn5r,offroad as O
x,y,r=map(float,sys.argv[2].split(","))
for nm,mt,fl,A,F,lod,rend,bs in kn5r.meshes(sys.argv[1]):
    if not mt.startswith("det_car") or np.hypot(x-bs[0],y+bs[2])>bs[3]+r: continue
    X=kn5r.xyz(A); F=np.asarray(F,np.int64); c=X[F].mean(1); w=np.hypot(c[:,0]-x,c[:,1]-y)<r
    if not w.any(): continue
    lb=O.comps(X,F)
    for l in np.unique(lb[w]):
        p=X[F[lb==l]].reshape(-1,3); s=np.ptp(p,axis=0)
        if max(s[:2])>1.5: print(nm,mt,(lb==l).sum(),"size",s.round(1),"mid",((p.min(0)+p.max(0))/2).round(1))
