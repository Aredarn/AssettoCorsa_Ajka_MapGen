"""the places of the drive log where the road went up and down (bumps.txt): the built road's height +-600 m along the numbered road, v102 against v103, and the ground model
   dip: how far a point lies under the lower of the highest points within 250 m before and after it; up-down: sum of |dz| minus |end - start|"""
import sys,glob,numpy as np; sys.path[:0]=['bridges/v103','bridges/v102','bridges']; from wayz import ways; from prof import roadz; from lidprof import lidar,along
PL=[('8','Varoslod',11946,4921,'ajka_devecser'),('8','Kislod',9193,4805,'ajka_devecser'),('8','Kislod W',10177,4960,'ajka_devecser'),('8','Ajka',6044,3313,'ajka_devecser'),('7309','Halimba',4771,-8789,'ajka_ext'),('83','Farkasgyepu',8389,11004,'papa_region'),
 ('83','Farkasgyepu village',9391,10693,'papa_region'),('73129','Ajka',3072,-4114,'ajka_devecser'),('83114','Ujtelep',14165,7477,'ajka_devecser'),('83114','Ujtelep 2',13959,8007,'bakony_region'),('83114','Csehbanya',13608,6451,'ajka_devecser'),('7311','Vigantpetend',12782,-15707,'ajka_ext'),
 ('7311','Nagyvazsony',15649,-13597,'ajka_ext'),('7311','Nemesleanyfalu',14731,-14551,'ajka_ext'),('8','Veszprem S',31888,-2439,'veszprem_region'),('8','Veszprem W',29819,-2359,'veszprem_region'),('7309','Padragi ut',3642,-3534,'ajka_devecser')]
def line(ref,x,y):
    W=list(ways(ref,(x-700,y-700,x+700,y+700)).values()); G=[P[:,:2] for t,P in W if not t.get('highway','').endswith('_link') and t.get('junction')!='roundabout']
    i=min(range(len(G)),key=lambda k:np.hypot(*(along(G[k],10.)[1]-(x,y)).T).min() if len(along(G[k],10.)[1]) else 9e9); L=G.pop(i); go=True
    while go:
        go=False
        for k,P in enumerate(G):
            for Q in (P,P[::-1]):
                if np.hypot(*(L[-1]-Q[0]))<1 and np.dot(L[-1]-L[-2],Q[1]-Q[0])>0: L=np.vstack([L,Q[1:]]); G.pop(k); go=True; break
                if np.hypot(*(L[0]-Q[-1]))<1 and np.dot(L[1]-L[0],Q[-1]-Q[-2])>0: L=np.vstack([Q[:-1],L]); G.pop(k); go=True; break
            if go: break
    s,q=along(L,10.); j=np.hypot(*(q-(x,y)).T).argmin(); k=slice(max(0,j-60),j+61); return q[k]
def st(z):
    ok=np.isfinite(z)
    if ok.sum()<.7*len(z): return '   (%d%% road)'%(100*ok.mean())
    z=np.interp(np.arange(len(z)),np.nonzero(ok)[0],z[ok]); n=len(z); d=[min(z[max(0,i-25):i+1].max(),z[i:i+26].max())-z[i] for i in range(n)]; g=np.abs(np.diff(z))/10; return 'dip %.1f m, up-down %.1f m, steepest %.1f %%'%(max(d),np.abs(np.diff(z)).sum()-abs(z[-1]-z[0]),100*np.quantile(g,.98))
KN=('ajka_devecser','ajka_ext','bakony_region','papa_region','veszprem_region')
for ref,n,x,y,k in PL:
    q=line(ref,x,y); R={}
    for v in ('v102','v103'):
        z=np.full(len(q),np.nan)
        for k in KN:
            w=roadz('out_merged/ajka_bakony_%s/%s_scenery.kn5'%(v,k),q); z=np.where(np.isfinite(z),z,w)
        R[v]=z
    l=lidar(q); d=R['v103']-l; i=int(np.nanargmax(np.abs(d))) if np.isfinite(d).any() else 0
    print('%-6s %-20s (%d,%d) %d m | v102 %s | v103 %s | ground %s | v103 furthest from the ground %+.1f m at (%.0f,%.0f)'%(ref,n,x,y,10*len(q),st(R['v102']),st(R['v103']),st(l),d[i],*q[i]),flush=True)
