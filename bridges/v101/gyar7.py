import json,pyproj,numpy as np
tr=pyproj.Transformer.from_crs(4326,32633,always_xy=True)
E=json.load(open("cache_ajka/osm_area.json"))["elements"]
def loc(lon,lat):
    x,y=tr.transform(lon,lat); return np.c_[np.atleast_1d(x)-689700,np.atleast_1d(y)-5220500]
for e in E:
    t=e.get("tags",{})
    if e["type"]=="node" and t.get("power") in ("portal","transformer","tower","pole","switch","busbar") :
        p=loc(e["lon"],e["lat"])[0]
        if 4550<p[0]<4820 and -1480<p[1]<-1270: print("node",e["id"],p.round(1),t)
    if e["type"]=="way" and t.get("power") in ("line","busbar","bay","minor_line","cable"):
        g=[q for q in e.get("geometry") or [] if q]; P=loc([q["lon"] for q in g],[q["lat"] for q in g])
        ins=((P[:,0]>4550)&(P[:,0]<4820)&(P[:,1]>-1480)&(P[:,1]<-1270))
        if ins.any(): print("way",e["id"],t.get("power"),t.get("voltage"),len(P),P[ins].round(0).tolist()[:6])
    if e["id"]==320532045:
        g=[q for q in e.get("geometry") or [] if q]; print("SUB",loc([q["lon"] for q in g],[q["lat"] for q in g]).round(1).tolist())
M=json.load(open("cache_ajka/ms_buildings_area.json"))["elements"]
for e in M:
    if e["id"] in (-1000057,-1001610,-1001190,-1001778,-1002248,-1000224,-1002183,-1002760,-1000695):
        g=[q for q in e.get("geometry") or [] if q]; print("MS",e["id"],loc([q["lon"] for q in g],[q["lat"] for q in g]).round(1).tolist())
