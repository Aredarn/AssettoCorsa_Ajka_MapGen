"""built height of the road at points: hat.py <kn5 dir> lat,lon[,SVa] ...   (Street View altitude a -> a-147.15)"""
import sys,glob,numpy as np; sys.path[:0]=['.','vendor']; import seam_fit as SF, pyproj
T=pyproj.Transformer.from_crs(4326,32633,always_xy=True); Q=[]
for s in sys.argv[2:]:
    v=[float(c) for c in s.split(',')]; x,y=T.transform(v[1],v[0]); Q.append((x-689700,y-5220500,v[2]-147.15 if len(v)>2 else np.nan,s))
R=[[] for _ in Q]
for f in glob.glob(sys.argv[1]+'/*_scenery.kn5'):
    for nm,mt,get,(bx,by,br) in SF.kn5_meshes(f):
        if not SF._road(nm,mt) if hasattr(SF,'_road') else not ('ROAD' in nm.upper() or 'asphalt' in mt): continue
        for i,(x,y,_,_) in enumerate(Q):
            if np.hypot(x-bx,y-by)<br+9:
                V,F=get(); d=np.hypot(V[:,0]-x,V[:,1]-y); m=d<9
                if m.any(): R[i].append((d[m].min(),nm,mt,V[m,2].min(),V[m,2].max()))
for q,r in zip(Q,R):
    print('(%d, %d) %s: photo height %.1f'%(q[0],q[1],q[3],q[2]))
    for a in sorted(r)[:4]: print('    %.1f m away %s %s %.2f..%.2f'%a)
