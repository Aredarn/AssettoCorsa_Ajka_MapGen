"""what stands in the arena area in OSM"""
import sys,json; sys.path[:0]=['bridges/v102','bridges','vendor']; import numpy as np; from lidprof import Transformer,OX,OY
T=Transformer.from_crs(4326,32633,always_xy=True)
for e in json.load(open('cache_veszprem/osm_area.json',encoding='utf8'))['elements']:
    t=e.get('tags') or {}
    if t.get('name') and e.get('geometry') and any(k in t for k in ('building','leisure','amenity','shop','landuse')):
        g=[p for p in e['geometry'] if p]; x,y=T.transform([p['lon'] for p in g],[p['lat'] for p in g]); x=np.array(x)-OX; y=np.array(y)-OY
        if 32500<x.mean()<33700 and -400<y.mean()<1300: print(round(x.mean()),round(y.mean()),'%.0fx%.0f'%(np.ptp(x),np.ptp(y)),{k:t[k] for k in t if k in('name','building','leisure','amenity','shop','height','building:levels')})
