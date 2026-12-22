"""trilook.py <kn5> <tri.npz> x,y,r [mat]: the triangles onroad found round a spot"""
import sys,numpy as np; sys.path[:0]=['bridges']; import kn5r
B=np.load(sys.argv[2])["T"]; x,y,r=map(float,sys.argv[3].split(",")); mp=sys.argv[4] if len(sys.argv)>4 else ""
for im,(nm,mt,fl,A,F,lod,rend,bs) in enumerate(kn5r.meshes(sys.argv[1])):
    b=B[B[:,0]==im]
    if not len(b) or not mt.startswith(mp): continue
    T=kn5r.xyz(A)[np.asarray(F,np.int64)][b[:,1].astype(int)]; q=(np.hypot(*(T.mean(1)[:,:2]-(x,y)).T)<r)
    for t,bb in list(zip(T[q],b[q]))[:14]: n=np.cross(t[1]-t[0],t[2]-t[0]); n/=np.linalg.norm(n)+1e-12; print(nm,mt,"tri",int(bb[1]),"deep",int(bb[2]),"dz %.2f"%bb[3],"n %.2f,%.2f,%.2f"%tuple(n),np.round(t,2).tolist())
