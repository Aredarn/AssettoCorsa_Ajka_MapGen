"""extent of the Veszprem data and which roads of the town the corridor leaves out"""
import sys,json,collections,numpy as np; sys.path[:0]=['bridges/v102','bridges','vendor']; from lidprof import osm,Transformer,OX,OY
T=Transformer.from_crs(4326,32633,always_xy=True)
for f in ('osm_area.json','town_osm.json','loop_osm.json','landuse.json','ms_buildings_area.json','railway_osm.json'):
    try: d=json.load(open('cache_veszprem/'+f,encoding='utf8'))
    except Exception as e: print(f,e); continue
    P=[(p['lon'],p['lat']) for e in d.get('elements',[]) for p in (e.get('geometry') or [e] if e.get('type')!='relation' else []) if p and 'lon' in p]
    if P: a=np.array(P); x,y=T.transform(a[:,0],a[:,1]); x=np.array(x)-OX; y=np.array(y)-OY; print(f,len(d['elements']),'x %.0f..%.0f y %.0f..%.0f'%(*np.percentile(x,[.5,99.5]),*np.percentile(y,[.5,99.5])))
c=json.load(open('cache_veszprem/veszprem_corridor.json')); print(type(c),{k:(len(v) if hasattr(v,'__len__') else v) for k,v in c.items()} if isinstance(c,dict) else len(c)); print(str(c.get('circles'))[:400]); g=c.get('geojson') or {}; print(str(g)[:300])
r=np.array(json.load(open('cache_veszprem/route.json'))); x,y=T.transform(r[:,0],r[:,1]); print('route',len(r),'x %.0f..%.0f y %.0f..%.0f'%(min(x)-OX,max(x)-OX,min(y)-OY,max(y)-OY))
