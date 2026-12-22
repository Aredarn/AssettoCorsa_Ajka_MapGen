import json,numpy as np,pyproj
tr=pyproj.Transformer.from_crs(4326,32633,always_xy=True)
J=json.load(open("cache_ajka/mly_open_features.json"))
P=np.array([tr.transform(f[1],f[2]) for f in J if str(f[0]).startswith("object--support--utility-pole")])-[689700,5220500]
k=(P[:,0]>3200)&(P[:,0]<4000)&(P[:,1]>-4800)&(P[:,1]<-4000); print(k.sum()); print(P[k].round()[:40].tolist())
