"""cycle paths: how far their top stands over the drawn ground 0.6 m beside them"""
import sys,json,numpy as np; sys.path[:0]=['bridges/v102','bridges','vendor']; from lidprof import *; import kn5r
W=osm('cache_veszprem/osm_area.json'); B=[float(v) for v in sys.argv[2].split(',')]; S,N=[],[]
for i,(t,P) in W.items():
    if t['highway']=='cycleway':
        s,q=along(P,12.); 
        if len(q)<4: continue
        g=np.gradient(q,axis=0); g/=np.maximum(np.hypot(*g.T),1e-9)[:,None]; m=(q[:,0]>B[0])&(q[:,0]<B[2])&(q[:,1]>B[1])&(q[:,1]<B[3]); S.append(q[m]); N.append(np.c_[-g[:,1],g[:,0]][m])
S,N=np.vstack(S),np.vstack(N); off=np.arange(-4,4.01,.4); X=(S[:,None]+N[:,None]*off[None,:,None]).reshape(-1,2); A,G=np.full(len(X),np.nan),np.full(len(X),np.nan)
for nm,mt,fl,V,F,lod,rend,bs in kn5r.meshes(sys.argv[1]):
    k=0 if mt.startswith(('det_asphalt','det_street')) else 1 if mt.startswith('terrain_') else None
    if k is None or not rend or not len(F): continue
    d=np.nonzero(np.hypot(X[:,0]-bs[0],X[:,1]+bs[2])<bs[3]+1)[0]
    if not len(d): continue
    T=kn5r.xyz(V)[np.asarray(F,np.int64)].astype(float); lo,hi=T[:,:,:2].min(1),T[:,:,:2].max(1); R=(A,G)[k]
    for j in d:
        q=X[j]
        for t in T[((lo<=q)&(hi>=q)).all(1)]:
            b,c=t[1]-t[0],t[2]-t[0]; den=b[0]*c[1]-c[0]*b[1]
            if abs(den)<1e-9: continue
            p=q-t[0,:2]; u=(p[0]*c[1]-c[0]*p[1])/den; v=(b[0]*p[1]-p[0]*b[1])/den
            if u>=-1e-6 and v>=-1e-6 and u+v<=1+1e-6: R[j]=np.nanmax([R[j],t[0,2]+u*b[2]+v*c[2]])
A,G=A.reshape(len(S),-1),G.reshape(len(S),-1); O=[]
for a,g,s in zip(A,G,S):
    k=np.nonzero(np.isfinite(a))[0]
    if not len(k) or len(k)>9: continue
    e=[g[j]-a[i] for i,j in ((k[0],k[0]-2),(k[-1],k[-1]+2)) if 0<=j<len(off) and np.isfinite(g[j])]
    if e: O.append((-min(e),*s))
O=np.array(O); print(sys.argv[1].split('/')[1],len(O),'sections; the path stands over the ground beside it: median %.2f m, 90 %% %.2f, over 0.2 m %.0f %%'%(np.median(O[:,0]),np.quantile(O[:,0],.9),100*(O[:,0]>.2).mean())); [print('  %.2f (%.0f,%.0f)'%tuple(o)) for o in O[np.argsort(-O[:,0])][:5]]
