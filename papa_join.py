"""joins papa's road to the neighbour regions' roads at the seams: an asphalt strip from one carriageway onto the other,
smooth in height and everywhere a little above what lies there (grass included). New file, the input stays untouched.
papa_join.py out.kn5 papa.kn5 other.kn5 ...      seams: km on cache_papa/route.json"""
import sys,io,re,json,struct,shutil,mmap,numpy as np; sys.path[:0]=['.','bridges']
import seam_fit as SF, kn5_writer as KW
from pyproj import Transformer
SEAMS=dict(A=(1.820,1.915),B=(50.070,50.160)); STEP=1.0; LIFT=0.012; NU=9; DROP=(0.45,0.16)
out,mine,oth=sys.argv[1],sys.argv[2],sys.argv[3:]
r=json.load(open("cache_papa/route.json")); r=r if isinstance(r,list) else r.get("coords") or r.get("points"); P=np.array(r,float)[:,:2]
if P[:,0].mean()>40: P=P[:,::-1]
X,Y=Transformer.from_crs(4326,32633,always_xy=True).transform(P[:,0],P[:,1]); S=np.r_[0,np.cumsum(np.hypot(np.diff(X),np.diff(Y)))]; X=X-689700; Y=Y-5220500
def line(a,b):
    q=np.arange(a*1000-30,b*1000+30+.1,STEP); c=np.c_[np.interp(q,S,X),np.interp(q,S,Y)]
    k=np.exp(-.5*(np.arange(-12,13)/5.)**2); k/=k.sum(); c=np.c_[[np.convolve(np.pad(c[:,i],12,mode='edge'),k,'valid') for i in (0,1)]].T
    t=np.gradient(c,axis=0); t/=np.hypot(*t.T)[:,None]; m=(q>=a*1000)&(q<=b*1000+.1); return q[m],c[m],np.c_[-t[:,1],t[:,0]][m]
L={k:line(*v) for k,v in SEAMS.items()}; T={k:([],[],[]) for k in L}
for f in [mine]+oth:
    for nm,mt,get,_ in SF.kn5_meshes(f):
        rd=bool(re.match(r"^\d+ROAD",nm)); gr=mt.startswith("terrain") and "FAR" not in nm and "SKIRT" not in nm
        de=nm.startswith("DET") and not mt.startswith(("tree","crop"))                # painted lines, worn edges, kerbs of the old road ends
        if mt=="tree_collision" or not(rd or gr or de): continue
        V,F=get(); t=V[F]
        for k,(q,c,n) in L.items():
            lo,hi=c.min(0)-12,c.max(0)+12; w=(t[:,:,:2].max(1)>=lo).all(1)&(t[:,:,:2].min(1)<=hi).all(1)
            if w.any(): T[k][0 if rd else 1 if gr else 2].append(t[w])
def top(tri,Q):
    z=np.full(len(Q),-np.inf); lo=tri[:,:,:2].min(1); hi=tri[:,:,:2].max(1)
    for a,b in ((i,min(i+400,len(Q))) for i in range(0,len(Q),400)):
        q=Q[a:b]; w=(hi>=q.min(0)).all(1)&(lo<=q.max(0)).all(1); t=tri[w]
        if not len(t): continue
        A=t[:,0,:2]; U=t[:,1,:2]-A; W=t[:,2,:2]-A; d=U[:,0]*W[:,1]-W[:,0]*U[:,1]; g=abs(d)>1e-9; t,A,U,W,d=t[g],A[g],U[g],W[g],d[g]
        D=q[:,None]-A[None]; u=(D[...,0]*W[None,:,1]-W[None,:,0]*D[...,1])/d; v=(U[None,:,0]*D[...,1]-D[...,0]*U[None,:,1])/d
        Z=np.where((u>=-1e-6)&(v>=-1e-6)&(u+v<=1+1e-6),t[:,0,2]+u*(t[:,1,2]-t[:,0,2])+v*(t[:,2,2]-t[:,0,2]),-np.inf); z[a:b]=Z.max(1)
    return z
R=[]
for k,(q,c,n) in L.items():
    road=np.concatenate(T[k][0]); grass=np.concatenate(T[k][1]); u=np.arange(-8,8.01,.1)
    H=top(road,(c[:,None]+n[:,None]*u[None,:,None]).reshape(-1,2)).reshape(len(c),-1); G=top(grass,(c[:,None]+n[:,None]*u[None,:,None]).reshape(-1,2)).reshape(len(c),-1)
    ok=np.isfinite(H); mid=ok[:,np.abs(u)<1.5].all(1)&((H-G)[:,np.abs(u)<1.5].min(1)>0)         # carriageway on top in the middle
    ed=np.full((len(c),2),np.nan)
    for j in range(len(c)):
        if mid[j]:
            z0=len(u)//2; a=z0
            while a>0 and ok[j,a-1] and H[j,a-1]>G[j,a-1]: a-=1
            b=z0
            while b<len(u)-1 and ok[j,b+1] and H[j,b+1]>G[j,b+1]: b+=1
            ed[j]=u[a],u[b]
    bad=np.nonzero(~mid)[0]; j0,j1=bad.min(),bad.max(); print(k,"no clear carriageway km %.3f - %.3f"%(q[j0]/1000,q[j1]/1000))
    s0=slice(max(j0-25,0),max(j0-8,1)); s1=slice(j1+8,j1+25); e0=np.nanmedian(ed[s0],axis=0); e1=np.nanmedian(ed[s1],axis=0); print("  edges before",e0.round(2),"after",e1.round(2))
    a=max(j0-22,0); b=min(j1+23,len(q)-1); w=np.clip((np.arange(a,b+1)-(j0-6))/float(j1-j0+12),0,1); w=w*w*(3-2*w); E=e0+(e1-e0)*w[:,None]
    f=np.linspace(0,1,NU); U=E[:,:1]+(E[:,1:]-E[:,:1])*f                                # lateral places of the vertices
    Q=c[a:b+1,None]+n[a:b+1,None]*U[:,:,None]; hi=np.maximum(top(road,Q.reshape(-1,2)),top(grass,Q.reshape(-1,2))).reshape(U.shape)
    if T[k][2]:                                                                         # ... what lies flat on them (under 12 cm)
        tt=np.concatenate(T[k][2]); fine=np.linspace(0,1,41); U2=E[:,:1]+(E[:,1:]-E[:,:1])*fine; Q2=(c[a:b+1,None]+n[a:b+1,None]*U2[:,:,None]).reshape(-1,2)
        base=np.maximum(top(road,Q2),top(grass,Q2)).reshape(U2.shape); tt=tt[np.ptp(tt[:,:,2],axis=1)<.15]; h2=top(tt,Q2).reshape(U2.shape); h2=np.where((h2>base)&(h2<base+.12),h2,base); hf=np.maximum(h2,base)
    else: U2,hf=U,hi
    def fall(sl):                                                                       # crossfall of a road end
        g=[np.polyfit(u[(u>ed[j,0]+.3)&(u<ed[j,1]-.3)],H[j,(u>ed[j,0]+.3)&(u<ed[j,1]-.3)],1)[0] for j in range(sl.start,min(sl.stop,len(c))) if mid[j]]; return float(np.median(g))
    g=fall(s0)+(fall(s1)-fall(s0))*w; lb=np.maximum((hi-g[:,None]*U).max(1),np.where((np.arange(len(g))<12)|(np.arange(len(g))>len(g)-13),-np.inf,(hf-g[:,None]*U2).max(1)))+LIFT; m=len(lb)
    if T[k][2]:                                                                         # ... the corners of thin pieces between the 1 m rows
        v=np.unique(np.concatenate(T[k][2]).reshape(-1,3).round(3),axis=0); cc=c[a:b+1]; nn=n[a:b+1]; hits=0
        dd=np.hypot(v[:,None,0]-cc[None,:,0],v[:,None,1]-cc[None,:,1]); jn=dd.argmin(1); uu=((v[:,:2]-cc[jn])*nn[jn]).sum(1); w3=(dd.min(1)<8)&(uu>E[jn,0])&(uu<E[jn,1])&(jn>11)&(jn<m-12); v,jn,uu=v[w3],jn[w3],uu[w3]
        bz=np.maximum(top(road,v[:,:2]),top(grass,v[:,:2])); w3=(v[:,2]<bz+.15)&(v[:,2]>bz-.05); v,jn,uu=v[w3],jn[w3],uu[w3]
        for z_,j_,u_ in zip(v[:,2],jn,uu):
            for o in (-1,0,1): lb[j_+o]=max(lb[j_+o],z_-g[j_+o]*u_+LIFT)
        print("  flat pieces' corners under the strip:",len(v),"highest %.2f m over the ground"%((v[:,2]-np.maximum(top(road,v[:,:2]),top(grass,v[:,:2]))).max() if len(v) else 0))
    # the lowest-bending profile above the lower bound; both ends lie on the roads
    z=lb.copy(); D2=np.diff(np.eye(m),2,axis=0); act=np.zeros(m,bool); act[[0,1,-2,-1]]=True
    for it in range(400):
        A=2000.*D2.T@D2+np.eye(m)*1e-4; W=np.where(act,1e7,0.); z=np.linalg.solve(A+np.diag(W),W*lb+1e-4*lb)
        viol=z<lb-1e-4
        if not viol.any(): break
        act[np.argmax(np.where(viol,lb-z,0))]=True
    z=np.maximum(z,lb); gr=np.diff(z)/STEP*100; print("  strip km %.3f - %.3f, width %.1f -> %.1f m, above what lies there: max %.2f m, grade %.1f .. %.1f %%, sharpest bend 1/%.0f m"%(q[a]/1000,q[b]/1000,E[0,1]-E[0,0],E[-1,1]-E[-1,0],(z-lb).max(),gr.min(),gr.max(),1/max(abs(np.diff(z,2)).max(),1e-9)))
    Z=z[:,None]+g[:,None]*U; Z[0]-=LIFT*.9; Z[-1]-=LIFT*.9
    # sloping rims down into the grass
    OU=np.c_[U[:,0]-DROP[0],U,U[:,-1]+DROP[0]]; OZ=np.c_[Z[:,0]-DROP[1],Z,Z[:,-1]-DROP[1]]; OP=c[a:b+1,None]+n[a:b+1,None]*OU[:,:,None]
    V=np.c_[OP.reshape(-1,2),OZ.reshape(-1)]; UV=np.c_[np.clip(np.r_['1',[[0.]],f[None],[[1.]]].repeat(m,0),0,1).reshape(-1),np.repeat(q[a:b+1]*-.0873,NU+2)]
    i=np.arange((m-1)*(NU+2)).reshape(m-1,NU+2)[:,:-1].ravel(); n2=NU+2; F=np.r_[np.c_[i,i+1,i+n2],np.c_[i+1,i+n2+1,i+n2]]
    t=V[F]; nz=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])[:,2]
    if np.median(nz)<0: F=F[:,::-1]
    R.append((k,V,UV,F))
f=open(mine,"rb"); m=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ); p=14; n=SF._i(m,p); p+=4
for _ in range(n): _,p=SF._s(m,p+4); p+=4+SF._i(m,p)
n=SF._i(m,p); p+=4; M=[]
for _ in range(n):
    nm,p=SF._s(m,p); _,p=SF._s(m,p); M.append(nm); p+=6
    for q_ in (0,1):
        c_=SF._i(m,p); p+=4
        for _ in range(c_):
            _,p=SF._s(m,p); p+=40 if q_==0 else 4
            if q_: _,p=SF._s(m,p)
assert SF._i(m,p)==1; _,pc=SF._s(m,p+4); kids=SF._i(m,pc); names={x[0] for x in SF.kn5_meshes(mine)}
w=KW.KN5Writer.__new__(KW.KN5Writer); w.nodes=io.BytesIO(); w.n_nodes=0; w.stats={"meshes":0,"dummies":0,"verts":0,"tris":0}; w.mat_index={"road_asphalt":M.index("road_asphalt")}
for i,(k,V,UV,F) in enumerate(R):
    nm="%02dROAD%03d"%(90+i,900+i); assert nm not in names
    V=np.c_[V[:,0],V[:,2],-V[:,1]]; UV=UV.copy(); UV[:,1]=1-UV[:,1]; N,Tg=KW.normals_tangents(V,F,UV); print(" ",nm,"normals up: %.3f"%N[:,1].min()); w.add_mesh(nm,V,N,UV,Tg,F,"road_asphalt",cast_shadow=0,renderable=1)
m.close(); f.close(); shutil.copyfile(mine,out)
with open(out,"r+b") as f: f.seek(pc); f.write(struct.pack("<i",kids+w.n_nodes)); f.seek(0,2); f.write(w.nodes.getvalue())
print("meshes",len(names),"->",sum(1 for _ in SF.kn5_meshes(out)),"added",w.n_nodes)
