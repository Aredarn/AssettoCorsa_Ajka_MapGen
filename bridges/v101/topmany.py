"""topmany.py <kn5> half out.png x,y ...: plan views of several spots in one read (roads grey, paint yellow, paving pink, kerb white, metal red, signs magenta, concrete blue, houses brown)"""
import sys,numpy as np; sys.path[:0]=['.','bridges']
import kn5r, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
f=sys.argv[1]; h=float(sys.argv[2]); S=[tuple(map(float,a.split(","))) for a in sys.argv[4:]]; Q=np.array(S)
col=[("det_street","#555",2),("road_asphalt","#333",2),("det_asphalt","#999",1),("det_paver","#c9b",1.5),("det_kerb","#eee",3),("det_edge","#776",2.1),("det_paint","#ff0",4),("det_concrete","#22e",5),("det_metal","#e22",7),("det_lamp","#f80",7),("det_wood","#a50",6),
     ("det_sg","#f0f",8),("det_sign","#f0f",8),("det_priority","#f0f",8),("det_sig","#0f0",8),("det_lm","#963",3.5),("det_wall","#963",3.5),("det_bld","#b85",3.4),("det_roof","#d96",3.3),("det_clad","#963",3.5),("det_stone","#dcb",3.2),("det_socle","#853",3.5),("det_car","#0cc",6),("det_","#0a0",3),("terrain","#7a5",0)]
n=len(S); c=min(n,6); r=(n+c-1)//c; fig,ax=plt.subplots(r,c,figsize=(3.6*c,3.7*r),squeeze=False)
for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(f):
    if not len(I) or not rend or mt.startswith(("tree","crop","det_wire","tree_coll")): continue
    d=np.hypot(Q[:,0]-bs[0],Q[:,1]+bs[2])<bs[3]+h*1.5
    if not d.any(): continue
    k=next((k for k in col if mt.startswith(k[0])),None)
    if not k: continue
    V=kn5r.xyz(A); T=V[np.asarray(I).astype(np.int64)]; lo,hi=T[:,:,:2].min(1),T[:,:,:2].max(1)
    for i in np.nonzero(d)[0]:
        m=((lo<Q[i]+h)&(hi>Q[i]-h)).all(1)
        if m.any(): ax[i//c][i%c].add_collection(PolyCollection(T[m][:,:,:2],facecolors=k[1],edgecolors=k[1] if k[2]>=7 else "none",linewidths=1.2 if k[2]>=7 else 0,zorder=k[2]))
for i,a in enumerate(ax.ravel()):
    a.set_xticks([]); a.set_yticks([])
    if i<n: a.set_xlim(Q[i,0]-h,Q[i,0]+h); a.set_ylim(Q[i,1]-h,Q[i,1]+h); a.set_aspect("equal"); a.set_title("%d: %.0f, %.0f"%(i+1,*Q[i]),fontsize=9)
    else: a.axis("off")
fig.tight_layout(); fig.savefig(sys.argv[3],dpi=75)
