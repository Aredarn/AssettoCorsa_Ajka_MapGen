"""roads of Veszprem without built asphalt in v102's kn5 -> miss_v103.json + picture"""
import sys,json,collections,numpy as np; sys.path[:0]=['bridges/v102','bridges','vendor']; from lidprof import osm,along; import kn5r
B=(26800,-5200,36000,6200); M=set()
for k in ('veszprem_region','bakony_region','ajka_ext'):
    for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes('out_merged/ajka_bakony_v103/%s_scenery.kn5'%k):
        if not rend or not len(I) or not mt.startswith(('road_asph','det_street','det_asphalt','det_gravel')): continue
        T=kn5r.xyz(A)[np.asarray(I,np.int64)]
        for a in (T.mean(1),T[:,0],T[:,1],T[:,2],(T[:,0]+T[:,1])/2,(T[:,1]+T[:,2])/2,(T[:,2]+T[:,0])/2):
            q=np.unique((a[:,:2]//4).astype(np.int64),axis=0); q=q[(q[:,0]*4>B[0]-9)&(q[:,0]*4<B[2]+9)&(q[:,1]*4>B[1]-9)&(q[:,1]*4<B[3]+9)]; M.update(map(tuple,q.tolist()))
W=osm('cache_veszprem/osm_area.json'); OK=('trunk','primary','secondary','tertiary','unclassified','residential','living_street','service'); R=[]; K=collections.Counter(); H=collections.Counter()
for i,(t,P) in W.items():
    c=t['highway'].replace('_link','')
    if c not in OK or (c=='service' and t.get('service') in ('driveway','emergency_access')): continue
    if not ((P[:,0]>B[0])&(P[:,0]<B[2])&(P[:,1]>B[1])&(P[:,1]<B[3])).any(): continue
    s,q=along(P,8.) 
    if not len(q): continue
    m=np.array([not any((int(a//4)+u,int(b//4)+v) in M for u in(-1,0,1) for v in(-1,0,1)) for a,b in q]); L=len(q)*8/1000; K[c]+=m.sum()*8/1000; H[c]+=L
    if m.mean()>.3 and m.sum()>1: R.append((i,c,t.get('name') or t.get('ref') or '',float(m.mean()),q[m].round().tolist()))
print({c:'%.1f of %.1f km missing'%(K[c],H[c]) for c in H}); json.dump(R,open('bridges/v103/miss_v103.json','w'))
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
fig=plt.figure(figsize=(15,18)); col=dict(service='0.8')
for i,(t,P) in W.items():
    if t['highway'].replace('_link','') in OK[:-1] and P[0,0]>B[0]-500 and P[0,0]<B[2]+500 and P[0,1]>B[1]-500 and P[0,1]<B[3]+500: plt.plot(P[:,0],P[:,1],'-',c='0.7',lw=.7)
for r in R: q=np.array(r[4]); plt.plot(q[:,0],q[:,1],'.',ms=1.6,c={'service':'orange','residential':'b','unclassified':'c'}.get(r[1],'r'))
plt.axis('equal'); plt.xlim(B[0],B[2]); plt.ylim(B[1],B[3]); plt.grid(alpha=.3); plt.tight_layout(); plt.savefig('bridges/v103/miss_v103.png',dpi=60)
