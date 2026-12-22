"""seamfill.py <kn5 dir> <out.kn5>: the narrow see-through slits between two regions' ground (5-40 m, the 50 m horizon
does not see them). 1) every region's ground at 50 m; the band = cells with ground of two regions round them.
2) in the band the ground at 5 m; an empty 5 m cell next to ground is filled with a flat piece 0.4 m under the lowest
ground within 15 m (it reads as a little hollow, not as sky). Drawn only, grass, no physics, no shadow."""
import sys,glob,io,os,numpy as np; sys.path[:0]=['.','bridges']
import kn5r, kn5_writer as K
from PIL import Image
D,out=sys.argv[1],sys.argv[2]
X0,Y0,X1,Y1=-36000.,-50000.,72000.,62000.; C=50.0; c5=5.0; KK=int(C/c5)
nx,ny=int((X1-X0)/C),int((Y1-Y0)/C)
files=[f for f in sorted(glob.glob(D+"/*scenery.kn5")) if "horizon" not in f and "seamfill" not in f]
def ground(nm,mt): return mt.startswith("terrain") or (nm[:2].isdigit() and ("ROAD" in nm or "GRASS" in nm))
def tris(f):
    for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(f):
        if rend and len(I) and ground(nm,mt): yield nm,bs,kn5r.xyz(A)[np.asarray(I).astype(np.int64)]
reg=np.zeros((ny,nx),np.uint8)
for r,f in enumerate(files):
    for nm,bs,T in tris(f):
        for w in ((1/3,1/3,1/3),(1,0,0),(0,1,0),(0,0,1)):
            c=T[:,0,:2]*w[0]+T[:,1,:2]*w[1]+T[:,2,:2]*w[2]; i=((c[:,0]-X0)//C).astype(int); j=((c[:,1]-Y0)//C).astype(int)
            k=(i>=0)&(i<nx)&(j>=0)&(j<ny); reg[j[k],i[k]]|=(1<<r)
    print("pass 1",f,flush=True)
def dil(m):
    p=np.pad(m,1); return p[1:-1,1:-1]|p[:-2,1:-1]|p[2:,1:-1]|p[1:-1,:-2]|p[1:-1,2:]|p[:-2,:-2]|p[2:,2:]|p[:-2,2:]|p[2:,:-2]
nreg=np.zeros((ny,nx),np.uint8); grown=[]
for r in range(len(files)):
    g=dil(dil((reg>>r)&1>0)); grown.append(g); nreg+=g
band=nreg>=2
print("band cells",int(band.sum()),"(%.0f km2)"%(band.sum()*C*C/1e6),flush=True)
# 5 m raster inside the band
band2=dil(band)
BJ,BI=np.nonzero(band2); bid=-np.ones((ny,nx),np.int64); bid[BJ,BI]=np.arange(len(BJ))
cov=np.zeros((len(BJ),KK,KK),bool); zmn=np.full((len(BJ),KK,KK),np.inf,np.float32)
def put(px,py,z):
    i=((px-X0)//C).astype(int); j=((py-Y0)//C).astype(int); ok=(i>=0)&(i<nx)&(j>=0)&(j<ny)
    b=np.full(len(px),-1); b[ok]=bid[j[ok],i[ok]]; ok=b>=0
    u=((px[ok]-X0-i[ok]*C)//c5).astype(int).clip(0,KK-1); v=((py[ok]-Y0-j[ok]*C)//c5).astype(int).clip(0,KK-1)
    cov[b[ok],v,u]=True; np.minimum.at(zmn,(b[ok],v,u),z[ok].astype(np.float32))
for f in files:
    for nm,bs,T in tris(f):
        c=T[:,:,:2].mean(1); i=((c[:,0]-X0)//C).astype(int); j=((c[:,1]-Y0)//C).astype(int)
        ok=(i>=-1)&(i<nx+1)&(j>=-1)&(j<ny+1)
        ii=i.clip(0,nx-1); jj=j.clip(0,ny-1); ok&=dil(band2)[jj,ii]
        T=T[ok]
        if not len(T): continue
        lo=np.floor(T[:,:,:2].min(1)/c5).astype(int); hi=np.floor(T[:,:,:2].max(1)/c5).astype(int); n=(hi-lo).max(1)
        zl=T[:,:,2].min(1)
        for big in (False,True):
            s=(n>8) if big else (n<=8)
            if not s.any(): continue
            Ts=T[s]; los=lo[s]; his=hi[s]; zs=zl[s]
            rng=range(0,int(n[s].max())+1)
            a=Ts[:,0,:2]; v0=Ts[:,1,:2]-a; v1=Ts[:,2,:2]-a; den=v0[:,0]*v1[:,1]-v1[:,0]*v0[:,1]; den=np.where(np.abs(den)<1e-9,1e-9,den)
            for dx in rng:
                for dy in rng:
                    cx=(los[:,0]+dx+.5)*c5; cy=(los[:,1]+dy+.5)*c5; m=(los[:,0]+dx<=his[:,0])&(los[:,1]+dy<=his[:,1])
                    if not m.any(): continue
                    v2x=cx-a[:,0]; v2y=cy-a[:,1]; u=(v2x*v1[:,1]-v1[:,0]*v2y)/den; v=(v0[:,0]*v2y-v2x*v0[:,1])/den
                    m&=(u>=-.08)&(v>=-.08)&(u+v<=1.08)
                    if m.any(): put(cx[m],cy[m],zs[m])
    print("pass 2",f,flush=True)
# fill: empty 5 m cells of the band with ground within 3 cells (15 m); height = lowest ground there - 0.4
tgt={}                                                   # (gi, gj) 5 m cell -> height
for j,i in zip(*np.nonzero(band)):
    big_c=np.zeros((3*KK,3*KK),bool); big_z=np.full((3*KK,3*KK),np.inf,np.float32)
    for dj in (-1,0,1):
        for di in (-1,0,1):
            jj,ii=j+dj,i+di
            if 0<=jj<ny and 0<=ii<nx and bid[jj,ii]>=0:
                b=bid[jj,ii]; big_c[(dj+1)*KK:(dj+2)*KK,(di+1)*KK:(di+2)*KK]=cov[b]; big_z[(dj+1)*KK:(dj+2)*KK,(di+1)*KK:(di+2)*KK]=zmn[b]
            elif 0<=jj<ny and 0<=ii<nx and reg[jj,ii]:
                big_c[(dj+1)*KK:(dj+2)*KK,(di+1)*KK:(di+2)*KK]=True          # (ground outside the band: no hole there)
    near=big_c.copy(); zf=np.where(big_c,big_z,np.inf)
    for _ in range(3):
        p=np.pad(near,1); near=p[1:-1,1:-1]|p[:-2,1:-1]|p[2:,1:-1]|p[1:-1,:-2]|p[1:-1,2:]|p[:-2,:-2]|p[2:,2:]|p[:-2,2:]|p[2:,:-2]
        q=np.pad(zf,1,constant_values=np.inf); zf=np.minimum.reduce([q[1:-1,1:-1],q[:-2,1:-1],q[2:,1:-1],q[1:-1,:-2],q[1:-1,2:],q[:-2,:-2],q[2:,2:],q[:-2,2:],q[2:,:-2]])
    ctr=(slice(KK,2*KK),slice(KK,2*KK))
    e=(~big_c[ctr])&near[ctr]&np.isfinite(zf[ctr])
    for v,u in zip(*np.nonzero(e)):
        tgt[(i*KK+u,j*KK+v)]=float(zf[ctr][v,u])-0.4
print("cells to fill",len(tgt),"(%.0f m2)"%(len(tgt)*c5*c5),flush=True)
if not tgt: sys.exit()
VZ={}
for (gi,gj),z in tgt.items():
    for k in ((gi,gj),(gi+1,gj),(gi,gj+1),(gi+1,gj+1)):
        VZ[k]=min(VZ.get(k,np.inf),z)
keys=list(VZ); idx={k:n for n,k in enumerate(keys)}
V=np.array([(X0+k[0]*c5,Y0+k[1]*c5,VZ[k]) for k in keys])
F=[]
for (gi,gj) in tgt:
    a,b,c,d=idx[(gi,gj)],idx[(gi+1,gj)],idx[(gi+1,gj+1)],idx[(gi,gj+1)]
    F+=[(a,b,c),(a,c,d)]
F=np.array(F,np.int64)
w=K.KN5Writer("seamfill")
im=Image.open("textures/grass_diff.png").convert("RGB").resize((256,256),Image.LANCZOS)
w.add_texture("sf_grass.dds",K.make_dds(im,"DXT1")); w.add_material("sf_grass","ksPerPixel",K.PERPIXEL_PROPS(0.26,0.22),[("txDiffuse","sf_grass.dds")])
Vac=np.c_[V[:,0],V[:,2],-V[:,1]]
cell=np.floor(V[F].mean(1)[:,:2]/4000.0).astype(np.int64); ks,inv=np.unique(cell,axis=0,return_inverse=True); inv=inv.ravel(); nm=0
for q in range(len(ks)):
    sel=np.nonzero(inv==q)[0]
    for part in K.split_by_vertex_limit(F[sel]):
        Fp=F[sel][part]; u,iv=np.unique(Fp,return_inverse=True); Fl=iv.reshape(-1,3)
        UV=np.c_[V[u,0],V[u,1]]/8.0; UV[:,1]=1-UV[:,1]; N,T=K.normals_tangents(Vac[u],Fl,UV)
        w.add_mesh("SEAMFILL_%03d"%nm,Vac[u],N,UV,T,Fl,"sf_grass",cast_shadow=0,renderable=1,lod=(0.0,2500.0)); nm+=1
w.write(out); print("triangles",len(F),"meshes",nm,"->",out,"%.1f MB"%(os.path.getsize(out)/1e6))
