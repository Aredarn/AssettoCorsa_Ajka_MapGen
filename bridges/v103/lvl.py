"""level 0 / 1 / 2 as the build decides now, for secondary and above, km per region; and the ways the coordinator named"""
import sys,json,collections,numpy as np; sys.path[:0]=['bridges/v102','bridges','vendor','.']; from lidprof import osm; import paint_plan as PP, streets as ST
W={}
for k in ('ajka','ajka_ext','bakony2','papa','veszprem'):
    for i,v in osm('cache_%s/osm_area.json'%k).items(): W.setdefault(i,v)
def lv(i):
    t=W[i][0]; return PP.level(dict(id=i,cls=t['highway'],ref=t.get('ref',''),paint=t.get('lane_markings',''),smooth=t.get('smoothness',''),lanes=ST._lanes(t),lanes_t=ST._int(t.get('lanes')),oneway=t.get('oneway')=='yes',name=t.get('name','')))
for i in (1166182811,857518517,1074785318): print(i,W[i][0].get('ref'),W[i][0].get('lanes'),W[i][0]['highway'],'level',lv(i)) if i in W else print(i,'not there')
C=collections.defaultdict(lambda:[0,0,0]); Z=collections.Counter()
for i,(t,P) in W.items():
    c=t['highway']
    if c.replace('_link','') in ('motorway','trunk','primary','secondary') and t.get('junction')!='roundabout':
        l=lv(i); k=np.hypot(*np.diff(P,axis=0).T).sum()/1000; C[c][l]+=k
        if l==0: Z[(t.get('ref'),t.get('lane_markings'))]+=k
for c,v in C.items(): print('%-16s none %.1f km, centre %.1f, all %.1f'%(c,*v))
print('level 0:',[(a,round(b,1)) for a,b in Z.most_common(14)])
