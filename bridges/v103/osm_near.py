import json,sys,numpy as np,pyproj
T=pyproj.Transformer.from_crs(4326,32633,always_xy=True); r=sys.argv[1]; x,y,R=map(float,sys.argv[2:5]); D=json.load(open('cache_%s/osm_area.json'%r,encoding='utf8'))['elements']; N={e['id']:(e['lon'],e['lat']) for e in D if e['type']=='node'}
for e in D:
    if e['type']=='node': g=[(e['lon'],e['lat'])]
    else: g=[(p['lon'],p['lat']) for p in e.get('geometry') or [] if p] or [N[n] for n in e.get('nodes',()) if n in N]
    if not g or not e.get('tags'): continue
    X,Y=T.transform(*zip(*g)); d=np.hypot(np.array(X)-689700-x,np.array(Y)-5220500-y).min()
    if d<R: print(e['type'],e['id'],round(float(d),1),e['tags'])
