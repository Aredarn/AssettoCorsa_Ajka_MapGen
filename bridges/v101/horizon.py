"""horizon.py <cover.npz> <out.kn5> [margin_km]: one cheap, drawn-only ground round the WHOLE merged map and in every
hole of it, so no sky shows under the horizon. 200 m grid (Terrarium z11), cut away where any built ground lies;
by the built ground it goes to 25 m pieces that run under the edge of the built ground (0.6 m below its lowest point),
blending into the coarse ground over 200 m. Two materials (grass / canopy), small textures, no physics, no shadows."""
import sys,os,io,math,numpy as np; sys.path[:0]=['.']
from PIL import Image
import pyproj, kn5_writer as K
cv=np.load(sys.argv[1]); out=sys.argv[2]; MARGIN=float(sys.argv[3])*1000 if len(sys.argv)>3 else 15000.0
cov=cv["cov"]>0; zmin=cv["zmin"]; X0,Y0,C=float(cv["x0"]),float(cv["y0"]),float(cv["cell"])
OX,OY,BASE=689700.0,5220500.0,145.0
CO=200.0; KF=int(CO/C)                                  # coarse cell / fine pieces per coarse cell (8)
ny,nx=cov.shape; NX,NY=nx//KF,ny//KF
cov=cov[:NY*KF,:NX*KF]; zmin=zmin[:NY*KF,:NX*KF]
def dil(m,k):
    for _ in range(k):
        p=np.pad(m,1); m=p[1:-1,1:-1]|p[:-2,1:-1]|p[2:,1:-1]|p[1:-1,:-2]|p[1:-1,2:]|p[:-2,:-2]|p[2:,2:]|p[:-2,2:]|p[2:,:-2]
    return m
# every empty cell inside is filled (a cell missed by the sampling gets a patch hidden under the ground: harmless)
ccov=cov.reshape(NY,KF,NX,KF).any((1,3))               # coarse cell touches built ground
# extent: within MARGIN of the built ground (coarse cells)
want=dil(ccov,int(MARGIN/CO))
sub=dil(ccov,1)                                        # coarse cells cut into 25 m pieces
# --- DEM at the coarse corners (Terrarium zoom 11, cached in cache_shared/dem)
to_ll=pyproj.Transformer.from_crs("EPSG:32633","EPSG:4326",always_xy=True)
gx=X0+np.arange(NX+1)*CO; gy=Y0+np.arange(NY+1)*CO
GX,GY=np.meshgrid(gx,gy); lon,lat=to_ll.transform(GX.ravel()+OX,GY.ravel()+OY)
sys.path.insert(0,'.')
import urllib.request
Z=11; n2=2**Z
def tile(lo,la): return (lo+180)/360*n2,(1-np.arcsinh(np.tan(np.radians(la)))/np.pi)/2*n2
# only the corners we use
use=np.zeros((NY+1,NX+1),bool); w_=want
for a,b in ((0,0),(0,1),(1,0),(1,1)): use[a:a+NY,b:b+NX]|=w_
tx,ty=tile(lon,lat); tx=tx.reshape(GX.shape); ty=ty.reshape(GX.shape)
ix0,ix1=int(tx[use].min()),int(tx[use].max()); iy0,iy1=int(ty[use].min()),int(ty[use].max())
H=np.zeros(((iy1-iy0+1)*256,(ix1-ix0+1)*256),np.float32)
os.makedirs("cache_shared/dem",exist_ok=True); got=0
for j in range(iy0,iy1+1):
    for i in range(ix0,ix1+1):
        fn=None
        for d in ("cache_shared/dem","cache_ajka/dem","cache_ajka_ext/dem"):
            if os.path.exists(d+"/terrarium_%d_%d_%d.png"%(Z,i,j)): fn=d+"/terrarium_%d_%d_%d.png"%(Z,i,j); break
        if fn is None:
            fn="cache_shared/dem/terrarium_%d_%d_%d.png"%(Z,i,j)
            raw=urllib.request.urlopen("https://s3.amazonaws.com/elevation-tiles-prod/terrarium/%d/%d/%d.png"%(Z,i,j),timeout=60).read()
            open(fn,"wb").write(raw); got+=1
        a=np.asarray(Image.open(fn).convert("RGB"),np.float32)
        H[(j-iy0)*256:(j-iy0+1)*256,(i-ix0)*256:(i-ix0+1)*256]=a[...,0]*256+a[...,1]+a[...,2]/256-32768
print("DEM tiles %d (%d new)"%((iy1-iy0+1)*(ix1-ix0+1),got),flush=True)
def dem(x,y):
    lo,la=to_ll.transform(x+OX,y+OY); px,py=tile(lo,la); px=px*256-ix0*256-.5; py=py*256-iy0*256-.5
    px=np.clip(px,0,H.shape[1]-1.001); py=np.clip(py,0,H.shape[0]-1.001); i=px.astype(int); j=py.astype(int); fx=px-i; fy=py-j
    return (H[j,i]*(1-fx)+H[j,i+1]*fx)*(1-fy)+(H[j+1,i]*(1-fx)+H[j+1,i+1]*fx)*fy-BASE
Zc=dem(GX.ravel(),GY.ravel()).reshape(GX.shape)
# --- fine field by the built ground: target height (lowest built height nearby - 0.6) and its weight
fx_=np.arange(NX*KF+1); fy_=np.arange(NY*KF+1)
# per fine VERTEX: covered cells around it
cvp=np.pad(cov,1); zp=np.pad(np.where(cov,zmin,np.inf),1,constant_values=np.inf)
vcov=cvp[:-1,:-1]|cvp[1:,:-1]|cvp[:-1,1:]|cvp[1:,1:]                      # vertex touches a covered cell (ny+1,nx+1)
vz=np.minimum(np.minimum(zp[:-1,:-1],zp[1:,:-1]),np.minimum(zp[:-1,1:],zp[1:,1:]))
tgt=np.where(vcov,vz-0.6,np.nan).astype(np.float64)
# spread the target outwards 8 rings (200 m) with a falling weight
wt=np.where(vcov,1.0,0.0); t2=np.nan_to_num(tgt)
known=vcov.copy()
for r in range(1,KF+1):
    p=np.pad(t2*known,1); q=np.pad(known.astype(float),1)
    s=p[:-2,1:-1]+p[2:,1:-1]+p[1:-1,:-2]+p[1:-1,2:]+p[:-2,:-2]+p[2:,2:]+p[:-2,2:]+p[2:,:-2]
    c=q[:-2,1:-1]+q[2:,1:-1]+q[1:-1,:-2]+q[1:-1,2:]+q[:-2,:-2]+q[2:,2:]+q[:-2,2:]+q[2:,:-2]
    new=(~known)&(c>0); t2[new]=s[new]/c[new]; f=1-r/(KF+0.0); wt[new]=f*f*(3-2*f); known|=new
# --- vertices and faces
verts={}; VV=[]; FF=[]
def coarse_z(fi,fj):
    I=fi/KF; J=fj/KF; i=min(int(I),NX-1); j=min(int(J),NY-1); u=I-i; v=J-j
    return (Zc[j,i]*(1-u)+Zc[j,i+1]*u)*(1-v)+(Zc[j+1,i]*(1-u)+Zc[j+1,i+1]*u)*v
# blended height for every fine vertex used (function of position only -> no cracks)
def fz(fi,fj):
    z=coarse_z(fi,fj)
    if vcov[fj,fi]: return t2[fj,fi]
    if known[fj,fi]: return z+wt[fj,fi]*(t2[fj,fi]-z)
    return z
def fv(fi,fj):
    k=(fi,fj)
    i=verts.get(k)
    if i is None: i=verts[k]=len(VV); VV.append((X0+fi*C,Y0+fj*C,fz(fi,fj)))
    return i
JJ,II=np.nonzero(want&~sub)
for j,i in zip(JJ,II):                                  # plain coarse quads (their corners are also fine vertices)
    a,b,c,d=fv(i*KF,j*KF),fv((i+1)*KF,j*KF),fv((i+1)*KF,(j+1)*KF),fv(i*KF,(j+1)*KF)
    FF+=[(a,b,c),(a,c,d)]
nf_c=len(FF)
# fine pieces: keep uncovered ones and the covered ones that touch an uncovered one (they reach under the edge)
fine_keep=np.zeros_like(cov)
sw=np.repeat(np.repeat(sub&want,KF,0),KF,1)
unc=~cov
p=np.pad(unc,1); near_unc=p[1:-1,1:-1]|p[:-2,1:-1]|p[2:,1:-1]|p[1:-1,:-2]|p[1:-1,2:]
fine_keep=sw&near_unc
JJ,II=np.nonzero(fine_keep)
for j,i in zip(JJ,II):
    a,b,c,d=fv(i,j),fv(i+1,j),fv(i+1,j+1),fv(i,j+1)
    FF+=[(a,b,c),(a,c,d)]
# coarse edges of plain quads next to cut cells: their shared edge has fine vertices on the other side -> T-junction.
# the fine heights there are the coarse line itself (weight 0 > 200 m from built ground), so no crack opens.
V=np.array(VV); F=np.array(FF,np.int64)
print("vertices %d, triangles %d (coarse %d, fine %d)"%(len(V),len(F),nf_c,len(F)-nf_c),flush=True)
# class: canopy on hills / steep, grass on the plains
E=V[F]; zc=E[:,:,2].mean(1); sl=(E[:,:,2].max(1)-E[:,:,2].min(1))/np.maximum(np.ptp(E[:,:,0],axis=1)+np.ptp(E[:,:,1],axis=1),1)*2
zmed=float(np.median(Zc[use]))
cls=np.where((zc>zmed+35)|(sl>0.10),1,0)
# --- write: AC space (x, z, -y)
w=K.KN5Writer("horizon")
tex={}
for m,stem,amb,dif in (("terrain_grass","grass",0.26,0.22),("terrain_canopy","canopy",0.24,0.18)):
    im=Image.open("textures/%s_diff.png"%stem).convert("RGB").resize((256,256),Image.LANCZOS)
    b=io.BytesIO(); w.add_texture("hz_%s.dds"%stem,K.make_dds(im,"DXT1")); 
    w.add_material("hz_"+m,"ksPerPixel",K.PERPIXEL_PROPS(amb,dif),[("txDiffuse","hz_%s.dds"%stem)])
Vac=np.c_[V[:,0],V[:,2],-V[:,1]]
cell=np.floor(V[F].mean(1)[:,:2]/12000.0).astype(np.int64)      # (12 km pieces: few draw calls)
keys,inv=np.unique(np.c_[cell,cls],axis=0,return_inverse=True); inv=inv.ravel(); nm=0
for q in range(len(keys)):
    sel=np.nonzero(inv==q)[0]
    for part in K.split_by_vertex_limit(F[sel]):
        Fp=F[sel][part]; u,iv=np.unique(Fp,return_inverse=True); Fl=iv.reshape(-1,3)
        UV=np.c_[V[u,0],V[u,1]]/40.0; UV[:,1]=1-UV[:,1]
        N,T=K.normals_tangents(Vac[u],Fl,UV)
        w.add_mesh("HORIZON_%03d"%nm,Vac[u],N,UV,T,Fl,"hz_"+("terrain_canopy" if keys[q][2] else "terrain_grass"),cast_shadow=0,renderable=1,lod=(0.0,0.0)); nm+=1
w.write(out)
print("meshes",nm,"->",out,"%.1f MB"%(os.path.getsize(out)/1e6))
