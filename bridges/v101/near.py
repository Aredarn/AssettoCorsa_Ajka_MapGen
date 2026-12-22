import sys,numpy as np; sys.path[:0]=['.','bridges']
import kn5r,collections
f=sys.argv[1]; x0,y0,x1,y1=map(float,sys.argv[2].split(","))
c=collections.Counter(); zr={}
for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(f):
    if not len(I): continue
    V=kn5r.xyz(A); T=V[np.asarray(I).astype(np.int64)].mean(1)
    m=(T[:,0]>x0)&(T[:,0]<x1)&(T[:,1]>y0)&(T[:,1]<y1)
    if m.any():
        c[mt]+=int(m.sum()); z=T[m,2]; a,b=zr.get(mt,(1e9,-1e9)); zr[mt]=(min(a,z.min()),max(b,z.max()))
for k,v in c.most_common(40): print("%-24s %6d  z %.1f..%.1f"%(k,v,*zr[k]))
