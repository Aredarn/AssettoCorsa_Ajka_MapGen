import sys,json,numpy as np; sys.path[:0]=['bridges/v102','bridges','vendor','.']; from lidprof import osm
import paint_plan as PP
W=osm('cache_veszprem/osm_area.json')
for c in sys.argv[1:]:
    x,y,r=(float(v) for v in c.split(',')); print('==',c)
    for i,(t,P) in W.items():
        s=np.r_[0,np.cumsum(np.hypot(*np.diff(P,axis=0).T))]; g=np.arange(0,s[-1]+1,3.); Q=np.c_[np.interp(g,s,P[:,0]),np.interp(g,s,P[:,1])]; d=np.hypot(Q[:,0]-x,Q[:,1]-y)
        if d.min()<r: k=int(d.argmin()); print('  %5.1f m'%d.min(),i,{a:t[a] for a in t if a in('highway','ref','name','service','lanes','oneway','surface','lane_markings','smoothness','junction','bicycle','foot')},'len %.0f'%s[-1],'at',Q[k].round().tolist(),'paint',PP._load()[0].get(i))
