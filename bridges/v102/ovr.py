"""ovr.py <kn5> <material prefix> <x0,y0,x1,y1>: count and heights of a material inside a box"""
import sys,numpy as np; sys.path[:0]=['bridges']; import kn5r
a,b,c,d=(float(v) for v in sys.argv[3].split(',')); n={}
for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(sys.argv[1]):
    if mt.startswith(sys.argv[2]) and len(I):
        T=kn5r.xyz(A)[np.asarray(I,np.int64)]; m=T.mean(1); k=(m[:,0]>a)&(m[:,0]<c)&(m[:,1]>b)&(m[:,1]<d)
        if k.any(): q=n.setdefault((mt,bool(rend)),[0,1e9,-1e9]); q[0]+=int(k.sum()); q[1]=min(q[1],T[k][:,:,2].min()); q[2]=max(q[2],T[k][:,:,2].max())
print(sys.argv[1].split('/')[1],n)
