"""what the four region kn5s are made of (MB by kind), their road km and ground km2: the base of the v100 size estimate"""
import sys,re,json,os,numpy as np; H=os.path.dirname(os.path.abspath(__file__)); os.chdir(H); sys.path[:0]=[H,H+'/bridges']
import kn5r,mmap
from kn5r import U,st
M="out_merged/ajka_bakony/"; out={}; tx={}
def kind(nm,mt):
    if re.match(r"^\d+ROAD",nm): return "road"
    if "FAR" in nm: return "far hills"
    if mt.startswith("terrain") or re.match(r"^\d+(GRASS|SAND)",nm) or nm.startswith("TERRAIN"): return "ground"
    if mt.startswith("tree") or "TREE" in nm: return "trees"
    if mt.startswith("crop"): return "crops"
    if re.search("BLD|ROOF|WIN|PLASTER|DOOR|HOUSE|FACADE|CHIM",nm): return "buildings"
    return "other details"
for k,f in dict(ajka="ajka_devecser",ext="ajka_ext",bak="bakony_region",papa="papa_region").items():
    p=M+f+"_scenery.kn5"; fh=open(p,"rb"); m=mmap.mmap(fh.fileno(),0,access=mmap.ACCESS_READ); v=U(m,6); q=10+(4 if v>5 else 0); n=U(m,q); q+=4; t=0
    for _ in range(n): q+=4; a,q=st(m,q); s=U(m,q); t+=s; tx.setdefault(a,{})[k]=s; q+=4+s
    K={}; g=set()
    for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(p):
        K[kind(nm,mt)]=K.get(kind(nm,mt),0)+A.nbytes+I.size*2
        if kind(nm,mt)=="ground": g|=set(map(tuple,np.unique(np.floor(kn5r.xyz(A)[:,:2]/50).astype(int),axis=0).tolist()))
    R=np.load("bridges/v99/tour/roads.npz"); c=len(np.unique(np.floor(R[k][:,:2]/20).astype(int),axis=0))*20/1000/1.25
    out[k]=dict(file=os.path.getsize(p)/1e6,textures=t/1e6,n_tex=n,road_km=round(c,1),ground_km2=round(len(g)*.0025,1),**{a:round(b/1e6,1) for a,b in sorted(K.items())}); print(k,out[k],flush=True)
al=sum(sum(d.values()) for d in tx.values())/1e6; un=sum(max(d.values()) for d in tx.values())/1e6; print("textures all %.0f MB, each once %.0f MB"%(al,un)); json.dump(out,open("cache_v100/sizes.json","w"))
