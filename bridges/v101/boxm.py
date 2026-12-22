"""small test builds with the real build code: TRACK=<region> BOX=x0,y0,x1,y1 BOXN=name blender -b --python bridges/v100b/box.py -- only what lies in the
box (local m) plus a 100 m band along the region's loop. Output out_boxtest/<BOXN>; nothing is written into cache_* (redirected)."""
import os,sys,builtins
H="G:/SteamLibrary/steamapps/common/Blender/bakony_ac"; sys.path.insert(0,H)
BX=[[float(v) for v in b.split(",")] for b in os.environ["BOX"].split(";")]; OUT=H+"/out_boxtest/"+os.environ["BOXN"]; os.makedirs(OUT+"/cache",exist_ok=True)
import numpy as np
import trackcfg as TC
TC.OUT=OUT; TC.T["terrain_radius"]=100.0; TC.T["footprint_out"]=False
for k in ("defer_to","fit_to","seam","backdrop_cut","backdrop_km","touge","sprints"): TC.T.pop(k,None)
_o=builtins.open
def op(f,mode="r",*a,**k):
    if isinstance(f,(str,os.PathLike)) and any(c in mode for c in "wax+") and "cache_" in str(f).replace("\\","/"): f=OUT+"/cache/"+os.path.basename(str(f))
    return _o(f,mode,*a,**k)
builtins.open=op
for n in ("savez","savez_compressed"):
    g=getattr(np,n)
    def w(f,*a,_g=g,**k): return _g(OUT+"/cache/"+os.path.basename(f) if isinstance(f,str) and "cache_" in f else f,*a,**k)
    setattr(np,n,w)
import build_track as BT
from pyproj import Transformer
_t=Transformer.from_crs(32633,4326,always_xy=True); LB=[]
for x0,y0,x1,y1 in BX:
    ll=_t.transform([689700+v for v in (x0-150,x1+150,x0-150,x1+150)],[5220500+v for v in (y0-150,y0-150,y1+150,y1+150)]); LB.append((min(ll[0]),max(ll[0]),min(ll[1]),max(ll[1])))
_l=BT.load_json
def lj(p):
    d=_l(p)
    if isinstance(d,dict) and isinstance(d.get("elements"),list):
        def ok(e):
            g=[q for q in (e.get("geometry") or ([e] if "lat" in e else [])) if q]
            if not g: return e.get("type")=="relation"
            X=[q["lon"] for q in g]; Y=[q["lat"] for q in g]
            return any(min(X)<a1 and max(X)>a0 and min(Y)<b1 and max(Y)>b0 for a0,a1,b0,b1 in LB)
        d=dict(d,elements=[e for e in d["elements"] if ok(e)])
    return d
BT.load_json=lj
def reg(*a,**k):
    def ins(P):
        P=np.asarray(P,float).reshape(-1,2); m=np.zeros(len(P),bool)
        for x0,y0,x1,y1 in BX: m|=(P[:,0]>x0)&(P[:,0]<x1)&(P[:,1]>y0)&(P[:,1]<y1)
        return m
    B=np.array(BX); return dict(inside=ins,bbox=(B[:,0].min(),B[:,1].min(),B[:,2].max(),B[:,3].max()))
BT.open_region=reg
BT.build()
