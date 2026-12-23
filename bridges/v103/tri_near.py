"""tri_near.py tri.npz kn5 x y R: the triangles the road check found round a place"""
import sys,mmap,numpy as np; sys.path[:0]=['bridges/v101']; import drawmerge as D
B=np.load(sys.argv[1])['T']; x,y,R=map(float,sys.argv[3:6]); h=open(sys.argv[2],'rb'); m=mmap.mmap(h.fileno(),0,access=mmap.ACCESS_READ); mats,kc,head,L=D.nodes(m); N=[i for i,q in enumerate(L) if q[3]]
print(B.shape)
for im in np.unique(B[:,0]).astype(int):
    vo,io,q=L[N[im]][3]
    if np.hypot(x-q[11],y+q[13])>q[14]+R: continue
    b=B[B[:,0]==im]; A=np.ndarray((q[5],11),'<f4',m,vo); F=np.ndarray((q[6],3),'<u2',m,io)
    for r in b:
        p=A[F[int(r[1])]]; p=np.c_[p[:,0],-p[:,2],p[:,1]]; c=p.mean(0)
        if np.hypot(p[:,0]-x,p[:,1]-y).min()<R: print(mats[q[7]],L[N[im]][2],np.round(p,2).tolist(),r[2:])
