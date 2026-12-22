import json,numpy as np,pyproj,collections
tr=pyproj.Transformer.from_crs(4326,32633,always_xy=True)
for r in ("cache_ajka","cache_bakony2"):
    J=json.load(open(r+"/mly_open_features.json"))
    P=np.array([tr.transform(f[1],f[2]) for f in J if str(f[0]).startswith("object--support--utility-pole")])-[689700,5220500]
    c=collections.Counter(map(tuple,np.floor(P/800).astype(int)))
    print(r,[(a*800,b*800,n) for (a,b),n in c.most_common(5)])
