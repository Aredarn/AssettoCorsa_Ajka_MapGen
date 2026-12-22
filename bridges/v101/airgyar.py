"""looking only: aerial photo of the power plant / Gyár utca crossing with OSM drawn on (not used in the track)"""
import sys,json; sys.path.insert(0,'.'); import numpy as np
from pyproj import Transformer; from PIL import Image,ImageDraw; from aerial import Aerial
T=Transformer.from_crs(32633,4326,always_xy=True); tr=Transformer.from_crs(4326,32633,always_xy=True)
x0,y0,x1,y1=[float(v) for v in sys.argv[2].split(",")]
A=Aerial(lambda x,y:T.transform(np.asarray(x)+689700,np.asarray(y)+5220500),"cache_ajka")
img,px=A.patch(x0,y0,x1,y1); im=Image.fromarray(img); s=1100/im.size[0]; im=im.resize((1100,int(im.size[1]*s))); d=ImageDraw.Draw(im)
E=json.load(open("cache_ajka/osm_area.json"))["elements"]
for e in E:
    t=e.get("tags",{}); g=[q for q in (e.get("geometry") or []) if q]
    if e["type"]!="way" or len(g)<2: continue
    X,Y=tr.transform([q["lon"] for q in g],[q["lat"] for q in g]); X=np.array(X)-689700; Y=np.array(Y)-5220500
    if X.max()<x0 or X.min()>x1 or Y.max()<y0 or Y.min()>y1: continue
    c=(255,60,60) if "building" in t else (60,160,255) if "highway" in t else (255,255,0) if "railway" in t else (255,0,255) if "power" in t else (0,255,120) if "landuse" in t or "man_made" in t else None
    if c is None: continue
    u,v=px(X,Y); d.line([(float(a*s),float(b*s)) for a,b in zip(u,v)],fill=c,width=2)
for e in E:
    if e["type"]=="node" and e.get("tags",{}).get("railway")=="level_crossing":
        X,Y=tr.transform(e["lon"],e["lat"]); u,v=px(np.array([X-689700]),np.array([Y-5220500])); d.ellipse([u[0]*s-5,v[0]*s-5,u[0]*s+5,v[0]*s+5],outline=(255,255,255),width=2)
im.save(sys.argv[1]); print(im.size)
