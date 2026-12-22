"""wallsat.py <kn5> x,y [r]: wall / roof pieces near a point: mesh, material, bbox, z range (to see a doubled house)"""
import sys,numpy as np; sys.path[:0]=['.','bridges']
import kn5r
f=sys.argv[1]; px,py=map(float,sys.argv[2].split(",")); r=float(sys.argv[3]) if len(sys.argv)>3 else 12
for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(f):
    if not len(I) or not mt.startswith(("det_wall","det_roof","det_bld","det_lm","det_window","det_socle")): continue
    V=kn5r.xyz(A); T=V[np.asarray(I).astype(np.int64).reshape(-1,3)]; C=T.mean(1)
    k=np.hypot(C[:,0]-px,C[:,1]-py)<r
    if not k.any(): continue
    Q=T[k].reshape(-1,3)
    print("%-22s %-18s tris %4d  x %.1f..%.1f  y %.1f..%.1f  z %.1f..%.1f  lod %s"%(nm,mt,k.sum(),Q[:,0].min(),Q[:,0].max(),Q[:,1].min(),Q[:,1].max(),Q[:,2].min(),Q[:,2].max(),lod))
