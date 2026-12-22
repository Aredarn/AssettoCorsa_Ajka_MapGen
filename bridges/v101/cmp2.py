import sys,numpy as np; sys.path[:0]=['.','bridges']
import kn5r
f=sys.argv[1]; px,py=map(float,sys.argv[2].split(",")); names=sys.argv[3:]
for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(f):
    if nm not in names: continue
    V=kn5r.xyz(A); T=V[np.asarray(I).astype(np.int64).reshape(-1,3)]; C=T.mean(1)
    k=np.hypot(C[:,0]-px,C[:,1]-py)<10
    print(nm,mt,"rend",rend,"flags",fl, "lod",lod)
    for t in T[k]: print("   ",np.round(t,2).tolist())
