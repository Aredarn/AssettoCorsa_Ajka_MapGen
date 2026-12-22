"""mkring.py: cache_shared/dual_ring.json <- Veszprem's road 8 as dual carriageways, from OSM + LiDAR (dual.build), heights not under bridges:
  R1 the ring from where the road parts (31019, -2880) to the map's edge in the east; R2 the 700 m from the end of dual.json's corridor (27539, 793) through the
  Papai ut junction to where the two sides come together (27885, 318), laid over the last 750 m of that corridor so that nothing pinches at the joint"""
import sys,json,os,types,numpy as np; sys.path[:0]=['bridges/v102','.','bridges']
from lidprof import *; import dual
from pyproj import Transformer
src=open('dual.py',encoding='utf8').read(); assert src.count('1200.0')==2
D=types.ModuleType('dual400'); D.__file__=os.path.abspath('dual.py'); exec(compile(src.replace('1200.0','400.0'),'dual400','exec'),D.__dict__)
T=Transformer.from_crs(4326,32633,always_xy=True)
A=[e for e in json.load(open('cache_veszprem/osm_area.json',encoding='utf8'))['elements'] if e.get('type')=='way' and (e.get('tags')or{}).get('ref')=='8' and e.get('geometry')]
def loc(lon,lat): x,y=T.transform(lon,lat); return np.asarray(x)-OX,np.asarray(y)-OY
def xy(e): g=[p for p in e['geometry'] if p]; return np.c_[loc([p['lon'] for p in g],[p['lat'] for p in g])]
h=lambda Q: lidar(Q)+B
R1=dual.build([e for e in A if xy(e)[:,0].min()>30900 and xy(e)[:,0].max()<36500 and xy(e)[:,1].min()>-3000],loc,h)
ids={225999348,262672409,1010817473,97953363,212739770,1010817472,212739767,1010817471,888581865,1010817468,262672396,262672395,262672397,1010817469}
R2=D.build([e for e in A if e['id'] in ids],loc,h); assert len(R1)==1 and len(R2)==1,(len(R1),len(R2))
c=R2[0]; P=np.array(c['P']); s=dual._arc(P)
C1=json.load(open('cache_shared/dual.json'))[0]; Q=np.array(C1['P']); L=dual._arc(Q); q,d=dual._near(Q,P); inside=(q<L[-1]-1)&(d<12)
end=s[inside].max(); t=np.clip((end-s)/200.0,0,1); t=np.where(s<=end,t*t*(3-2*t),0.0)            # 1: dual.json's own line, 0: the new one
W1=np.c_[np.interp(q,L,Q[:,0]),np.interp(q,L,Q[:,1])]
P2=P+(W1-P)*t[:,None]; sep=np.array(c['sep'])*(1-t)+np.interp(q,L,C1['sep'])*t; z=np.array(c['z'])*(1-t)+np.interp(q,L,C1['z'])*t
side={k:v for k,v in c['ways'].items()}; assert side['225999348']==C1['ways'].get('225999348'),(side['225999348'],C1['ways'].get('225999348'))
c.update(P=P2.round(3).tolist(),sep=sep.round(3).tolist(),z=z.round(3).tolist())
print('joint: overlap to s %.0f, the lines %.2f m apart at most there, sep %.1f / %.1f, z %.2f / %.2f'%(end,d[inside].max(),np.interp(end,s,sep),C1['sep'][-1],np.interp(end,s,z),C1['z'][-1]),'meet',c['meet'])
for r in R1+R2:
    P=np.array(r['P']); u=np.array(r['sep']); print(len(P),P[0].round(),P[-1].round(),'sep',u.min(),np.median(u),u.max(),'meet',r['meet'],len(r['ways']),'ways, steepest %.1f %%'%(100*np.abs(np.gradient(np.array(r['z']),4.0)).max()))
json.dump(R1+R2,open('cache_shared/dual_ring.json','w'))
