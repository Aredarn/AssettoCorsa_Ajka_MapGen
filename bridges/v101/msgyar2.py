import json,numpy as np,pyproj
from PIL import Image,ImageDraw
import sys; sys.path.insert(0,'.'); from aerial import Aerial
T=pyproj.Transformer.from_crs(32633,4326,always_xy=True); tr=pyproj.Transformer.from_crs(4326,32633,always_xy=True)
x0,y0,x1,y1=4300,-1700,4950,-1000
A=Aerial(lambda x,y:T.transform(np.asarray(x)+689700,np.asarray(y)+5220500),"cache_ajka")
img,px=A.patch(x0,y0,x1,y1); im=Image.fromarray(img); s=1100/im.size[0]; im=im.resize((1100,int(im.size[1]*s))); d=ImageDraw.Draw(im)
n=0
for f in ("ms_buildings_area.json","ms_buildings_add.json"):
    for e in json.load(open("cache_ajka/"+f))["elements"]:
        g=e.get("geometry") or []
        X,Y=tr.transform([q["lon"] for q in g],[q["lat"] for q in g]); X=np.array(X)-689700; Y=np.array(Y)-5220500
        if X.max()<x0 or X.min()>x1 or Y.max()<y0 or Y.min()>y1: continue
        u,v=px(X,Y); d.line([(float(a*s),float(b*s)) for a,b in zip(u,v)],fill=(255,140,0) if "add" in f else (0,255,255),width=3); n+=1
for e in json.load(open("cache_ajka/ms_buildings_near.json")):
    R=np.array(e["ring"]); X,Y=tr.transform(R[:,0],R[:,1]); X=np.array(X)-689700; Y=np.array(Y)-5220500
    if X.max()<x0 or X.min()>x1 or Y.max()<y0 or Y.min()>y1: continue
    u,v=px(X,Y); d.line([(float(a*s),float(b*s)) for a,b in zip(u,v)],fill=(255,255,255),width=1); n+=1
im.save("bridges/v101/gyar_ms.jpg"); print(n)
