"""the side paths' surface: height steps along it and the normals stored in the kn5"""
import sys,numpy as np; sys.path[:0]=['bridges']; import kn5r, mmap, struct
sys.path[:0]=['bridges/v101']; import drawmerge as D
f=open(sys.argv[1],'rb'); m=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ); mats,kc,h_,L=D.nodes(m); x,y,r=(float(v) for v in sys.argv[2].split(','))
for s,e,nm,d in L:
    if d and mats[d[2][7]]=='det_asphalt' and d[2][15]:
        A=np.ndarray((d[2][5],11),'<f4',m,d[0]); k=np.hypot(A[:,0]-x,-A[:,2]-y)<r
        if k.any():
            B=A[k]; up=B[:,4]>.8; print(nm,k.sum(),'points, normal up share %.2f, tilt of those median %.1f 95 %% %.1f deg'%(up.mean(),*np.degrees(np.arccos(np.clip(np.quantile(B[up,4],[.5,.05]),-1,1)))), 'uv span',np.ptp(B[:,6:8],axis=0).round(1)); T=B[up][np.argsort(B[up,2])][:14]; print(T[:,[0,1,2,3,4,5]].round(2).tolist()[:8])
