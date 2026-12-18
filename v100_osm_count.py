"""OSRM lengths of the missing roads and OSM building counts round them (no personal data; generic client name)"""
import json,urllib.request,urllib.parse,time
UA={"User-Agent":"track-builder/1.0"}
RT={"1 Ajka-Noszlop":[(47.1330,17.5470),(47.1795,17.4600)],"2a Papa-Beb":[(47.3290,17.4850),(47.3440,17.6030)],"2b Papa-Csot":[(47.3290,17.4850),(47.3600,17.6080)],
"3a Papa-Nagytevel-Ugod-Beb":[(47.3255,17.4900),(47.2926,17.5643),(47.3200,17.6020),(47.3440,17.6030)],"3b Ugod-Bakonykoppany":[(47.3200,17.6020),(47.3340,17.6860)],
"4a Marko-Veszprem":[(47.1230,17.8160),(47.0933,17.9080)],"4b Veszprem-Zirc":[(47.0933,17.9080),(47.2626,17.8730)],"4c Veszprem-Nagyvazsony":[(47.0933,17.9080),(46.9870,17.7000)],
"5a Papakovacsi-Ganna-Dobronte":[(47.2560,17.4860),(47.2290,17.5300),(47.2290,17.5480)],"5b Pula-Vigantpetend-Nagyvazsony":[(46.9970,17.6460),(46.9640,17.6270),(46.9820,17.6930)],
"6a Szentgal-8":[(47.1150,17.7330),(47.1430,17.7050)],"6b Penzesgyor-Harskut":[(47.2320,17.7900),(47.1800,17.8080)],"6c Ajka-Magyarpolany":[(47.1450,17.5460),(47.1690,17.5450)],"6d Bakonyjako-Nemetbanya":[(47.2262,17.5970),(47.2170,17.6400)]}
def get(u,d=None):
    for i in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,d,headers=UA),timeout=120))
        except Exception as e: err=e; time.sleep(8*(i+1))
    raise err
out={}
for k,w in RT.items():
    d=get("https://router.project-osrm.org/route/v1/driving/"+";".join("%f,%f"%(lo,la) for la,lo in w)+"?overview=full&geometries=geojson&steps=true"); r=d["routes"][0]
    refs={}
    for l in r["legs"]:
        for s in l["steps"]: q=s.get("ref") or s.get("name") or "-"; refs[q]=refs.get(q,0)+s["distance"]/1000
    out[k]=dict(km=round(r["distance"]/1000,1),snap=[round(x["distance"]) for x in d["waypoints"]],pts=r["geometry"]["coordinates"]); print(k,out[k]["km"],"km snap",out[k]["snap"],{a:round(b,1) for a,b in sorted(refs.items(),key=lambda x:-x[1])[:5]},flush=True); time.sleep(1)
json.dump(out,open("cache_v100/routes.json","w"))
def count(poly): # buildings / street km within
    q='[out:json][timeout:90];way["building"](%s);out count;way["highway"~"^(trunk|primary|secondary|tertiary|unclassified|residential|living_street)(_link)?$"](%s);out count;'%(poly,poly)
    e=get("https://overpass-api.de/api/interpreter",urllib.parse.urlencode({"data":q}).encode())["elements"]; return [int(x["tags"]["ways"]) for x in e]
for n,(la,lo,r) in {"Veszprem r 800":(47.0945,17.9070,800),"Veszprem r 2500":(47.0945,17.9070,2500),"Papa r 700":(47.3290,17.4672,700),"Papa r 2200":(47.3250,17.4672,2200),"Zirc r 1200":(47.2626,17.8730,1200)}.items():
    print(n,"buildings, road ways:",count("around:%d,%f,%f"%(r,la,lo)),flush=True); time.sleep(3)
