"""whatat.py <kn5> x,y,r [mat prefix]: the pieces of each material round a point: size, height, triangle count"""
import sys,collections,numpy as np; sys.path.insert(0,'bridges'); import kn5r
x,y,r=map(float,sys.argv[2].split(',')); pre=sys.argv[3] if len(sys.argv)>3 else ''
for nm,mt,fl,A,F,lod,rend,bs in kn5r.meshes(sys.argv[1]):
    if not len(F) or not mt.startswith(pre): continue
    T=kn5r.xyz(A)[np.asarray(F,np.int64)]; c=T[:,:,:2].mean(1); k=np.hypot(c[:,0]-x,c[:,1]-y)<r
    if not k.any(): continue
    T=T[k]; q=np.round(T.reshape(-1,3)*50).astype(np.int64); _,v=np.unique(q,axis=0,return_inverse=True); v=v.ravel().reshape(-1,3); lab=np.arange(v.max()+1)
    while 1:
        m=lab[v].min(1); new=lab.copy()
        for j in range(3): np.minimum.at(new,v[:,j],m)
        new=new[new]
        if (new==lab).all(): break
        lab=new
    L=lab[v[:,0]]
    for l in np.unique(L):
        P=T[L==l].reshape(-1,3); print("%-16s %-22s tris %4d  x %.1f..%.1f  y %.1f..%.1f  z %.2f..%.2f"%(nm[:16],mt,(L==l).sum(),P[:,0].min(),P[:,0].max(),P[:,1].min(),P[:,1].max(),P[:,2].min(),P[:,2].max()))
