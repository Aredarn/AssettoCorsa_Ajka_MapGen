import sys,collections,numpy as np; sys.path[:0]=['.']; import seam_fit as SF
f=sys.argv[1]; x,y,R=map(float,sys.argv[2:5]); K=collections.defaultdict(lambda:[0,0.,9e9,-9e9,0])
for nm,mt,get,(bx,by,br) in SF.kn5_meshes(f):
    if np.hypot(bx-x,by-y)>br+R: continue
    V,F=get(); t=V[F]; c=t.mean(1); m=np.hypot(c[:,0]-x,c[:,1]-y)<R
    if not m.any(): continue
    t=t[m]; n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); v=abs(n[:,2])/2; h=np.hypot(n[:,0],n[:,1])/2; s=(h/np.maximum(v,1e-9))[v>0.05]
    k=K[(mt,nm[:14])]; k[0]+=len(t); k[1]+=v.sum(); k[2]=min(k[2],t[:,:,2].min()); k[3]=max(k[3],t[:,:,2].max()); k[4]=max(k[4],s.max() if len(s) else 0)
for k,v in sorted(K.items(),key=lambda q:-q[1][1])[:40]: print('%-20s %-16s %5d tri %7.1f m2  z %.2f..%.2f  slope %.2f'%(*k,*v))
