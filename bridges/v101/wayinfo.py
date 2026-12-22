"""wayinfo.py <osm json> <way id> ...: read only. Tags and local coordinates (UTM33N - (689700, 5220500)) of OSM ways."""
import json, sys
from pyproj import Transformer
tr = Transformer.from_crs(4326, 32633, always_xy=True)
ids = {int(a) for a in sys.argv[2:]}
for e in json.load(open(sys.argv[1], encoding="utf-8"))["elements"]:
    if e.get("type") == "way" and e["id"] in ids:
        g = [p for p in e.get("geometry") or [] if p]
        xy = [tr.transform(p["lon"], p["lat"]) for p in g]
        xy = [(round(x - 689700), round(y - 5220500)) for x, y in xy]
        t = e.get("tags", {})
        print(e["id"], {k: t[k] for k in ("highway", "ref", "name", "bridge", "layer", "lanes", "oneway", "railway", "waterway") if k in t}, xy[0], xy[-1], len(xy))
        ids.discard(e["id"])
print("not found:", ids)
