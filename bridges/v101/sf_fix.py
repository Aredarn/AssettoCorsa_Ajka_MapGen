s=open("bridges/v101/seamfill.py").read()
s=s.replace('''BJ,BI=np.nonzero(band); bid=-np.ones((ny,nx),np.int64); bid[BJ,BI]=np.arange(len(BJ))''','''band2=dil(band)
BJ,BI=np.nonzero(band2); bid=-np.ones((ny,nx),np.int64); bid[BJ,BI]=np.arange(len(BJ))''')
s=s.replace("ii=i.clip(0,nx-1); jj=j.clip(0,ny-1); ok&=dil(band)[jj,ii]","ii=i.clip(0,nx-1); jj=j.clip(0,ny-1); ok&=dil(band2)[jj,ii]")
a=s.index("# fill: empty 5 m cells")
s=s[:a]+'''# fill: empty 5 m cells of the band with ground within 3 cells (15 m); height = lowest ground there - 0.4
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
'''
open("bridges/v101/seamfill.py","w").write(s); print("ok")
