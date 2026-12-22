"""osmfetch.py: today's OSM roads round Veszprem's ring (with node tags and junction relations), into cache_v102/ring_now.json"""
import urllib.request,urllib.parse,json,time
bb="47.045,17.850,47.125,17.985"
q='[out:json][timeout:120][bbox:%s];(way["highway"~"^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|service|cycleway|footway|track|construction|proposed)(_link)?$"];);out meta geom;node["highway"~"crossing|traffic_signals|give_way|stop|bus_stop"];out;node["traffic_sign"];out;way["barrier"~"guard_rail|jersey_barrier"];out geom;'%bb
d=None
for u in ("https://overpass-api.de/api/interpreter","https://overpass.kumi.systems/api/interpreter","https://overpass.private.coffee/api/interpreter")*4:
    try:
        r=urllib.request.Request(u,data=urllib.parse.urlencode({"data":q}).encode(),headers={"User-Agent":"osm-road-reader/1.0"}); b=urllib.request.urlopen(r,timeout=180).read(); d=json.loads(b); break
    except Exception as e: print(u,repr(e)[:200]); time.sleep(25)
json.dump(d,open("cache_v102/ring_now.json","w")); print(len(d["elements"]),"elements",d.get("osm3s"))
