import json
f="bridges/v101/offroad.py"; s=open(f,encoding="utf-8").read(); a='< s[2] and size < 6: cut'; assert s.count(a)==1; open(f,"w",encoding="utf-8",newline="\n").write(s.replace(a,'< s[2] and size < 7: cut'))
g="bridges/v101/offroad_spots.json"; J=json.load(open(g,encoding="utf-8"))
def also(r,x,y,rad,why): J[r].append([x,y,rad,"cut",why])
for x,y in ((11134.9,3465.4),(19039.8,3110.8)): also("ajka",x,y,6.0,"the rails of the same fence")
for x,y in ((29547.4,135.0),(29539.5,1566.7),(29084.4,218.1)): also("veszprem",x,y,6.0,"the rails of the same fence")
also("ajka",-4757.4,19.2,2.5,"the sign's paved base"); also("ajka",3634.4,3193.5,2.5,"the sign's paved base")
open(g,"w",encoding="utf-8").write("{\n"+",\n".join(json.dumps(k)+": [\n "+",\n ".join(json.dumps(q) for q in v)+"\n]" for k,v in J.items())+"\n}\n"); print("ok")
