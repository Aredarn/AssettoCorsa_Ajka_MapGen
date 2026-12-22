"""medcheck.py <region cache> <kn5> <out.txt>: the median of road 8's dual carriageways in a finished kn5:
asphalt in the middle? a guard rail along it? (the driver: "the whole 2x2 has a grass median with a guard rail")"""
import sys,json,numpy as np,pyproj; sys.path.insert(0,'bridges'); import kn5r
cache,kn5,out=sys.argv[1:4]
tr=pyproj.Transformer.from_crs(4326,32633,always_xy=True)
E=json.load(open(cache+"/osm_area.json"))["elements"]
W=[]
for e in E:
    t=e.get("tags",{})
    if e["type"]=="way" and t.get("oneway")=="yes" and "8" in str(t.get("ref","")).split(";") and t.get("highway") in ("trunk","primary","motorway") and e.get("geometry"):
        g=[q for q in e["geometry"] if q]; x,y=tr.transform([q["lon"] for q in g],[q["lat"] for q in g])
        W.append(np.c_[np.array(x)-689700,np.array(y)-5220500])
def dense(P,s=10.0):
    d=np.r_[0,np.cumsum(np.hypot(*np.diff(P,axis=0).T))]; t=np.arange(0,d[-1],s)
    return np.c_[np.interp(t,d,P[:,0]),np.interp(t,d,P[:,1])], np.gradient(np.c_[np.interp(t,d,P[:,0]),np.interp(t,d,P[:,1])],axis=0) if len(t)>1 else None
M=[]
D=[dense(P) for P in W]
for i,(Q,T) in enumerate(D):
    if T is None: continue
    T=T/np.maximum(np.hypot(*T.T),1e-9)[:,None]
    for j,(R,U) in enumerate(D):
        if j==i or U is None: continue
        U=U/np.maximum(np.hypot(*U.T),1e-9)[:,None]
        for k in range(len(Q)):
            d=np.hypot(*(R-Q[k]).T); m=int(np.argmin(d))
            if 6<d[m]<40 and T[k]@U[m]<-0.8 and i<j: M.append(((Q[k]+R[m])/2,d[m]))
print("median samples",len(M),flush=True)
if not M: open(out,"w").write("no dual carriageway of road 8 here\n"); sys.exit()
X=np.array([m[0] for m in M]); G=np.array([m[1] for m in M])
road=[];rail=[]
lo=X.min(0)-50; hi=X.max(0)+50
for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(kn5):
    if not rend or len(I)==0: continue
    isr=mt.startswith(("road_asphalt","det_street","det_asphalt")) ; ism=mt=="det_metal"
    if not (isr or ism): continue
    if bs[0]+bs[3]<lo[0] or bs[0]-bs[3]>hi[0] or -bs[2]+bs[3]<lo[1] or -bs[2]-bs[3]>hi[1]: continue
    T=kn5r.xyz(A)[np.asarray(I).astype(np.int64)]
    k=(T[:,:,0].max(1)>lo[0])&(T[:,:,0].min(1)<hi[0])&(T[:,:,1].max(1)>lo[1])&(T[:,:,1].min(1)<hi[1])
    (road if isr else rail).append(T[k])
R=np.concatenate(road) if road else np.zeros((0,3,3)); Mt=np.concatenate(rail) if rail else np.zeros((0,3,3))
asp=np.zeros(len(X),bool); gr=np.zeros(len(X),bool); own=np.zeros(len(X),bool)
def binned(T,C=20.0):
    c=np.floor(T[:,:,:2].mean(1)/C).astype(np.int64); k=c[:,0]*1000003+c[:,1]; o=np.argsort(k); return T[o],k[o]
def near(TB,p,C=20.0):
    T,k=TB; out=[]
    for dx in (-1,0,1):
        for dy in (-1,0,1):
            q=(int(p[0]//C)+dx)*1000003+int(p[1]//C)+dy; a_=np.searchsorted(k,q); b_=np.searchsorted(k,q,"right")
            if b_>a_: out.append(T[a_:b_])
    return np.concatenate(out) if out else np.zeros((0,3,3))
RB=binned(R) if len(R) else None; MB=binned(Mt) if len(Mt) else None
for i,p in enumerate(X):
    c=near(RB,p) if RB is not None else np.zeros((0,3,3))
    if len(c):
        v0=c[:,1,:2]-c[:,0,:2]; v1=c[:,2,:2]-c[:,0,:2]; v2=p-c[:,0,:2]; den=v0[:,0]*v1[:,1]-v1[:,0]*v0[:,1]; den=np.where(np.abs(den)<1e-9,1e-9,den)
        u=(v2[:,0]*v1[:,1]-v1[:,0]*v2[:,1])/den; v=(v0[:,0]*v2[:,1]-v2[:,0]*v0[:,1])/den; asp[i]=((u>=0)&(v>=0)&(u+v<=1)).any()
    if len(c):                                   # (this region's road beside the median: its own stretch)
        own[i]=bool((np.hypot(c[:,:,0].mean(1)-p[0],c[:,:,1].mean(1)-p[1])<0.5*G[i]+6.0).any())
    cm=near(MB,p) if MB is not None else np.zeros((0,3,3))
    gr[i]=bool(len(cm)) and bool((np.hypot(cm[:,:,0].mean(1)-p[0],cm[:,:,1].mean(1)-p[1])<max(0.5*G[i]-1.0,1.5)).any())
with open(out,"w") as o:
    o.write("median samples %d (every ~10 m of each pair), asphalt in the middle %d (%.0f %%), guard rail by the middle %d (%.0f %%); with this region's road beside them %d: asphalt %d, guard rail %d\n"%(len(X),asp.sum(),100*asp.mean(),gr.sum(),100*gr.mean(),own.sum(),(asp&own).sum(),(gr&own).sum()))
    bad=(asp|~gr)&own
    # runs of bad samples
    o.write("places (x, y, gap m, asphalt, rail):\n")
    for i in np.nonzero(bad)[0]: o.write("  %.0f,%.0f  %.1f  %s  %s\n"%(X[i,0],X[i,1],G[i],"ASPHALT" if asp[i] else "-","rail" if gr[i] else "NO RAIL"))
print(open(out).readline())
