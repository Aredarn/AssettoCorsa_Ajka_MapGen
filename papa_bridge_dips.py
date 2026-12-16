"""mapped bridges and culverts on the route: what the DTM and the filtered profiles do there"""
import ast, json, numpy as np
from pyproj import Transformer
exec(open("papa_lambda.py", encoding="utf-8").read().split("m = (s >=")[0])
T=Transformer.from_crs(4326,32633,always_xy=True)
r=json.load(open("cache_papa/route.json")); r=r if isinstance(r,list) else r.get("coords") or r.get("points")
P=np.array(r,float)[:,:2]
if P[:,0].mean()>40: P=P[:,::-1]
X,Y=T.transform(P[:,0],P[:,1]); C=np.c_[X,Y]; S=np.r_[0,np.cumsum(np.hypot(*np.diff(C,axis=0).T))]; print("route length",S[-1],"profile",s[-1])
Cx=np.interp(s,S*(s[-1]/S[-1]),X); Cy=np.interp(s,S*(s[-1]/S[-1]),Y)
a=ns["l1_trend_closed"](z,s,L,500.,pre_sigma_m=20.); b=ns["l1_trend_closed"](z,s,L,25.,pre_sigma_m=20.)
W=json.load(open("cache_papa/osm_area.json",encoding="utf-8"))["elements"]; seen=[]
for e in W:
    t=e.get("tags",{}); g=e.get("geometry")
    if e["type"]!="way" or not g or t.get("bridge") in (None,"no") or "highway" not in t: continue
    x,y=T.transform([q["lon"] for q in g],[q["lat"] for q in g]); mx,my=np.mean(x),np.mean(y)
    d=np.hypot(Cx-mx,Cy-my); i=int(d.argmin())
    if d[i]<8 and 1500<=s[i]<=50100: seen.append((s[i]/1000,e["id"],t.get("ref") or t.get("name"),round(np.hypot(x[-1]-x[0],y[-1]-y[0])),i))
for km,id_,nm,ln,i in sorted(seen):
    q=slice(max(i-8,0),i+9); base=np.interp(s[i],[s[i-8],s[i+8]],[z[i-8],z[i+8]])
    print("km %.2f way %d %s len %d m | DTM dip below the 80 m chord %.2f | lambda500-DTM %+.2f lambda25-DTM %+.2f | l25 dip %.2f"%(km,id_,nm,ln,base-z[i],a[i]-z[i],b[i]-z[i],np.interp(s[i],[s[i-8],s[i+8]],[b[i-8],b[i+8]])-b[i]))
i=np.where((s>1500)&(s<50100))[0]; D=np.array([np.interp(s[k],[s[k-8],s[k+8]],[b[k-8],b[k+8]])-b[k] for k in i]); o=np.argsort(-D); pk=[]
for k in o:
    if all(abs(i[k]-p)>30 for p in pk): pk.append(i[k]); print("sag in l25 at km %.2f: %.2f m (DTM chord dip %.2f)"%(s[i[k]]/1000,D[k],np.interp(s[i[k]],[s[i[k]-8],s[i[k]+8]],[z[i[k]-8],z[i[k]+8]])-z[i[k]]))
    if len(pk)==12: break
