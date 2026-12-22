import sys,numpy as np,collections; sys.path[:0]=['.','bridges']
import kn5r
want=set(sys.argv[2:])
for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(sys.argv[1]):
    if nm not in want: continue
    I=np.asarray(I).astype(np.int64).reshape(-1,3); V=kn5r.xyz(A); T=V[I]
    ar=0.5*np.linalg.norm(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]),axis=1)
    C=T[ar<1e-6].mean(1); c=collections.Counter((int(x//20)*20,int(y//20)*20) for x,y,z in C)
    print(nm,c.most_common(8))
