import json
f="bridges/v101/vsix.json"; V=json.load(open(f))
P={"ajka":(4440,-418),"papa":(-3027,23864),"vesz":(30993,-855),"zirc":(27558,17711),"dev8":(-2000,1500),"kab":(12500,-5800)}
for k,(x,y) in P.items(): V[k+"_d3"]=[x,y,["to",-210,-215,25,2,35]]; V[k+"_d8"]=[x,y,["to",560,570,60,2,50]]      # 300 m and 800 m away
json.dump(V,open(f,"w"),indent=1); print(len(V))
