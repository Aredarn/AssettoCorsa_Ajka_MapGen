import json,sys,numpy as np,pyproj
T=pyproj.Transformer.from_crs(32633,4326,always_xy=True); D=json.load(open('cache_shared/road_dz.json')); D=D.get('ways',D)
x,y,R=map(float,sys.argv[1:4])
for k,q in D.items():
    a=np.array(q,float); a=a if a.shape[1]==4 else a.T; m=np.hypot(a[:,0]-x,a[:,1]-y)<R
    if m.sum()>3:
        s=np.r_[0,np.cumsum(np.hypot(*np.diff(a[:,:2],axis=0).T))]
        for i in np.nonzero(m)[0][::max(1,int(m.sum()/9))]:
            lo,la=T.transform(a[i,0]+689700,a[i,1]+5220500); print(k,'%5.0f m (%d,%d) dz %.1f ok %d  %.6f,%.6f'%(s[i],a[i,0],a[i,1],a[i,2],a[i,3],la,lo))
