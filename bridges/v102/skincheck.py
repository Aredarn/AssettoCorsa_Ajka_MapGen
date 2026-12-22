"""skincheck.py <skin.kn5> <region kn5> x,y [...]: the new collision ground against the drawn ground: at points, and as a statistic over all its corners in that region"""
import sys,numpy as np; sys.path[:0]=['bridges','bridges/v102']; import kn5r
S=[(nm,kn5r.xyz(A)[np.asarray(I,np.int64)],rend) for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(sys.argv[1]) if len(I)]
print(len(S),'pieces, drawn:',sum(bool(r) for _,_,r in S),'names',S[0][0],S[-1][0],'triangles',sum(len(t) for _,t,_ in S),'most in one',max(len(t) for _,t,_ in S))
T=np.concatenate([t for _,t,_ in S]); n=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); print('facing up: %d of %d, steeper than 60 deg: %d'%((n[:,2]>0).sum(),len(n),(np.abs(n[:,2])/np.linalg.norm(n,axis=1)<.5).sum()))
P=[tuple(float(v) for v in a.split(',')) for a in sys.argv[3:]]
def at(T,p):
    k=((T[:,:,0].min(1)<=p[0])&(T[:,:,0].max(1)>=p[0])&(T[:,:,1].min(1)<=p[1])&(T[:,:,1].max(1)>=p[1])); o=[]
    for t in T[k]:
        b,c=t[1]-t[0],t[2]-t[0]; d=b[0]*c[1]-c[0]*b[1]
        if abs(d)<1e-9: continue
        w=np.array(p)-t[0,:2]; u=(w[0]*c[1]-c[0]*w[1])/d; v=(b[0]*w[1]-w[0]*b[1])/d
        if u>=-1e-6 and v>=-1e-6 and u+v<=1+1e-6: o.append(float(t[0,2]+u*b[2]+v*c[2]))
    return o
rng=np.random.default_rng(3); cen=T.mean(1); vx=cen[(cen[:,0]>28000)&(cen[:,1]>-4000)&(cen[:,1]<3000)]; R=vx[rng.choice(len(vx),400,replace=False),:2]; Q=P+[tuple(r) for r in R]; D=[[] for _ in Q]; G=[[] for _ in Q]; X=np.array(Q)
for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(sys.argv[2]):
    ph=nm[:2].isdigit() and any(k in nm for k in('ROAD','GRASS','KERB','CONCRETE'))
    if not len(I) or not (ph or (rend and mt.startswith('terrain'))): continue
    k=np.nonzero(np.hypot(X[:,0]-bs[0],X[:,1]+bs[2])<bs[3]+2)[0]
    if not len(k): continue
    U=kn5r.xyz(A)[np.asarray(I,np.int64)]
    for j in k:
        h=at(U,Q[j])
        if h: (G if ph else D)[j]+=h
for j,p in enumerate(P): print(p,'new',at(T,p),'drawn',sorted(D[j]),'old collision',G[j])
e=[(at(T,Q[j])[0]-max(D[j])) for j in range(len(P),len(Q)) if D[j] and at(T,Q[j])]; e=np.array(e); print('new against drawn ground at %d random places: median %.2f m, 90 %% within %.2f m, worst %.2f m'%(len(e),np.median(e),np.percentile(np.abs(e),90),np.abs(e).max()))
