"""ways_near.py x y R [region]: the OSM roads round a place, with their points (map x, y)"""
import json,sys,numpy as np,pyproj
T=pyproj.Transformer.from_crs(4326,32633,always_xy=True); x,y,R=map(float,sys.argv[1:4]); r=sys.argv[4] if len(sys.argv)>4 else 'veszprem'
D=json.load(open('cache_%s/osm_area.json'%r,encoding='utf8')); E=D['elements'] if isinstance(D,dict) else D; N={e['id']:(e['lon'],e['lat']) for e in E if e['type']=='node'}
for e in E:
    t=e.get('tags') or {}
    if e['type']!='way' or 'highway' not in t: continue
    g=[(p['lon'],p['lat']) for p in e['geometry']] if 'geometry' in e else [N[n] for n in e.get('nodes',()) if n in N]
    if len(g)<2: continue
    X,Y=T.transform(*zip(*g)); P=np.c_[np.array(X)-689700,np.array(Y)-5220500]; q=np.vstack([np.linspace(a,b,max(2,int(np.hypot(*(b-a))/2)+1)) for a,b in zip(P,P[1:])]); d=np.hypot(q[:,0]-x,q[:,1]-y)
    if d.min()<R: print(e['id'],t['highway'],t.get('ref',''),t.get('name',''),{k:t[k] for k in ('junction','oneway','lanes','layer','bridge','tunnel') if k in t},'min %.0f m'%d.min(),' '.join('(%.0f,%.0f)'%tuple(p) for p in P[:14]))
