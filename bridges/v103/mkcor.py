"""veszprem_corridor.json for v103: the whole town (circles) and every road that had no asphalt (lines). From v102's (cache_veszprem/v102/)"""
import json,sys,numpy as np; sys.path[:0]=['bridges/v102','bridges','vendor']; from lidprof import osm,ll,OX,OY
c=json.load(open('cache_veszprem/v102/veszprem_corridor.json',encoding='utf8')); R=json.load(open('bridges/v103/miss.json')); W=osm('cache_veszprem/v102/osm_area.json'); E={e['id']:e for e in json.load(open('cache_veszprem/v102/osm_area.json',encoding='utf8'))['elements'] if e.get('type')=='way'}
CI=[(31000,-400,3050),(34350,2500,750),(30300,2450,480),(32100,-3000,430)]
for x,y,r in CI: lo,la=ll.transform(x+OX,y+OY); c['circles'].append([round(lo,5),round(la,5),float(r)])
have=set(c['ids']); n=km=0; skip=[]; out=[]
for i,cl,nm,m,q in R:
    t,P=W[i]
    if i in have or cl=='service': continue
    if all((np.hypot(P[:,0]-x,P[:,1]-y)<r).all()==False for x,y,r in CI) is False: continue
    if t.get('access') in ('private','no','military') and cl in('unclassified','residential'): skip.append((i,nm)); continue
    s_=np.r_[0,np.cumsum(np.hypot(*np.diff(P,axis=0).T))]; g_=np.arange(0,s_[-1],20.); X=np.c_[np.interp(g_,s_,P[:,0]),np.interp(g_,s_,P[:,1])]      # (what lies outside the looked-at box is not known to be missing)
    if i!=249633810 and ((X[:,0]>26900)&(X[:,0]<36000)&(X[:,1]>-5150)&(X[:,1]<6150)).mean()<.7: out.append((i,nm)); continue
    if (P[:,0]>36100).any(): P=P[P[:,0]<36100]
    if len(P)<2: continue
    L=np.hypot(*np.diff(P,axis=0).T).sum()/1000
    g=[p for p in E[i]['geometry'] if p]; c['lines'].append([[p['lon'],p['lat']] for p in g]); c['ids'].append(i); n+=1; km+=L
c['note']+=' v103: circles over the whole town, Jutas and the north-east link, every road without asphalt (bridges/v103/mkcor.py).'
json.dump(c,open('cache_veszprem/veszprem_corridor.json','w',encoding='utf8'),ensure_ascii=False); print('lines added',n,'%.1f km'%km,'circles',len(c['circles']),'private left out',skip,'outside the box',out)
for i,cl,nm,m,q in R:
    if cl!='service' and not any(((np.hypot(np.array(q)[:,0]-x,np.array(q)[:,1]-y)<r).all()) for x,y,r in CI) and len(q)>40: print(i,cl,nm,len(q)*8,'m',q[0],q[-1],{k:v for k,v in W[i][0].items() if k in('access','surface','tracktype','motor_vehicle')})
