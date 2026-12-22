import numpy as np
from PIL import Image
fps={}
for r,c in (("ajka","cache_ajka"),("ajka_ext","cache_ajka_ext"),("bakony2","cache_bakony2"),("papa","cache_papa"),("veszprem","cache_veszprem")):
    fps[r]=np.load(c+"/terrain_footprint.npz")
def inany(P):
    k=np.zeros(len(P),bool)
    for r,z in fps.items():
        if r=="ajka": continue
        m=z["mask"]; i=np.floor((P-(float(z["x0"]),float(z["y0"])))/float(z["cell"])).astype(int)
        o=(i>=0).all(1)&(i[:,0]<m.shape[1])&(i[:,1]<m.shape[0]); k[o]|=m[i[o,1],i[o,0]]
    return k
print({r:(float(z["cell"]),z["mask"].shape,float(z["x0"]),float(z["y0"])) for r,z in fps.items()})
allbad=[]
for r in ("ajka_ext","bakony2","papa","veszprem"):
    z=np.load("cache_v100/ground_%s.npz"%r); m=z["mask"]; C=float(z["cell"])
    j,i=np.nonzero(m); P=np.c_[(i+.5)*C+float(z["x0"]),(j+.5)*C+float(z["y0"])]
    # ajka itself covers too
    a=fps["ajka"]; ia=np.floor((P-(float(a["x0"]),float(a["y0"])))/float(a["cell"])).astype(int); o=(ia>=0).all(1)&(ia[:,0]<a["mask"].shape[1])&(ia[:,1]<a["mask"].shape[0])
    ka=np.zeros(len(P),bool); ka[o]=a["mask"][ia[o,1],ia[o,0]]
    bad=~inany(P)&~ka
    print(r,"mask km2 %.1f  not covered by any v100 ground: %.2f km2"%(len(P)*C*C/1e6,bad.sum()*C*C/1e6))
    allbad.append(P[bad])
B=np.vstack(allbad); np.save("bridges/v101/maskholes.npy",B)
# cluster coarse 500 m
g=np.unique(np.floor(B/500).astype(int),axis=0,return_counts=True)
s=sorted(zip(g[1],map(tuple,g[0])),reverse=True)[:25]
for n,(a,b) in s: print("%6.0f,%6.0f  %.3f km2"%(a*500+250,b*500+250,n*400/1e6))
