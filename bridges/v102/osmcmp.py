"""osmcmp.py: road 8 / 77 / 73 / 830 / 82 round Veszprem: today's OSM against the copy the build reads (tags, geometry), and the ring's ways in driving order"""
import json,sys,numpy as np; sys.path[:0]=['vendor']
from pyproj import Transformer; T=Transformer.from_crs(4326,32633,always_xy=True)
def load(f):
    W={}
    for e in json.load(open(f,encoding='utf8'))['elements']:
        if e.get('type')=='way' and (e.get('tags')or{}).get('highway') and e.get('geometry'):
            g=[p for p in e['geometry'] if p]; x,y=T.transform([p['lon'] for p in g],[p['lat'] for p in g]); W[e['id']]=(e['tags'],np.c_[np.array(x)-689700,np.array(y)-5220500],e.get('timestamp'))
    return W
A=load('cache_veszprem/osm_area.json'); B=load('cache_v102/ring_now.json')
M=('motorway','trunk','primary','secondary','trunk_link','primary_link','secondary_link','tertiary','motorway_link')
K=('highway','ref','lanes','oneway','turn:lanes','lanes:forward','lanes:backward','bridge','maxspeed','name','width')
box=lambda P:(P[:,0].max()>27000)&(P[:,0].min()<34500)&(P[:,1].max()>-4000)&(P[:,1].min()<2500)
new=[i for i in B if i not in A and B[i][0]['highway'] in M and box(B[i][1])]; gone=[i for i in A if i not in B and A[i][0]['highway'] in M and box(A[i][1]) and 27500<A[i][1][:,0].mean()<34200 and -3200<A[i][1][:,1].mean()<1100]
print('main ways new',len(new),'gone',len(gone))
for i in new: t,P,s=B[i]; print('  new',i,s,{k:t[k] for k in K if k in t},P[0].round().tolist(),P[-1].round().tolist())
for i in gone: t,P,s=A[i]; print('  gone',i,{k:t[k] for k in K if k in t},P[0].round().tolist(),P[-1].round().tolist())
for i in B:
    if i in A and B[i][0]['highway'] in M:
        d={k:(A[i][0].get(k),B[i][0].get(k)) for k in K if A[i][0].get(k)!=B[i][0].get(k)}; g=len(A[i][1])!=len(B[i][1]) or abs(A[i][1]-B[i][1]).max()>0.5
        if d or g: print('  changed',i,B[i][2],d,'geometry' if g else '')
print('construction / proposed:',[(i,B[i][0].get('construction') or B[i][0].get('proposed'),B[i][0].get('name'),B[i][1][0].round().tolist()) for i in B if B[i][0]['highway'] in('construction','proposed')])
print('--- road 8 one-way / two-way pieces')
for i,(t,P,s) in sorted(B.items(),key=lambda q:q[1][1][0][0]):
    if t.get('ref') in('8','8;77','77') and t['highway'] in('primary','trunk') and box(P): print(i,s[:10],t['highway'],t.get('ref'),'lanes',t.get('lanes'),'f/b',t.get('lanes:forward'),t.get('lanes:backward'),'ow',t.get('oneway'),'turn',t.get('turn:lanes'),t.get('turn:lanes:forward'),t.get('turn:lanes:backward'),P[0].round().tolist(),P[-1].round().tolist(),'%.0f m'%np.hypot(*np.diff(P,axis=0).T).sum())
