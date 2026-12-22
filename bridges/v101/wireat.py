"""wireat.py <kn5> <mat prefix> x,y ...: triangles of a material whose plan passes within 0.6 m of a point"""
import sys,numpy as np; sys.path.insert(0,'bridges'); import kn5r
Q=[tuple(map(float,a.split(','))) for a in sys.argv[3:]]
for nm,mt,fl,A,F,lod,rend,bs in kn5r.meshes(sys.argv[1]):
    if not len(F) or not mt.startswith(sys.argv[2]): continue
    T=kn5r.xyz(A)[np.asarray(F,np.int64)]
    for q in Q:
        d=np.full(len(T),1e9)
        for a,b in ((0,1),(1,2),(2,0)):
            e=T[:,b,:2]-T[:,a,:2]; t=np.clip((((q-T[:,a,:2])*e).sum(1))/np.maximum((e*e).sum(1),1e-9),0,1); d=np.minimum(d,np.hypot(*(q-T[:,a,:2]-t[:,None]*e).T))
        for i in np.nonzero(d<0.6)[0][:6]: print(q,nm,mt,np.round(T[i],2).tolist())
