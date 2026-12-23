"""scount.py <region>: straight 200 m pieces of the OSM lines that our aerial shift turns into an S (both sides > 0.5 m), old method against new"""
import os,sys,json,numpy as np; os.environ['TRACK']=sys.argv[1]; sys.path[:0]=['.','bridges/v102','bridges','vendor']
import trackcfg as TC, streets as ST, mainroads as MR, road_heights as RH
from pyproj import Transformer
T=Transformer.from_crs(4326,32633,always_xy=True)
def loc(lo,la): x,y=T.transform(np.asarray(lo),np.asarray(la)); return np.asarray(x)-689700.,np.asarray(y)-5220500.
E=[];seen=set()
for f in ('loop_osm.json','osm_area.json','town_osm.json'):
    p=TC.CACHE+'/'+f
    if os.path.exists(p):
        for e in json.load(open(p,encoding='utf8'))['elements']:
            if e.get('type')=='way' and e['id'] not in seen and (e.get('tags')or{}).get('highway'): seen.add(e['id']); E.append(e)
W={e['id']:(e['tags'],np.c_[loc([p['lon'] for p in e['geometry'] if p],[p['lat'] for p in e['geometry'] if p])]) for e in E if e.get('geometry') and e['tags']['highway'] in ('primary','secondary','tertiary','unclassified','residential') and len(e['geometry'])>1 and e['tags'].get('junction')!='roundabout'}
CH=RH._chains(W); C=[]
for seq in CH:
    L=np.vstack([W[i][1][::-1] if r else W[i][1] for i,r in seq]); L=L[np.r_[True,np.hypot(*np.diff(L,axis=0).T)>.05]]; s=np.r_[0,np.cumsum(np.hypot(*np.diff(L,axis=0).T))]
    if s[-1]>=200: g=np.arange(0,s[-1],10.); C.append((W[seq[0][0]][0],np.c_[np.interp(g,s,L[:,0]),np.interp(g,s,L[:,1])]))
def swing(q):
    e=q[-1]-q[0]; o=((q-q[0])@np.array([-e[1],e[0]]))/max(np.hypot(*e),1e-9); return max(o.max(),0),max(-o.min(),0)
km=0
for name,on in (('old',False),('new',True)):
    MR.on=lambda:on
    D,wd=ST._aerial_fix(E,loc,log=lambda *a:print('  ',*a)); n,R=0,[]
    for t,G in C:
        X=G+D(G); i=0
        while i<len(G)-20:
            a=swing(G[i:i+21])
            if np.hypot(*(G[i+20]-G[i]))>198.5 and max(a)<.4:
                n+=1; b=swing(X[i:i+21])
                if min(b)>.5 or max(b)>1.0: R.append((max(b),min(b),t.get('ref') or t.get('name') or t['highway'],*G[i+10])); i+=12
            i+=4
    print(sys.argv[1],name,'straight windows',n,'bent by the shift:',len(R)); R.sort(key=lambda r:-r[0]); [print('     %.1f / %.1f m  %s (%.0f,%.0f)'%r) for r in R[:8]]
