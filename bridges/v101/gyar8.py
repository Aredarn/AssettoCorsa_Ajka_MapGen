import json
E=json.load(open("cache_ajka/osm_area.json"))["elements"]
w=[e for e in E if e["type"]=="way" and e.get("tags",{}).get("power")=="line"]
print(len(w), sum("nodes" in e for e in w)); print([k for k in w[0].keys()])
n={e["id"]:e.get("tags",{}) for e in E if e["type"]=="node"}
import collections
c=collections.Counter()
for e in w:
    for i in e.get("nodes",[]): c[n.get(i,{}).get("power","-")]+=1
print(c)
print(sum(1 for e in E if e.get("tags",{}).get("power")=="substation"))
