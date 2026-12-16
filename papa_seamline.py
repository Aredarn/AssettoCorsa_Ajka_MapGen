"""every 1 m along the route around a seam: all road / ground surfaces of every region, top one first. papa_seamline.py km0 km1 [km0 km1 ...] -- kn5..."""
import sys,re,json,numpy as np; sys.path[:0]=['.','bridges']
import seam_fit as SF
from pyproj import Transformer
i=sys.argv.index('--'); K=[float(v)*1000 for v in sys.argv[1:i]]; F=sys.argv[i+1:]
r=json.load(open("cache_papa/route.json")); r=r if isinstance(r,list) else r.get("coords") or r.get("points"); P=np.array(r,float)[:,:2]
if P[:,0].mean()>40: P=P[:,::-1]
X,Y=Transformer.from_crs(4326,32633,always_xy=True).transform(P[:,0],P[:,1]); S=np.r_[0,np.cumsum(np.hypot(np.diff(X),np.diff(Y)))]
q=np.concatenate([np.arange(a,b,2.) for a,b in zip(K[::2],K[1::2])]); x=np.interp(q,S,X)-689700; y=np.interp(q,S,Y)-5220500
H=[[] for _ in q]
for n,f in enumerate(F):
    for nm,mt,get,_ in SF.kn5_meshes(f):
        g=mt.startswith("terrain"); rd=bool(re.match(r"^\d+ROAD",nm)); 
        if mt in("tree_collision",) or mt.startswith(("tree","crop")): continue
        if not(g or rd or nm.startswith("DET")): continue
        V,fc=get(); T=V[fc]; lo=T[:,:,:2].min(1); hi=T[:,:,:2].max(1)
        w=(hi[:,0]>=x.min())&(lo[:,0]<=x.max())&(hi[:,1]>=y.min())&(lo[:,1]<=y.max()) if len(K)==2 else np.ones(len(T),bool)
        T=T[w]; lo=lo[w]; hi=hi[w]
        if not len(T): continue
        for j in range(len(q)):
            for t in T[(lo[:,0]<=x[j])&(hi[:,0]>=x[j])&(lo[:,1]<=y[j])&(hi[:,1]>=y[j])]:
                a,b,c=t; d=(b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1])
                if abs(d)<1e-9: continue
                u=((x[j]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(y[j]-a[1]))/d; v=((b[0]-a[0])*(y[j]-a[1])-(x[j]-a[0])*(b[1]-a[1]))/d
                if u>=-1e-6 and v>=-1e-6 and u+v<=1+1e-6: H[j].append((round(float(a[2]+u*(b[2]-a[2])+v*(c[2]-a[2])),2),n,nm,mt))
for j in range(len(q)): print("%.3f (%.0f,%.0f)"%(q[j]/1000,x[j],y[j]),"  ".join("%.2f [%d] %s"%(z,n,nm) for z,n,nm,mt in sorted(set(H[j]),reverse=True)[:5]))
