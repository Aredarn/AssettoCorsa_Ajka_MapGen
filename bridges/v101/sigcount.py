import json
for r in ("cache_ajka","cache_ajka_ext","cache_bakony2","cache_papa","cache_veszprem"):
    E=json.load(open(r+"/osm_area.json"))["elements"]
    n=[e for e in E if e["type"]=="node" and e.get("tags",{}).get("highway")=="traffic_signals"]
    c=[e for e in E if e["type"]=="node" and e.get("tags",{}).get("crossing")=="traffic_signals"]
    print(r,"signal nodes",len(n),"signal crossings",len(c))
