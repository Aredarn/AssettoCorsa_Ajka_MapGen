"""is any ground (grass, terrain, distant hills - of any region) above a road surface?  papa_over.py out.json roads.kn5 -- kn5...
the roads' triangles are sampled every ~1.5 m; every ground triangle of every file is tested over those points"""
import sys,re,json,numpy as np; sys.path[:0]=['.','bridges']
import seam_fit as SF
i=sys.argv.index('--'); OUT,RK=sys.argv[1],sys.argv[2:i]; F=sys.argv[i+1:]; C=8.
P=[]
for f in RK:
    for nm,mt,get,_ in SF.kn5_meshes(f):
        if re.match(r"^\d+ROAD",nm): V,fc=get(); T=V[fc].astype(float); c=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); T=T[abs(c[:,2])>.5*np.linalg.norm(c,axis=1)]; P.append(SF._sample(T,1.5)) if len(T) else None   # no vertical sides
P=np.vstack(P); u=np.unique(np.floor(P[:,:2]/1.5).astype(np.int64),axis=0,return_index=True)[1]; P=P[u]
pc=np.floor(P[:,:2]/C).astype(np.int64); o0=pc.min(0); pc-=o0; W=int(pc[:,0].max())+1; H=int(pc[:,1].max())+1; key=pc[:,1]*W+pc[:,0]; s=np.argsort(key); P=P[s]; key=key[s]
occ=np.zeros(W*H,bool); occ[key]=True; print("road points",len(P),flush=True)
top=np.full(len(P),-1e9); who=np.full(len(P),-1); names=[]
for n,f in enumerate(F):
    for nm,mt,get,_ in SF.kn5_meshes(f):
        if not(mt.startswith("terrain") or re.match(r"^\d+(GRASS|SAND|DIRT|GRAVEL)",nm)) or "SKIRT" in nm: continue
        V,fc=get(); T=V[fc].astype(float); a=np.floor(T[:,:,:2].min(1)/C).astype(np.int64)-o0; b=np.floor(T[:,:,:2].max(1)/C).astype(np.int64)-o0
        k=(b[:,0]>=0)&(a[:,0]<W)&(b[:,1]>=0)&(a[:,1]<H); T=T[k]
        if not len(T): continue
        a=np.maximum(a[k],0); b=np.minimum(b[k],[W-1,H-1]); w=b-a+1; c=w[:,0]*w[:,1]
        for q0 in range(0,len(T),20000):
            cc=c[q0:q0+20000]; t=np.repeat(np.arange(q0,q0+len(cc)),cc); r=np.arange(len(t))-np.repeat(np.cumsum(cc)-cc,cc)
            ck=(a[t,1]+r//w[t,0])*W+a[t,0]+r%w[t,0]; m=occ[ck]; t=t[m]; ck=ck[m]
            lo=np.searchsorted(key,ck,'left'); nn=np.searchsorted(key,ck,'right')-lo
            for z0 in range(0,len(t),50000):
                N=nn[z0:z0+50000]; tt=np.repeat(t[z0:z0+50000],N); pp=np.repeat(lo[z0:z0+50000],N)+np.arange(N.sum())-np.repeat(np.cumsum(N)-N,N)
                if not len(tt): continue
                A,B,D=T[tt,0],T[tt,1],T[tt,2]; x,y=P[pp,0],P[pp,1]; d=(B[:,0]-A[:,0])*(D[:,1]-A[:,1])-(D[:,0]-A[:,0])*(B[:,1]-A[:,1]); ok=abs(d)>1e-9; d=np.where(ok,d,1)
                e=((x-A[:,0])*(D[:,1]-A[:,1])-(D[:,0]-A[:,0])*(y-A[:,1]))/d; g=((B[:,0]-A[:,0])*(y-A[:,1])-(x-A[:,0])*(B[:,1]-A[:,1]))/d; ok&=(e>=0)&(g>=0)&(e+g<=1)
                z=(A[:,2]+e*(B[:,2]-A[:,2])+g*(D[:,2]-A[:,2]))[ok]; pp=pp[ok]; h=z-P[pp,2]; h2=h>top[pp]
                if h2.any():
                    j=np.argsort(h[h2]); top[pp[h2][j]]=h[h2][j]; names.append("%d %s"%(n,nm)); who[pp[h2][j]]=len(names)-1
    print(f.split('/')[-1],flush=True)
bad=top>.02; print("points with ground above the road: >2 cm %d, >10 cm %d, >50 cm %d of %d"%(bad.sum(),(top>.1).sum(),(top>.5).sum(),len(P)))
from pyproj import Transformer
tr=Transformer.from_crs(32633,4326,always_xy=True); c=np.floor(P[bad,:2]/20).astype(int); uu,inv,ct=np.unique(c,axis=0,return_inverse=True,return_counts=True); inv=inv.ravel(); R=[]
for q in np.argsort(-ct):
    m=np.flatnonzero(bad)[inv==q]; h=top[m]; j=m[np.argmax(h)]; lon,lat=tr.transform(P[j,0]+689700,P[j,1]+5220500)
    R.append(dict(n=int(ct[q]),max=round(float(h.max()),2),med=round(float(np.median(h)),2),x=round(float(P[j,0])),y=round(float(P[j,1])),lat=round(lat,5),lon=round(lon,5),who=sorted({names[w] for w in who[m]})[:4]))
print(len(R),"places (20 m squares)")
for r in R[:45]: print(r)
print("highest:"); [print(r) for r in sorted(R,key=lambda r:-r['max'])[:12]]
json.dump(R,open(OUT,"w"))
