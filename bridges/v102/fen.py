import json,glob,sys,os,numpy as np; sys.path[:0]=['bridges/v102','bridges']
from lidprof import *; from pyproj import Transformer
T=Transformer.from_crs(4326,32633,always_xy=True)
for f in glob.glob('cache_veszprem/osm*.json'):
    try: E=json.load(open(f,encoding='utf8')).get('elements') or []
    except Exception as e: print(f,e); continue
    for e in E:
        t=e.get('tags') or {}
        if e.get('type')=='way' and t.get('barrier') and e.get('geometry'):
            g=[p for p in e['geometry'] if p]; x,y=T.transform([p['lon'] for p in g],[p['lat'] for p in g]); x=np.array(x)-OX; y=np.array(y)-OY
            s=np.linspace(0,1,200); q=np.c_[np.interp(s,np.linspace(0,1,len(x)),x),np.interp(s,np.linspace(0,1,len(y)),y)]
            if min(np.hypot(*(q-(31960,-2395)).T).min(),np.hypot(*(q-(32160,-2150)).T).min())<60: print(os.path.basename(f),e['id'],t,len(g),'%.0f m'%np.hypot(np.diff(x),np.diff(y)).sum(),(round(x[0]),round(y[0])),(round(x[-1]),round(y[-1])))
