"""stack.py x,y ... -- kn5 ...: every drawn or solid upward surface over a point, highest first (name, material, height, drawn)"""
import sys,numpy as np; sys.path[:0]=['bridges']; import kn5r
i=sys.argv.index("--"); Q=np.array([list(map(float,a.split(","))) for a in sys.argv[1:i]])
for f in sys.argv[i+1:]:
    R=[[] for _ in Q]
    for nm,mt,fl,A,F,lod,rend,bs in kn5r.meshes(f):
        d=np.hypot(Q[:,0]-bs[0],Q[:,1]+bs[2])<bs[3]+1
        if not d.any() or not len(F) or mt.startswith(("tree","crop")) and mt!="tree_collision": continue
        T=kn5r.xyz(A)[np.asarray(F,np.int64)]; lo,hi=T[:,:,:2].min(1),T[:,:,:2].max(1)
        for k in np.nonzero(d)[0]:
            q=Q[k]; m=np.nonzero(((lo<=q)&(hi>=q)).all(1))[0]
            for t in T[m]:
                b,c=t[1]-t[0],t[2]-t[0]; den=b[0]*c[1]-c[0]*b[1]
                if abs(den)<1e-9: continue
                p=q-t[0,:2]; u=(p[0]*c[1]-c[0]*p[1])/den; v=(b[0]*p[1]-p[0]*b[1])/den
                if u>=-1e-6 and v>=-1e-6 and u+v<=1+1e-6: R[k].append((t[0,2]+u*b[2]+v*c[2],nm,mt,"" if rend else "(not drawn)", "size %.0f"%np.ptp(t[:,:2],axis=0).max()))
    print("==",f)
    for q,r in zip(Q,R): print("  %.0f,%.0f: "%tuple(q)+" | ".join("%.2f %s %s %s %s"%z for z in sorted(r,reverse=True)[:6]))
