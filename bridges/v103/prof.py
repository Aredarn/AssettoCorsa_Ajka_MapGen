"""prof.py x y R kn5 [kn5 ...]: height of the drawn road along every OSM road within R of a place, one row per 6 m, one column per kn5"""
import json,sys,numpy as np,pyproj; sys.path[:0]=['.','vendor']; import seam_fit as SF
T=pyproj.Transformer.from_crs(4326,32633,always_xy=True); x,y,R=map(float,sys.argv[1:4]); K=sys.argv[4:]
D=json.load(open('cache_%s/osm_area.json'%__import__('os').environ.get('REG','veszprem'),encoding='utf8')); E=D['elements'] if isinstance(D,dict) else D; N={e['id']:(e['lon'],e['lat']) for e in E if e['type']=='node'}
rows=[]
for e in E:
    t=e.get('tags') or {}; h=t.get('highway','')
    if e['type']!='way' or not h or h in ('footway','path','track','steps','cycleway','service','residential'): continue
    g=[(p['lon'],p['lat']) for p in e['geometry']] if 'geometry' in e else [N[n] for n in e.get('nodes',()) if n in N]
    if len(g)<2: continue
    X,Y=T.transform(*zip(*g)); P=np.c_[np.array(X)-689700,np.array(Y)-5220500]; s=np.r_[0,np.cumsum(np.hypot(*np.diff(P,axis=0).T))]; q=np.arange(0,s[-1]+.1,6.); Q=np.c_[np.interp(q,s,P[:,0]),np.interp(q,s,P[:,1])]; m=np.hypot(Q[:,0]-x,Q[:,1]-y)<R
    if m.any(): rows.append((e['id'],h,Q[m]))
H=[]
for f in K:
    T3=[]
    for nm,mt,get,(bx,by,br) in SF.kn5_meshes(f):
        if not (mt.startswith(('det_asphalt','det_street','road')) or 'ROAD' in nm.upper()) or np.hypot(x-bx,y-by)>br+R+5: continue
        V,F=get(); t=V[F]; c=t.mean(1); T3.append(t[np.hypot(c[:,0]-x,c[:,1]-y)<R+20])
    H.append(np.concatenate(T3))
def z(t,p):
    a,b,c=t[:,0,:2],t[:,1,:2],t[:,2,:2]; d=(b[:,0]-a[:,0])*(c[:,1]-a[:,1])-(b[:,1]-a[:,1])*(c[:,0]-a[:,0]); ok=abs(d)>1e-3; d=np.where(ok,d,1.0)
    u=((p[0]-a[:,0])*(c[:,1]-a[:,1])-(p[1]-a[:,1])*(c[:,0]-a[:,0]))/d; v=((b[:,0]-a[:,0])*(p[1]-a[:,1])-(b[:,1]-a[:,1])*(p[0]-a[:,0]))/d; m=ok&(u>=-1e-6)&(v>=-1e-6)&(u+v<=1+1e-6)
    r=(t[:,0,2]+u*(t[:,1,2]-t[:,0,2])+v*(t[:,2,2]-t[:,0,2]))[m]; return ' '.join('%.2f'%k for k in sorted(set(np.round(r,2)),reverse=True)[:3]) or '-'
for i,h,Q in rows:
    print(i,h)
    for p in Q: print('   (%.0f, %.0f)  '%tuple(p),'   |   '.join(z(t,p) for t in H))
