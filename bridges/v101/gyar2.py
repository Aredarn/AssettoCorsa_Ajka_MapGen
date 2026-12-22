import json,pyproj,numpy as np,collections
tr=pyproj.Transformer.from_crs(4326,32633,always_xy=True)
E=json.load(open("cache_ajka/osm_area.json"))["elements"]
def xy(g): g=[q for q in g if q]; x,y=tr.transform([q["lon"] for q in g],[q["lat"] for q in g]); return np.c_[np.array(x)-689700,np.array(y)-5220500]
G=[xy(e["geometry"]) for e in E if e["type"]=="way" and e.get("tags",{}).get("name")=="Gyár utca"]
rails=[(e,xy(e["geometry"])) for e in E if e["type"]=="way" and e.get("tags",{}).get("railway") and e.get("geometry")]
# intersections of Gyár utca with rails
def segx(a,b,c,d):
    r=b-a; s=d-c; den=r[0]*s[1]-r[1]*s[0]
    if abs(den)<1e-9: return None
    t=((c-a)[0]*s[1]-(c-a)[1]*s[0])/den; u=((c-a)[0]*r[1]-(c-a)[1]*r[0])/den
    return a+t*r if 0<=t<=1 and 0<=u<=1 else None
for P in G:
    for e,R in rails:
        for i in range(len(P)-1):
            for j in range(len(R)-1):
                q=segx(P[i],P[i+1],R[j],R[j+1])
                if q is not None: print("Gyár utca x rail",e["id"],e["tags"].get("railway"),e["tags"].get("service",""),q.round(1))
C=np.array([4700.,-1130.])
cnt=collections.Counter()
for e in E:
    g=e.get("geometry") or ([e] if "lat" in e else [])
    if not g: continue
    P=xy(g); d=np.hypot(*(P-C).T).min()
    if d<350:
        t=e.get("tags",{}); k=[f"{a}={t[a]}" for a in ("building","man_made","landuse","power","railway","highway","barrier","amenity","industrial","surface") if a in t]
        if k: cnt[" ".join(k)]+=1
for k,v in cnt.most_common(60): print(v,k)
