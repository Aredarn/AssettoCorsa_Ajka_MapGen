import sys,numpy as np; sys.path[:0]=['.','bridges']
import kn5r
tot=0
for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(sys.argv[1]):
    if not len(I): continue
    I=np.asarray(I).astype(np.int64).reshape(-1,3); V=kn5r.xyz(A)
    dup=((I[:,0]==I[:,1])|(I[:,1]==I[:,2])|(I[:,0]==I[:,2])).sum()
    T=V[I]; ar=0.5*np.linalg.norm(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]),axis=1)
    z=(ar<1e-6).sum()
    N=np.asarray(A)[:,3:6] if np.asarray(A).shape[1]>=6 else None
    badn=0 if N is None else int((~np.isfinite(N).all(1)|(np.linalg.norm(N,axis=1)<1e-6)).sum())
    if dup or z or badn: tot+=1; print(nm,mt,len(I),"dupidx",int(dup),"zeroarea",int(z),"bad normals",badn)
print("meshes with problems",tot)
