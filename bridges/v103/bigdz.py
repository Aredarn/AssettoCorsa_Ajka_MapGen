"""where the photo heights differ from the ground model by much: bigdz.py [least m]"""
import json, sys, numpy as np
lim=float(sys.argv[1]) if len(sys.argv)>1 else 3.0
D=json.load(open('cache_shared/road_dz.json')); D=D.get('ways',D)
R=[]
for k,q in D.items():
    a=np.array(q,float)
    if a.ndim!=2 and isinstance(q,list): a=np.array(q,float).T
    if a.shape[1]!=4: a=a.T
    m=(np.abs(a[:,2])>lim)&(a[:,3]>0)
    i=0
    while i<len(a):
        if m[i]:
            j=i
            while j+1<len(a) and m[j+1]: j+=1
            p=i+int(np.argmax(np.abs(a[i:j+1,2]))); L=np.hypot(*np.diff(a[i:j+1,:2],axis=0).T).sum() if j>i else 0
            R.append((abs(a[p,2]),a[p,2],k,a[p,0],a[p,1],L)); i=j
        i+=1
R.sort(reverse=True); print(len(R),'stretches, %.1f km'%(sum(r[5] for r in R)/1000))
try:
    import pyproj; T=pyproj.Transformer.from_crs(32633,4326,always_xy=True)
except Exception: T=None
for r in R[:40]:
    s='%.1f m  way %s  (%d, %d)  %d m long'%(r[1],r[2],r[3],r[4],r[5])
    if T: lo,la=T.transform(r[3]+689700,r[4]+5220500); s+='  %.6f,%.6f'%(la,lo)
    print(s)
