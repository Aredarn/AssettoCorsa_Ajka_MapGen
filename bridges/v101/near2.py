import sys,numpy as np; sys.path[:0]=['.','bridges']
import kn5r
f=sys.argv[1]; pts=[tuple(map(float,a.split(","))) for a in sys.argv[2:]]
for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(f):
    if not len(I): continue
    V=kn5r.xyz(A); T=V[np.asarray(I).astype(np.int64)]; C=T.mean(1)
    for p in pts:
        m=np.hypot(C[:,0]-p[0],C[:,1]-p[1])<0.6
        if m.any() and not mt.startswith(("terrain","road","det_street","det_asphalt","lu_","det_paver","det_kerb")):
            q=T[m].reshape(-1,3); print(p,nm,mt,int(m.sum()),"x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f"%(q[:,0].min(),q[:,0].max(),q[:,1].min(),q[:,1].max(),q[:,2].min(),q[:,2].max()))
