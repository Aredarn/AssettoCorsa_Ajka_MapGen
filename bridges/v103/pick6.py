import sys,json,numpy as np; sys.path[:0]=['bridges/v102','bridges','vendor','.']; from lidprof import *; import paint_plan as PP
W={}
for k in ('ajka','ajka_ext','bakony2','papa','veszprem'):
    for i,v in osm('cache_%s/osm_area.json'%k).items(): W.setdefault(i,v)
def show(i):
    t,P=W[i]; s=np.r_[0,np.cumsum(np.hypot(*np.diff(P,axis=0).T))]; m=np.array([np.interp(s[-1]/2,s,P[:,0]),np.interp(s[-1]/2,s,P[:,1])]); lo,la=ll.transform(m[0]+OX,m[1]+OY)
    w=dict(id=i,cls=t['highway'],ref=t.get('ref',''),paint=t.get('lane_markings',''),smooth=t.get('smoothness',''),lanes_t=int(t['lanes']) if t.get('lanes','').isdigit() else 0); print(i,t['highway'],t.get('ref'),t.get('name'),'len %.0f'%s[-1],m.round(),'%.6f,%.6f'%(la,lo),'level',PP.level(w),'photo',PP._load()[0].get(i))
near=lambda x,y:min((i for i in W if W[i][0]['highway'] in('secondary','tertiary','residential','unclassified')),key=lambda i:np.hypot(W[i][1][:,0]-x,W[i][1][:,1]-y).min())
show(near(11790,4450)); show(near(11860,4430))
rg=np.random.default_rng(3); import collections; C=collections.defaultdict(list)
for i,(t,P) in W.items():
    L=np.hypot(*np.diff(P,axis=0).T).sum()
    if L<250: continue
    n=sum(c.isdigit() for c in t.get('ref','').split(';')[0]); c=t['highway']
    if c in('secondary','tertiary') and n==4: C['4 digits, no photo' if PP._load()[0].get(i) is None else '4 digits, photo'].append(i)
    if c=='tertiary' and n==5: C['5 digits'].append(i)
    if c=='tertiary' and n==0: C['tertiary, no number'].append(i)
    if c in('residential',) : C['residential'].append(i)
for k,v in C.items(): print('--',k,len(v)); [show(int(i)) for i in rg.choice(v,4,replace=False)]
