import sys,json,collections,numpy as np; sys.path[:0]=['bridges/v102','bridges','vendor']; from lidprof import osm
W=osm('cache_veszprem/osm_area.json'); D=np.load('bridges/v103/built.npz'); 
B=(27500,-4500,35500,4800); K=collections.Counter()
for i,(t,P) in W.items():
    c=t['highway'].replace('_link','')
    if c in ('primary','secondary','tertiary','unclassified','residential','living_street','service'):
        m=P.mean(0)
        if B[0]<m[0]<B[2] and B[1]<m[1]<B[3]: K[c]+=np.hypot(*np.diff(P,axis=0).T).sum()/1000
print({k:round(v) for k,v in K.items()},round(sum(K.values())))
