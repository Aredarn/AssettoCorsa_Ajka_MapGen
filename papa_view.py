# papa's copy of map-build-2's bridges/v98/kn5view.py: env FILES (kn5 paths, ";"), OUTP, ONLY, VIEWS, RAD
"""Eevee pictures straight from the finished .kn5 files (what the game gets). env DIR (folder with the 3 kn5), OUTP, ONLY
views: name -> (x, y, how): how = ("road", back m, side) look along the road over the point; ("to", dx, dy, h, tz, lens) camera offset"""
import bpy,sys,os,json,struct,mmap,re,math,numpy as np
from mathutils import Vector
H="G:/SteamLibrary/steamapps/common/Blender/bakony_ac"; os.chdir(H); sys.path[:0]=[H,H+"/bridges"]
import kn5r
from kn5r import U,st
FILES=os.environ["FILES"].split(";"); OUT=os.environ["OUTP"]; ONLY=os.environ.get("ONLY","").split(",") if os.environ.get("ONLY") else None
VW=json.load(open(os.environ.get("VIEWS",H+"/cache_papa/views.json"))); VW={k:v for k,v in VW.items() if not ONLY or k in ONLY}
def head(f):
    fh=open(f,"rb"); m=mmap.mmap(fh.fileno(),0,access=mmap.ACCESS_READ); v=U(m,6); p=10+(4 if v>5 else 0); T={}
    n=U(m,p); p+=4
    for _ in range(n): p+=4; a,p=st(m,p); T[a]=(p+4,U(m,p)); p+=4+U(m,p)
    n=U(m,p); p+=4; M={}
    for _ in range(n):
        nm,p=st(m,p); sh,p=st(m,p); al=m[p+1]; p+=2+(4 if v>4 else 0); tx=None
        c=U(m,p); p+=4
        for _ in range(c): _,p=st(m,p); p+=40
        c=U(m,p); p+=4
        for _ in range(c):
            a,p=st(m,p); p+=4; b,p=st(m,p)
            if a=="txDiffuse": tx=b
        M[nm]=(tx,al,sh)
    return m,T,M
sc=bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
Q=np.array([v[:2] for v in VW.values()],float); R=float(os.environ.get("RAD","450")); roads=[]; MT={}
os.makedirs(H+"/cache_papa/ktx",exist_ok=True)
def mat(nm,m,T,M):
    if nm in MT: return MT[nm]
    tx,al,sh=M[nm]; b=bpy.data.materials.new(nm); b.use_nodes=True; n=b.node_tree; bs=n.nodes["Principled BSDF"]; bs.inputs["Roughness"].default_value=.9
    if tx in T:
        a,s=T[tx]; f=H+"/cache_papa/ktx/"+re.sub(r"[^\w.]","_",tx)
        if not os.path.exists(f) or os.path.getsize(f)!=s: open(f,"wb").write(m[a:a+s])
        try:
            i=n.nodes.new("ShaderNodeTexImage"); i.image=bpy.data.images.load(f); n.links.new(i.outputs[0],bs.inputs[0])
            if al or nm.startswith(("tree_","crop_")): n.links.new(i.outputs[1],bs.inputs["Alpha"])
        except Exception as e: print("TEX",tx,e)
    else: print("no tex",nm,tx)
    MT[nm]=b; return b
for fn in FILES:
    m,T,M=head(fn); G={}; trees=0
    for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(fn):
        if not rend or mt=="tree_collision" or lod[0]>0: continue
        if "FAR" in nm and fn!=FILES[-1] and not os.environ.get("FARALL"): continue          # the merge cuts the other regions' distant hills here
        d=np.hypot(Q[:,0]-bs[0],Q[:,1]+bs[2]).min()-bs[3]
        if d>R and not ("FAR" in nm and d<4000): continue
        V=kn5r.xyz(A); t=V[I.astype(np.int64)].mean(1); k=np.min(np.hypot(t[:,None,0]-Q[None,:,0],t[:,None,1]-Q[None,:,1]),1)<(4000 if "FAR" in nm else R)
        if not k.any(): continue
        F=I[k].astype(np.int64); u,inv=np.unique(F,return_inverse=True); V=V[u]; F=inv.reshape(-1,3); uv=np.array(A[u,6:8]); uv[:,1]=1-uv[:,1] if os.environ.get("FLIP","1")=="1" else uv[:,1]
        if re.match(r"^\d+ROAD",nm) or mt.startswith("terrain"): roads.append((bool(re.match(r"^\d+ROAD",nm)),V,F))
        G.setdefault(mt,[]).append((V,F,uv))
    for mt,L in G.items():
        o=0; VV=[];FF=[];UU=[]
        for V,F,uv in L: VV.append(V); FF.append(F+o); UU.append(uv); o+=len(V)
        V,F,uv=np.vstack(VV),np.vstack(FF),np.vstack(UU); me=bpy.data.meshes.new(mt); me.vertices.add(len(V)); me.vertices.foreach_set("co",V.ravel()); me.loops.add(F.size); me.loops.foreach_set("vertex_index",F.ravel().astype(np.int32)); me.polygons.add(len(F)); me.polygons.foreach_set("loop_start",np.arange(0,F.size,3)); me.update(calc_edges=True)
        l=me.uv_layers.new(); l.data.foreach_set("uv",uv[F.ravel()].astype(np.float32).ravel()); me.materials.append(mat(mt,m,T,M)); ob=bpy.data.objects.new(mt,me); sc.collection.objects.link(ob)
    print(fn,len(G),flush=True)
RP=np.vstack([V[F].mean(1) for r,V,F in roads if r]+[V for r,V,F in roads if r]); GP=np.vstack([V for r,V,F in roads if not r]+[RP])
def z(P,x,y,r=6):
    d=np.hypot(P[:,0]-x,P[:,1]-y); i=np.argsort(d)[:6]; return float(np.median(P[i,2]))
s=bpy.data.lights.new("s","SUN"); s.energy=3.5; so=bpy.data.objects.new("s",s); so.rotation_euler=(.8,.2,.5); sc.collection.objects.link(so)
w=bpy.data.worlds.new("w"); sc.world=w; w.use_nodes=True; b=w.node_tree.nodes["Background"].inputs; b[0].default_value=(.55,.68,.9,1); b[1].default_value=.8
c=bpy.data.cameras.new("c"); c.clip_end=9000; co=bpy.data.objects.new("c",c); sc.collection.objects.link(co); sc.camera=co
sc.render.engine=[e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items if 'EEVEE' in e.identifier][0]; sc.render.resolution_x=1120; sc.render.resolution_y=630; sc.render.image_settings.file_format='JPEG'
for k,v in VW.items():
    x,y,how=v[0],v[1],v[2]; c.lens=24
    if how[0]=="road":
        P=RP[np.hypot(RP[:,0]-x,RP[:,1]-y)<60]; q=P-P.mean(0); _,_,e=np.linalg.svd(q[:,:2],full_matrices=False); e=e[0]*(1 if how[1]>0 else -1)
        a=np.array([x,y])-e*abs(how[1]); i=np.argmin(np.hypot(P[:,0]-a[0],P[:,1]-a[1])); p=P[i]; p=(p[0],p[1],p[2]+how[2]); t=(x,y,z(RP,x,y)+.3)
    else:
        _,dx,dy,h,tz,c.lens=how; p=(x+dx,y+dy,z(GP,x+dx,y+dy)+h); t=(x,y,z(GP,x,y)+tz)
    co.location=p; co.rotation_euler=(Vector(t)-Vector(p)).to_track_quat('-Z','Y').to_euler(); sc.render.filepath=OUT+k+".jpg"; bpy.ops.render.render(write_still=True); print("view",k,[round(a,1) for a in p],flush=True)
