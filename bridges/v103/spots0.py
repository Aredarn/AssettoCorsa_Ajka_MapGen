"""offroad_spots_base.json: v101's lists for ajka, ajka_ext, bakony2, papa and v102's for veszprem; after part a they are held against the new road check"""
import json
a=json.load(open('bridges/v101/offroad_spots.json',encoding='utf8')); b=json.load(open('bridges/v102/offroad_spots.json',encoding='utf8')); o={k:v for k,v in a.items() if k!='veszprem'}; o['veszprem']=b['veszprem']
json.dump(o,open('bridges/v103/offroad_spots_base.json','w',encoding='utf8'),ensure_ascii=False,indent=0); print({k:len(v) for k,v in o.items()})
