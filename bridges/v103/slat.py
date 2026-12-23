"""first look: S places in the OSM lines, and what the photo tracks (2+ sequences) say about the line there"""
import sys,json,collections,numpy as np; sys.path[:0]=['.','bridges/v102','bridges','bridges/v103','vendor']; import road_heights as RH
RH.MAIN=("motorway","trunk","primary","secondary","tertiary","unclassified"); RH._smoother=lambda *a:True
W,P,A,Q=RH._tables(); CH=RH._chains(W); R=[]; T=[0,0]
from nn import nearest
for seq in CH:
    L=np.vstack([W[i][1][::-1] if r else W[i][1] for i,r in seq]); L=L[np.r_[True,np.hypot(*np.diff(L,axis=0).T)>.05]]; s=np.r_[0,np.cumsum(np.hypot(*np.diff(L,axis=0).T))]
    if s[-1]<200: continue
    g=np.arange(0,s[-1],10.); G=np.c_[np.interp(g,s,L[:,0]),np.interp(g,s,L[:,1])]; H=[]
    for i in range(0,len(g)-20,2):
        q=G[i:i+21]; e=q[-1]-q[0]; l=np.hypot(*e)
        if l<195: continue
        o=((q-q[0])@np.array([-e[1],e[0]]))/l
        if o.max()>.9 and o.min()<-.9: H.append((min(o.max(),-o.min()),i+10))
    if not H: continue
    keep=[]
    for h in sorted(H,reverse=True):
        if all(abs(h[1]-k[1])>25 for k in keep): keep.append(h)
    t=np.gradient(G,axis=0); t/=np.maximum(np.hypot(*t.T),1e-9)[:,None]; nrm=np.c_[-t[:,1],t[:,0]]
    m=((P>G.min(0)-16)&(P<G.max(0)+16)).all(1); lat=np.full(len(P),1e6); d,i=nearest(G,P[m],16.); k=np.isfinite(d); w=np.nonzero(m)[0][k]; lat[w]=((P[w]-G[i[k]])*nrm[i[k]]).sum(1); u=lat<1e5
    dz,ok,cnt,sp=RH.solve(G,np.zeros(len(G)),P[u],lat[u],Q[u],near=16.) if u.any() else (np.zeros(len(G)),)*4
    for a,c in keep:
        q=slice(max(c-10,0),c+11); X=G[q]+nrm[q]*dz[q][:,None]; e=X[-1]-X[0]; o=((X-X[0])@np.array([-e[1],e[0]]))/max(np.hypot(*e),1e-9); R.append((a,min(max(o.max(),0),max(-o.min(),0)),float(np.mean(cnt[q])),float(np.abs(dz[q]).max()),float(np.median(sp[q])),W[seq[0][0]][0].get('ref') or W[seq[0][0]][0]['highway'],*G[c]))
R=np.array(R,dtype=object); print(len(R),'S places; with 2+ sequences on most of it:',sum(r[2]>=2 for r in R))
K=[r for r in R if r[2]>=2]; print('of these: S gone in the photo line (<0.6 m) %d, halved %d, stays %d'%(sum(r[1]<.6 for r in K),sum(.6<=r[1]<.5*r[0] for r in K),sum(r[1]>=max(.6,.5*r[0]) for r in K)))
print('sizes: OSM swing median %.1f'%np.median([r[0] for r in R]))
for r in sorted(K,key=lambda r:-(r[0]-r[1]))[:30]: print('OSM %.1f photo %.1f  seq %.0f shift %.1f spread %.1f  %s (%.0f,%.0f)'%tuple(r))
json.dump([[*(float(v) for v in r[:5]),r[5],float(r[6]),float(r[7])] for r in R],open('bridges/v103/slat.json','w'))
