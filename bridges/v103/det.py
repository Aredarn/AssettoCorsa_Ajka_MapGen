"""which object classes the cached Mapillary detections have, per region"""
import json,glob,collections
for f in sorted(glob.glob('cache_*/mly*.json')):
    if 'alt' in f: continue
    try: d=json.load(open(f,encoding='utf8'))
    except Exception as e: print(f,e); continue
    L=d if isinstance(d,list) else (d.get('features') or d.get('data') or list(d.values()))
    C=collections.Counter()
    for r in L[:200000] if isinstance(L,list) else []:
        v=r.get('object_value') or r.get('value') or (r.get('properties') or {}).get('value') if isinstance(r,dict) else (next((x for x in r if isinstance(x,str)),None) if isinstance(r,(list,tuple)) else None); C[v]+=1
    print(f,len(L),{k:v for k,v in C.items() if k and ('barrier' in str(k) or 'guard' in str(k))},C.most_common(4))
