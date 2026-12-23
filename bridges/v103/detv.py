import json,collections
for k in ('ajka','bakony2','veszprem'):
    d=json.load(open('cache_%s/mly_open_detections.json'%k)); C=collections.Counter(); n=0
    print(k,type(d),len(d),str(list(d.items())[0] if isinstance(d,dict) else d[0])[:300])
    for v in (d.values() if isinstance(d,dict) else d):
        n+=1
        S=set()
        for q in (v or []) if isinstance(v,list) else ((v or {}).get('data') or []):
            S.add(q[0] if isinstance(q,list) else q.get('object_value') or q.get('value'))
        C.update(S)
    print(n,C.most_common(40))
