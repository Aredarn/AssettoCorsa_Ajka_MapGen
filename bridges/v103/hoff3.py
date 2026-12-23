"""hoff3.py <region> <x0,y0,x1,y1>: mainroads.heights offline (LiDAR + photo corrections), without Blender -> line per way; road 8 at Varoslod against the photos and Street View"""
import os,sys; os.environ['TRACK']=sys.argv[1]; sys.path[:0]=['bridges/v102','.','bridges','bridges/v103']
from lidprof import *; import streets as ST, mainroads as MR, dual as DU, trackcfg as TC
B0=[float(v) for v in sys.argv[2].split(',')]; W=osm(TC.CACHE+'/osm_area.json'); ways=[]
for i,(t,P) in W.items():
    c=t['highway']
    if c.replace('_link','') not in ('primary','secondary','tertiary') or t.get('junction')=='roundabout': continue
    if P[:,0].max()<B0[0] or P[:,0].min()>B0[2] or P[:,1].max()<B0[1] or P[:,1].min()>B0[3]: continue
    s=np.r_[0,np.cumsum(np.hypot(*np.diff(P,axis=0).T))]; q=np.linspace(0,s[-1],max(2,int(s[-1]/3)+1)); Q=np.c_[np.interp(q,s,P[:,0]),np.interp(q,s,P[:,1])]
    ways.append(dict(P=Q,w=7.5 if c=='primary' else 6.,prio={'primary':5,'secondary':4,'tertiary':3}.get(c,2),id=i,cls=c,ring=False,oneway=t.get('oneway')=='yes',name=t.get('name',''),ref=t.get('ref',''),bridge=t.get('bridge') not in(None,'no'),lanes=ST._lanes(t),z=lidar(Q)))
def tables(): return dict(ways=ways,sx=np.concatenate([w['P'][:,0] for w in ways]),sy=np.concatenate([w['P'][:,1] for w in ways]),shw=np.concatenate([np.full(len(w['P']),w['w']/2) for w in ways]),sprio=np.concatenate([np.full(len(w['P']),w['prio']) for w in ways]),swid=np.concatenate([np.full(len(w['P']),k) for k,w in enumerate(ways)]))
S=tables(); ST._continuations(S) if hasattr(ST,'_continuations') else None
if 'cont' not in S:
    C=[]; E={}
    for n,w in enumerate(ways):
        for e in (0,1): E.setdefault(tuple(np.round(w['P'][-e],0)),[]).append((n,e))
    for v in E.values():
        for a in range(len(v)):
            for b in range(a+1,len(v)): C.append((*v[a],*v[b]))
    S['cont']=C
ST.tables(S) if hasattr(ST,'tables') else None
n=len(S['sx']); m,z=MR.heights(S,np.zeros(n,bool),np.zeros(n),lidar,lambda P:(np.zeros(len(P),int),np.full(len(P),1e3)),3.75,log=lambda *a:print(*a) if '-v' in sys.argv else None)
np.savez('bridges/v103/hoff_%s.npz'%sys.argv[1],P=np.vstack([w['P'] for w in ways]),z=z,id=np.concatenate([np.full(len(w['P']),w['id']) for w in ways]),l=np.concatenate([w['z'] for w in ways]))
if sys.argv[1]=='ajka':
    D=np.load('bridges/v103/r8_line.npz'); s,q,l=D['s'],D['q'],D['l']; r8=np.concatenate([np.full(len(w['P']),w['ref']=='8') for w in ways]); A=np.vstack([w['P'] for w in ways])[r8]; Z=z[r8]
    y=np.array([Z[int(np.hypot(*(A-p).T).argmin())] if np.hypot(*(A-p).T).min()<6 else np.nan for p in q])
    G=np.load('bridges/v103/r8_line_gps.npz'); ph=l+np.interp(s,G['g'],G['med']); k=(s>=4200)&(s<=6650)&np.isfinite(y)&np.isfinite(ph)
    e=np.abs(y-ph)[k]; print('new line against the photo line of the picture: median %.2f, 90 %% %.2f, max %.2f'%tuple(np.quantile(e,[.5,.9,1])))
    for x,yy,a in ((11003,5044,330),(11302,5070,323),(11402,5075,320),(11833,4959,311),(11925,4921,310),(12203,4807,325),(14101,4048,375)):
        j=int(np.hypot(q[:,0]-x,q[:,1]-yy).argmin()); print('s %5.0f (%d,%d) Street View road %.1f | LiDAR %.1f v102 %.1f new %.1f'%(s[j],x,yy,a-144.95-2.2,l[j],D['z'][j],y[j]))
    g=np.gradient(y,s)*100; print('steepest %.1f %%'%np.nanmax(np.abs(g[(s>300)&(s<9900)]))); np.savez('bridges/v103/r8_new.npz',s=s,y=y)
