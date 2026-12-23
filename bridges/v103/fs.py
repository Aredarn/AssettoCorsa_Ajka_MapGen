import os,sys; os.environ['TRACK']='veszprem'; sys.path[:0]=['.','vendor','bridges/v102','bridges']; import trackcfg as TC, json, numpy as np
from lidprof import Transformer,OX,OY,ll
T=Transformer.from_crs(4326,32633,always_xy=True); f=TC.T['fuel_stations']; print(type(f),len(f))
for s in f:
    d=s if isinstance(s,dict) else vars(s); 
    k=[q for q in d if q in('lat','lon','at','pos','c','ll')]; la,lo=None,None
    if 'lat' in d: la,lo=d['lat'],d['lon']
    elif k: v=d[k[0]]; la,lo=(v if v[0]>40 else v[::-1])
    if la is None: print(list(d)[:20]); break
    x,y=T.transform(lo,la); x-=OX; y-=OY
    if abs(x-32460)<120 and abs(y+204)<120: print(round(x),round(y),{a:b for a,b in d.items()})
