"""what surface lies at a point: papa_at.py kn5 x,y [x,y ...]"""
import sys,re,numpy as np; sys.path[:0]=['.','bridges']
import seam_fit as SF
pts=[tuple(float(v) for v in a.split(',')) for a in sys.argv[2:]]
for nm,mt,get,_ in SF.kn5_meshes(sys.argv[1]):
    if mt=="tree_collision" or mt.startswith(("tree_","crop_")): continue
    V,f=get(); T=V[f]
    for x,y in pts:
        k=(T[:,:,0].min(1)<=x)&(T[:,:,0].max(1)>=x)&(T[:,:,1].min(1)<=y)&(T[:,:,1].max(1)>=y)
        for t in T[k]:
            a,b,c=t; d=(b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1])
            if abs(d)<1e-9: continue
            u=((x-a[0])*(c[1]-a[1])-(c[0]-a[0])*(y-a[1]))/d; v=((b[0]-a[0])*(y-a[1])-(x-a[0])*(b[1]-a[1]))/d
            if u>=0 and v>=0 and u+v<=1: print((x,y),nm,mt,"z %.2f"%(a[2]+u*(b[2]-a[2])+v*(c[2]-a[2])),flush=True)
