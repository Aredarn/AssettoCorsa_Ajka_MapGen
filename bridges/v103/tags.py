"""which OSM tags say something about paint and age, km per class"""
import sys,json,collections,numpy as np; sys.path[:0]=['bridges/v102','bridges','vendor']; from lidprof import osm
W={}
for k in ('ajka','ajka_ext','bakony2','papa','veszprem'):
    for i,v in osm('cache_%s/osm_area.json'%k).items(): W.setdefault(i,v)
C=collections.defaultdict(collections.Counter); K=collections.Counter()
for t,P in W.values():
    c=t['highway'].replace('_link','')
    if c not in ('primary','secondary','tertiary','unclassified','residential','living_street'): continue
    l=np.hypot(*np.diff(P,axis=0).T).sum()/1000; K[c]+=l
    for k in ('lane_markings','surface','smoothness','width','lanes'): C[c,k][t.get(k,'-') if k!='width' else ('yes' if t.get('width') else '-')]+=l
for c in K:
    print('%s %.0f km'%(c,K[c]))
    for k in ('lane_markings','surface','smoothness','width','lanes'): print('    ',k,', '.join('%s %.0f'%(a,b) for a,b in C[c,k].most_common(6)))
