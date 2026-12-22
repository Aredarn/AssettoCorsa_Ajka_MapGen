import json,pyproj,numpy as np,sys
sys.path[:0]=['.']
import plant_yard as PY
tr=pyproj.Transformer.from_crs(4326,32633,always_xy=True)
E=json.load(open("cache_ajka/osm_area.json"))["elements"]
import matplotlib.path as mp
polys={k:mp.Path(np.asarray(v,float)) for k,v in dict(chip=PY.CHIP_YARD,apron=PY.APRON,gravel=PY.GRAVEL_YARD).items()}
for e in E:
    t=e.get("tags",{})
    if e["type"]!="way" or not (t.get("railway") or t.get("highway")): continue
    g=[q for q in e.get("geometry") or [] if q]
    x,y=tr.transform([q["lon"] for q in g],[q["lat"] for q in g]); P=np.c_[np.array(x)-689700,np.array(y)-5220500]
    L=np.r_[0,np.cumsum(np.hypot(*np.diff(P,axis=0).T))]; s=np.arange(0,L[-1],2.0)
    Q=np.c_[np.interp(s,L,P[:,0]),np.interp(s,L,P[:,1])]
    for k,pp in polys.items():
        # distance from polygon: inside or within 5 m
        ins=pp.contains_points(Q,radius=-10.0)|pp.contains_points(Q,radius=10.0)
        if ins.any(): print(k,e["id"],t.get("railway") or t.get("highway"),t.get("service"),Q[ins][[0,-1]].round(0).tolist(),int(ins.sum()))
