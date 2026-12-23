"""pieces.py kn5 x y R: every separate piece of the small materials round a place: material, middle, size, height"""
import sys,mmap,numpy as np; sys.path[:0]=['bridges/v101']; import drawmerge as D, offroad as O
f,x,y,R=sys.argv[1],*map(float,sys.argv[2:5]); h=open(f,'rb'); m=mmap.mmap(h.fileno(),0,access=mmap.ACCESS_READ); mats,kc,head,L=D.nodes(m)
for i,(s,e,nm,d) in enumerate(L):
    if not d: continue
    vo,io,q=d; mt=mats[q[7]]
    if not mt.startswith('det_') or not q[6] or np.hypot(x-q[11],y+q[13])>q[14]+R: continue
    A=np.ndarray((q[5],11),'<f4',m,vo); X=np.c_[A[:,0],-A[:,2],A[:,1]].astype(float); F=np.ndarray((q[6],3),'<u2',m,io).astype(int); c=X[F].mean(1); w=np.hypot(c[:,0]-x,c[:,1]-y)<R
    if not w.any(): continue
    lb=O.comps(X,F)
    for l in np.unique(lb[w]):
        p=X[F[lb==l]].reshape(-1,3); lo,hi=p.min(0),p.max(0)
        if np.hypot(*(hi-lo)[:2])<14: print('%-22s %-16s mid %.1f %.1f size %.1f x %.1f z %.2f..%.2f tris %d'%(mt,nm[:16],*((lo+hi)/2)[:2],*(hi-lo)[:2],lo[2],hi[2],(lb==l).sum()))
