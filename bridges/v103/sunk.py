import sys; sys.path[:0]=['bridges/v102','bridges','vendor']
import numpy as np, pyproj, json
from lidprof import osm,lidar,along
T=pyproj.Transformer.from_crs(32633,4326,always_xy=True)
for reg,rail,road in (('ajka',180456407,180456384),('ajka',270124046,119686980),('ajka',424764399,98861840)):
    D=json.load(open('cache_%s/osm_area.json'%reg,encoding='utf8')); E=D['elements'] if isinstance(D,dict) else D; N={e['id']:(e['lon'],e['lat']) for e in E if e['type']=='node'}; Q=pyproj.Transformer.from_crs(4326,32633,always_xy=True)
    def g(i):
        for e in E:
            if e['type']=='way' and e['id']==i:
                G=[(p['lon'],p['lat']) for p in e['geometry']] if 'geometry' in e else [N[n] for n in e['nodes'] if n in N]; X,Y=Q.transform(*zip(*G)); return e.get('tags'),np.c_[X,Y]-(689700,5220500)
    r=g(rail); w=g(road)
    if not r or not w: print(rail,road,'missing',bool(r),bool(w)); continue
    _,a=along(r[1],2.); _,b=along(w[1],2.); d=np.hypot(a[:,None,0]-b[None,:,0],a[:,None,1]-b[None,:,1]); i,j=np.unravel_index(d.argmin(),d.shape); c=b[j]; dr=a[-1]-a[0]
    print(rail,road,w[0].get('ref'),w[0].get('name'),w[0].get('highway'),'crossing (%.0f,%.0f)'%tuple(c),'rail/bridge dir',np.round(dr/np.hypot(*dr),2),'len %.0f'%np.hypot(*dr)); 
    for o in (-120,-60,0,60,120):
        k=np.clip(j+o//2,0,len(b)-1); la,lo=T.transform(b[k][0]+689700,b[k][1]+5220500)[::-1]; print('   %+4d m (%.0f,%.0f) ground %.1f  %.6f,%.6f'%(o,*b[k],lidar(b[k:k+1])[0],la,lo))
