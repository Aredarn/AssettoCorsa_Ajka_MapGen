import sys,numpy as np; sys.path[:0]=['bridges/v102','bridges','vendor']; from lidprof import *; import kn5r
x,y,r=(float(v) for v in sys.argv[2].split(','))
for nm,mt,fl,V,F,lod,rend,bs in kn5r.meshes(sys.argv[1]):
    if not rend or not len(F) or not mt.startswith(('det_asphalt','det_street','det_concrete','det_track','det_gravel','det_kerb','det_paver')) or np.hypot(bs[0]-x,-bs[2]-y)>bs[3]+r: continue
    P=kn5r.xyz(V); T=P[np.asarray(F,np.int64)]; c=T.mean(1); m=np.hypot(c[:,0]-x,c[:,1]-y)<r
    if m.any():
        n=np.cross(T[m][:,1]-T[m][:,0],T[m][:,2]-T[m][:,0]); n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-9); print(nm[:28],mt,int(m.sum()),'triangles, z %.2f..%.2f'%(T[m][:,:,2].min(),T[m][:,:,2].max()),'facing up',int((n[:,2]>.7).sum()),'tilt of those: median %.1f deg, 95 %% %.1f'%tuple(np.degrees(np.arccos(np.clip(np.quantile(n[n[:,2]>.7][:,2],[.5,.05]),-1,1)))) if (n[:,2]>.7).any() else '')
