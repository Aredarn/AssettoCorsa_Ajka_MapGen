import sys,numpy as np; sys.path[:0]=['.','bridges']
import kn5r
f=sys.argv[1]; pts=[tuple(map(float,a.split(","))) for a in sys.argv[2:]]
for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(f):
    if not len(I) or not mt.startswith(("road_asphalt","det_street","det_asphalt","det_paver","det_kerb","terrain")): continue
    V=kn5r.xyz(A); T=V[np.asarray(I).astype(np.int64)]
    for p in pts:
        a=T[:,0,:2]; v0=T[:,1,:2]-a; v1=T[:,2,:2]-a; v2=np.array(p)-a
        den=v0[:,0]*v1[:,1]-v1[:,0]*v0[:,1]; den=np.where(np.abs(den)<1e-12,1e-12,den)
        u=(v2[:,0]*v1[:,1]-v1[:,0]*v2[:,1])/den; v=(v0[:,0]*v2[:,1]-v2[:,0]*v0[:,1])/den
        k=(u>=0)&(v>=0)&(u+v<=1)
        if k.any(): print(p,nm,mt,"z %.2f"%T[k][0][:,2].mean())
