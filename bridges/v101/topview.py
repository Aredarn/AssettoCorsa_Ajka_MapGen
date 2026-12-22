"""topview.py <kn5> cx,cy half out.png : plan view of roads / pavements / posts"""
import sys,numpy as np; sys.path[:0]=['.','bridges']
import kn5r, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
f=sys.argv[1]; cx,cy=map(float,sys.argv[2].split(",")); h=float(sys.argv[3])
col={"det_street":"#555","road_asphalt":"#333","det_asphalt":"#888","det_paver":"#c9b","det_kerb":"#eee","det_paint":"#ff0","terrain_grass":"#7a5","det_metal":"#e22","det_lamp":"#f80","det_concrete":"#22e"}
fig,ax=plt.subplots(figsize=(9,9))
order=[]
for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(f):
    if not len(I) or lod[0]>0 or not rend: continue
    key=next((k for k in col if mt.startswith(k)),None)
    if key is None: continue
    V=kn5r.xyz(A); T=V[np.asarray(I).astype(np.int64).reshape(-1,3)]
    C=T.mean(1); k=(abs(C[:,0]-cx)<h)&(abs(C[:,1]-cy)<h)
    if not k.any(): continue
    zo={"terrain_grass":0,"det_asphalt":1,"det_paver":1,"road_asphalt":2,"det_street":2,"det_kerb":3,"det_paint":4,"det_concrete":5,"det_metal":6,"det_lamp":7}[key]
    ax.add_collection(PolyCollection(T[k][:,:,:2],facecolors=col[key],edgecolors="none",zorder=zo))
ax.set_xlim(cx-h,cx+h); ax.set_ylim(cy-h,cy+h); ax.set_aspect("equal"); ax.grid(alpha=.3)
fig.savefig(sys.argv[4],dpi=90,bbox_inches="tight")
