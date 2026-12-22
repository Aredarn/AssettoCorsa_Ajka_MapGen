import json,collections
for r in ("cache_ajka","cache_ajka_ext","cache_bakony2","cache_papa","cache_veszprem"):
    try: J=json.load(open(r+"/mly_open_features.json"))
    except Exception as e: print(r,"-",e); continue
    L=J if isinstance(J,list) else J.get("features",J)
    c=collections.Counter(str(f.get("value") if isinstance(f,dict) else f[0]).split("--g")[0] for f in L)
    print(r,len(L),[(k,v) for k,v in c.most_common() if "pole" in k or "light" in k])
