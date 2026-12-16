"""cross-sections: all surfaces along a line over a point. papa_cross.py file.kn5 x,y[,dx,dy] ...   (line along dx,dy; default both axes)"""
import sys,re,numpy as np; sys.path[:0]=['.','bridges']
import seam_fit as SF
Q=[tuple(float(v) for v in a.split(',')) for a in sys.argv[2:]]; t=np.arange(-12,12.01,.75); L=[]
for q in Q:
    for d in ([q[2:4]] if len(q)>2 else [(1,0),(0,1)]): d=np.array(d)/np.hypot(*d); L.append((q[:2],d,np.array(q[:2])+t[:,None]*d,[[] for _ in t]))
for nm,mt,get,_ in SF.kn5_meshes(sys.argv[1]):
    if mt.startswith(("tree","crop")) or "SKIRT" in nm: continue
    V,f=get(); T=V[f].astype(float)
    for q,d,P,H in L:
        k=(T[:,:,0].min(1)<=q[0]+12)&(T[:,:,0].max(1)>=q[0]-12)&(T[:,:,1].min(1)<=q[1]+12)&(T[:,:,1].max(1)>=q[1]-12)
        if not k.any(): continue
        A,B,D=T[k][:,0],T[k][:,1],T[k][:,2]; den=(B[:,0]-A[:,0])*(D[:,1]-A[:,1])-(D[:,0]-A[:,0])*(B[:,1]-A[:,1]); ok=abs(den)>1e-9; A,B,D,den=A[ok],B[ok],D[ok],den[ok]
        for i,(x,y) in enumerate(P):
            e=((x-A[:,0])*(D[:,1]-A[:,1])-(D[:,0]-A[:,0])*(y-A[:,1]))/den; g=((B[:,0]-A[:,0])*(y-A[:,1])-(x-A[:,0])*(B[:,1]-A[:,1]))/den; m=(e>=0)&(g>=0)&(e+g<=1)
            for z in (A[:,2]+e*(B[:,2]-A[:,2])+g*(D[:,2]-A[:,2]))[m]: H[i].append((round(float(z),2),nm,mt))
for q,d,P,H in L:
    print("==",q,d.round(2))
    for a,h in zip(t,H): print("%6.2f"%a,"  ".join("%.2f %s(%s)"%h for h in sorted(set(h),reverse=True)[:5]))
