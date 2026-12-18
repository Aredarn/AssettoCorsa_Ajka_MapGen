"""v100_union.py <region> <from cache dir> - adds another cache's OSM elements to cache_<region>/osm_area.json (union by type + id).
(osm_api.extend() takes the whole box of a route as covered although only the tiles along the route were downloaded.)"""
import json,sys,os
H=os.path.dirname(os.path.abspath(__file__)); A=os.path.join(H,"cache_"+sys.argv[1],"osm_area.json"); a=json.load(open(A,encoding="utf-8")); b=json.load(open(os.path.join(H,sys.argv[2],"osm_area.json"),encoding="utf-8"))
K={(e["type"],e["id"]):i for i,e in enumerate(a["elements"])}; n=u=0
for e in b["elements"]:
    k=(e["type"],e["id"])
    if k not in K: K[k]=len(a["elements"]); a["elements"].append(e); n+=1
    elif e["type"]=="way" and len(e.get("geometry",[]))>len(a["elements"][K[k]].get("geometry",[])): a["elements"][K[k]]=e; u+=1
    elif e["type"]=="relation":
        o=a["elements"][K[k]]; h={m["ref"] for m in o["members"]}; m=[q for q in e["members"] if q["ref"] not in h]
        if m: o["members"]+=m; u+=1
x,y=a["bbox"],b["bbox"]; a["bbox"]=[min(x[0],y[0]),min(x[1],y[1]),max(x[2],y[2]),max(x[3],y[3])]; a["covered"]=(a.get("covered") or [x])+(b.get("covered") or [y])
json.dump(a,open(A,"w",encoding="utf-8")); print(len(b["elements"]),"read,",n,"new,",u,"completed, now",len(a["elements"]),a["bbox"])
for e in a["elements"]:
    t=e.get("tags") or {}
    if t.get("highway")=="speed_camera": print("camera",e.get("lat"),e.get("lon"),t)
