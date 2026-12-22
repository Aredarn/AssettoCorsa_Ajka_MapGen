"""ovl.py <kn5> <out.txt>: things built into each other in a finished kn5.
 posts (sign / lamp / pole / signal posts: thin vertical pieces) standing inside a house or on a road surface,
 two posts on one spot, houses built into each other. Pieces = vertices joined by position (1 cm)."""
import sys,collections,numpy as np; sys.path.insert(0,'bridges'); import kn5r
f=sys.argv[1]; out=sys.argv[2]
WALL=("det_wall","det_red_brick","det_brick","det_plaster","det_clad")   # (det_bld is the window / door layer on the walls: not a house of its own)
POSTM=("det_metal","det_concrete","det_wood","det_signback","det_sg_","det_sign","det_lamp")
ROAD=("road_asphalt","det_street")   # (not det_paver / det_asphalt: the pavements - a post there is right)
def comps(V,F):
    q=np.round(V*100).astype(np.int64); _,vid=np.unique(q,axis=0,return_inverse=True); vid=vid.ravel()
    Fq=vid[F]; lab=np.arange(vid.max()+1)
    while True:
        m=lab[Fq].min(1); new=lab.copy(); np.minimum.at(new,Fq[:,0],m); np.minimum.at(new,Fq[:,1],m); np.minimum.at(new,Fq[:,2],m)
        new=new[new]
        if (new==lab).all(): break
        lab=new
    return lab[Fq[:,0]]
houses=[]; posts=[]; roads=[]; kerbs=[]; shoulder=0
for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(f):
    if not rend or len(I)==0: continue
    if mt.startswith(ROAD):                       # (not the invisible walk-on surfaces: 72ROAD tree_collision under the pavements)
        if rend: roads.append(kn5r.xyz(A)[np.asarray(I).astype(np.int64)][:,:,:2].astype(np.float32))
        continue
    if mt.startswith(("det_kerb","det_paver")):
        T=kn5r.xyz(A)[np.asarray(I).astype(np.int64)]; kerbs.append(np.c_[T[:,:,:2].mean(1),np.linalg.norm(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]),axis=1)/2]); continue
    if "shoulder" in mt: shoulder+=len(I)
    isw=mt.startswith(WALL); isp=mt.startswith(POSTM)
    if not (isw or isp): continue
    V=kn5r.xyz(A); F=np.asarray(I).astype(np.int64); c=comps(V,F)
    order=np.argsort(c,kind="stable"); cs=c[order]; cut=np.r_[0,np.nonzero(np.diff(cs))[0]+1,len(cs)]
    for a,b in zip(cut[:-1],cut[1:]):
        T=V[F[order[a:b]]].reshape(-1,3); lo=T.min(0); hi=T.max(0); d=hi-lo
        if isw and d[0]*d[1]>12 and d[2]>2.0:
            houses.append((lo[0],lo[1],hi[0],hi[1],lo[2],hi[2],mt,np.unique(np.round(T[:,:2],2),axis=0)))
        elif isp and max(d[0],d[1])<0.45 and d[2]>1.6:
            posts.append(((lo[0]+hi[0])/2,(lo[1]+hi[1])/2,lo[2],hi[2],mt))
print("houses",len(houses),"posts",len(posts),"road meshes",len(roads),flush=True)
def hull(P):
    P=P[np.lexsort((P[:,1],P[:,0]))]
    if len(P)<3: return P
    def half(Q):
        h=[]
        for p in Q:
            while len(h)>=2 and (h[-1][0]-h[-2][0])*(p[1]-h[-2][1])-(h[-1][1]-h[-2][1])*(p[0]-h[-2][0])<=0: h.pop()
            h.append(p)
        return h
    return np.array(half(P)[:-1]+half(P[::-1])[:-1])
def inside(H,p,shrink=0.3):
    n=len(H)
    for i in range(n):
        a=H[i]; b=H[(i+1)%n]; e=b-a; L=np.hypot(*e)
        if L<1e-6: continue
        if (e[0]*(p[1]-a[1])-e[1]*(p[0]-a[0]))/L < shrink: return False
    return True
HB=np.array([h[:4] for h in houses]) if houses else np.zeros((0,4)); HH=[hull(h[7]) for h in houses]
res=collections.defaultdict(list)
# posts in houses
G=collections.defaultdict(list)
for i,h in enumerate(houses):
    for gx in range(int(h[0]//50),int(h[2]//50)+1):
        for gy in range(int(h[1]//50),int(h[3]//50)+1): G[(gx,gy)].append(i)
for x,y,z0,z1,mt in posts:
    for i in G.get((int(x//50),int(y//50)),()):
        h=houses[i]
        if h[0]<x<h[2] and h[1]<y<h[3] and z0<h[5] and z1>h[4] and len(HH[i])>=3 and inside(HH[i],np.array([x,y])):
            res["post_in_house"].append((x,y,mt,houses[i][6])); break
# houses into houses (convex hulls, area of the overlap by sampling)
for i,h in enumerate(houses):
    cand={j for gx in range(int(h[0]//50),int(h[2]//50)+1) for gy in range(int(h[1]//50),int(h[3]//50)+1) for j in G[(gx,gy)] if j>i}
    for j in cand:
        g=houses[j]
        ox=min(h[2],g[2])-max(h[0],g[0]); oy=min(h[3],g[3])-max(h[1],g[1])
        if ox<1.5 or oy<1.5 or len(HH[i])<3 or len(HH[j])<3: continue
        xs=np.linspace(max(h[0],g[0]),min(h[2],g[2]),8); ys=np.linspace(max(h[1],g[1]),min(h[3],g[3]),8)
        k=sum(1 for a in xs for b in ys if inside(HH[i],np.array([a,b]),0.4) and inside(HH[j],np.array([a,b]),0.4))
        ar=k/64*ox*oy; small=min((h[2]-h[0])*(h[3]-h[1]),(g[2]-g[0])*(g[3]-g[1]))
        if ar>4 and ar>0.15*small:
            res["house_in_house"].append(((h[0]+h[2])/2,(h[1]+h[3])/2,h[6],g[6],round(ar,1)))
# posts on one spot
P=np.array([(p[0],p[1]) for p in posts]) if posts else np.zeros((0,2))
key=np.floor(P/0.6).astype(np.int64)
seen={}
for i,k in enumerate(map(tuple,key)):
    for dx in (-1,0,1):
        for dy in (-1,0,1):
            j=seen.get((k[0]+dx,k[1]+dy))
            if j is not None and np.hypot(*(P[i]-P[j]))<0.45 and abs(posts[i][2]-posts[j][2])<1.0:
                res["two_posts_one_spot"].append((P[i][0],P[i][1],posts[i][4],posts[j][4]))
    seen[k]=i
# posts on a road surface
if roads:
    R=np.concatenate(roads); c=R.mean(1); cell=np.floor(c/10).astype(np.int64); o=np.lexsort((cell[:,1],cell[:,0])); R=R[o]; cell=cell[o]
    ck=cell[:,0]*1000003+cell[:,1]; 
    for x,y,z0,z1,mt in posts:
        hit=False
        for dx in (-1,0,1):
            for dy in (-1,0,1):
                k=(int(x//10)+dx)*1000003+int(y//10)+dy; a=np.searchsorted(ck,k); b=np.searchsorted(ck,k,"right")
                if b<=a: continue
                T=R[a:b]; v0=T[:,1]-T[:,0]; v1=T[:,2]-T[:,0]; v2=np.array([x,y])-T[:,0]; den=v0[:,0]*v1[:,1]-v1[:,0]*v0[:,1]
                ok=np.abs(den)>1e-9; u=np.where(ok,(v2[:,0]*v1[:,1]-v1[:,0]*v2[:,1])/np.where(ok,den,1),-1); v=np.where(ok,(v0[:,0]*v2[:,1]-v2[:,0]*v0[:,1])/np.where(ok,den,1),-1)
                if ((u>=0.02)&(v>=0.02)&(u+v<=0.98)).any(): hit=True; break
            if hit: break
        if hit: res["post_on_road"].append((x,y,mt))
# rules: kerb / paving outside the towns (no house within 150 m), houses taller than 6 storeys (21 m of wall)
if kerbs and houses:
    Kb=np.concatenate(kerbs); hc=np.array([((h[0]+h[2])/2,(h[1]+h[3])/2) for h in houses])
    hk=set(map(tuple,np.floor(hc/150).astype(int)))
    kk=np.floor(Kb[:,:2]/150).astype(int); far=np.array([not any((a+dx,b+dy) in hk for dx in (-1,0,1) for dy in (-1,0,1)) for a,b in kk])
    cl=collections.Counter(map(tuple,np.floor(Kb[far,:2]/500).astype(int)))
    for (a,b),n in cl.most_common(): res["kerb_or_paving_outside_town"].append((a*500+250.0,b*500+250.0,"%d triangles"%n))
for h in houses:
    if h[5]-h[4]>21.5 and not h[6].startswith("det_clad"): res["house_over_6_storeys"].append(((h[0]+h[2])/2,(h[1]+h[3])/2,h[6],"%.0f m"%(h[5]-h[4])))
if shoulder: res["shoulder_material_triangles"].append((float(shoulder),0.0,"shoulder"))
with open(out,"w") as o:
    for k,L in res.items():
        o.write("== %s %d\n"%(k,len(L)))
        for q in L: o.write("  "+"  ".join(("%.1f"%v if isinstance(v,(float,np.floating)) else str(v)) for v in q)+"\n")
for k,L in res.items(): print(k,len(L))
