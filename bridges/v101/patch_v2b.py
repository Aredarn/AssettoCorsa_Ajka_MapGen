import json
f="bridges/v101/view2.py"; s=open(f,encoding="utf-8").read()
for a,b in (('if d>R and not ("FAR" in nm and d<4000): continue','if d>R: continue'),('<(4000 if "FAR" in nm else R)','<R')):
    assert s.count(a)==1,a; s=s.replace(a,b)
open(f,"w",encoding="utf-8",newline="\n").write(s)
g="bridges/v101/vsix.json"; V=json.load(open(g))
for k in ("ajka","papa","vesz","zirc"): V[k+"_l"][2]=["to",-55,-40,12,1,24]
json.dump(V,open(g,"w"),indent=1); print("ok")
