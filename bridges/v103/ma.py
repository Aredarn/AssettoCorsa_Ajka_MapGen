import json,sys
for f in ('cache_ajka/mly_alt.json','cache_veszprem/mly_alt.json'):
    try: d=json.load(open(f))
    except Exception as e: print(f,e); continue
    print(f,type(d),len(d)); 
    if isinstance(d,dict):
        for k,v in list(d.items())[:4]: print('  ',k,str(v)[:300])
    else: print('  ',str(d[:3])[:500])
