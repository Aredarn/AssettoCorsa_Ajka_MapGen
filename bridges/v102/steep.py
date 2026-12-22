"""steep.py <kn5> <x0,y0,x1,y1;...|all> [old kn5]: sudden drops: every street of the map (OSM lines), the drawn surface every 4 m; listed where the grade over 8 m is above 10 %
or changes by more than 7 % points within 12 m. With an old kn5: what of it was there before"""
import sys,numpy as np; sys.path[:0]=['bridges/v102','bridges','bridges/v101','.']; from lidprof import *; import kn5r
B=None if sys.argv[2]=='all' else [tuple(float(v) for v in b.split(',')) for b in sys.argv[2].split(';')]
D=('motorway','trunk','primary','secondary','tertiary','residential','unclassified','living_street','motorway_link','trunk_link','primary_link','secondary_link','tertiary_link')
ways=[(i,t,P) for i,(t,P) in osm().items() if t.get('highway') in D and len(P)>1]; S,O=[],[]
for n,(i,t,P) in enumerate(ways):
    s,Q=along(P,4.0); k=np.ones(len(Q),bool) if B is None else np.any([(Q[:,0]>a+15)&(Q[:,0]<c-15)&(Q[:,1]>b+15)&(Q[:,1]<d-15) for a,b,c,d in B],0)
    if B is None: k=np.any([Q[:,0]>27000],0)
    if k.sum()>4: S.append(Q[k]); O.append(np.full(k.sum(),n))
S,O=np.vstack(S),np.concatenate(O)
def surf(f):
    G=8.0; key=np.floor(S/G).astype(np.int64); cells=np.unique(key[:,0]*1000003+key[:,1]); TT=[]
    for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(f):
        if not len(I) or not rend or not mt.startswith(('road_asphalt','det_street')): continue
        T=kn5r.xyz(A)[np.asarray(I,np.int64)]; c=np.floor(T[:,:,:2].mean(1)/G).astype(np.int64); m=np.zeros(len(T),bool)
        for dx in (-1,0,1):
            for dy in (-1,0,1): m|=np.isin((c[:,0]+dx)*1000003+c[:,1]+dy,cells)
        big=np.ptp(T[:,:,:2],axis=1).max(1)>2*G; TT.append(T[m|big])
    T=np.concatenate(TT); lo=np.floor((T[:,:,:2].min(1))/2).astype(np.int64); hi=np.floor((T[:,:,:2].max(1))/2).astype(np.int64); sz=(hi-lo+1); cnt=sz[:,0]*sz[:,1]
    q=np.floor(S/2).astype(np.int64); o=np.argsort(q[:,0]*1000003+q[:,1]); qk=(q[:,0]*1000003+q[:,1])[o]; Z=np.full((len(S),2),np.nan); Z[:]=-1e9
    for a in range(0,len(T),200000):
        t,l,s,c=T[a:a+200000],lo[a:a+200000],sz[a:a+200000],cnt[a:a+200000]; i=np.repeat(np.arange(len(t)),c); r=np.arange(c.sum())-np.repeat(np.cumsum(c)-c,c); k=(l[i,0]+r//s[i,1])*1000003+l[i,1]+r%s[i,1]
        x,y=np.searchsorted(qk,k,'left'),np.searchsorted(qk,k,'right'); m=y>x; i,x,y=i[m],x[m],y[m]; n=y-x; j=np.repeat(x,n)+np.arange(n.sum())-np.repeat(np.cumsum(n)-n,n); i=np.repeat(i,n); p=o[j]
        A_,b,c_=t[i,0],t[i,1]-t[i,0],t[i,2]-t[i,0]; den=b[:,0]*c_[:,1]-c_[:,0]*b[:,1]; den=np.where(np.abs(den)<1e-9,np.inf,den); w=S[p]-A_[:,:2]; u=(w[:,0]*c_[:,1]-c_[:,0]*w[:,1])/den; v=(b[:,0]*w[:,1]-w[:,0]*b[:,1])/den
        g=(u>-1e-4)&(v>-1e-4)&(u+v<1.0002); np.maximum.at(Z[:,0],p[g],(A_[:,2]+u*b[:,2]+v*c_[:,2])[g])
    return np.where(Z[:,0]>-1e8,Z[:,0],np.nan)
def bad(z):
    g=np.full(len(z),np.nan); same=O[2:]==O[:-2]; g[1:-1]=np.where(same,(z[2:]-z[:-2])/8.0*100,np.nan); j=np.zeros(len(z)); j[1:-1]=np.where(np.isfinite(g[2:])&np.isfinite(g[:-2])&(O[2:]==O[:-2]),np.abs(g[2:]-g[:-2]),0)
    return g,j
z=surf(sys.argv[1]); g,j=bad(z); G=(np.abs(np.nan_to_num(g))>10); J=np.nan_to_num(j)>7
if len(sys.argv)>3: zo=surf(sys.argv[3]); go,jo=bad(zo); print('before: %d samples steeper than 10 %%, %d with a break; now: %d and %d (of %d)'%((np.abs(np.nan_to_num(go))>10).sum(),(np.nan_to_num(jo)>7).sum(),G.sum(),J.sum(),len(S)))
else: go=jo=np.zeros(len(S)); print(G.sum(),J.sum(),'of',len(S))
k=np.nonzero(G|J)[0]; i=0
rows=[]
while i<len(k):
    e=i
    while e+1<len(k) and k[e+1]-k[e]<5 and O[k[e+1]]==O[k[i]]: e+=1
    r=np.arange(k[i],k[e]+1); n,t,P=ways[O[k[i]]]; rows.append((np.nanmax(j[r]),np.nanmax(np.abs(np.nan_to_num(g[r]))),np.nanmax(np.nan_to_num(jo[r])),np.nanmax(np.abs(np.nan_to_num(go[r]))),t['highway'],t.get('ref') or t.get('name') or '-',n,*S[r].mean(0),len(r)*4)); i=e+1
for q in sorted(rows,key=lambda q:-max(q[0],q[1]-6))[:int(60)]: print('break %4.1f  grade %4.1f   (was %4.1f, %4.1f)  %s %s %d  (%.0f, %.0f) %d m'%q)
