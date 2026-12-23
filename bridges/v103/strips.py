"""strips.py kn5: the drawn ground meshes that are collision meshes too, by name: triangles, area, box"""
import sys,mmap,numpy as np; sys.path[:0]=['bridges/v101']; import drawmerge as D
f=open(sys.argv[1],'rb'); m=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ); mats,kc,head,L=D.nodes(m); R=[]
for i,(s,e,nm,d) in enumerate(L):
    if not d: continue
    vo,io,h=d; mt=mats[h[7]]
    if not(h[15] and h[3] and h[1] and not h[4] and h[10]<=0 and h[6] and mt.startswith('terrain_') and nm[:1].isdigit()): continue
    A=np.ndarray((h[5],11),'<f4',m,vo)[:,:3].astype(float); F=np.ndarray((h[6],3),'<u2',m,io).astype(int); t=A[F]; a=np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1)/2
    R.append((h[6],a.sum(),nm,mt,A[:,0].min(),A[:,0].max(),-A[:,2].max(),-A[:,2].min()))
R.sort(reverse=True); print(len(R),'meshes',sum(r[0] for r in R),'triangles',round(sum(r[1] for r in R)),'m2')
for r in R[:25]: print('%6d tris %9.0f m2 %-26s %-16s x %.0f..%.0f y %.0f..%.0f'%r)
