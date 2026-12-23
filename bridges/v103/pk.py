import sys,numpy as np; sys.path[:0]=['.','bridges/v102','bridges','bridges/v103']; import road_heights as RH
from lidprof import lidar
W,P,A,Q=RH._tables(lambda *a:0); A=A-144.95
for c in sys.argv[1:]:
    x,y=(float(v) for v in c.split(',')); m=np.hypot(P[:,0]-x,P[:,1]-y)<150; print('==',c)
    for q in np.unique(Q[m]):
        k=np.nonzero(m&(Q==q))[0]; k=k[np.argsort(P[k,0]*.7+P[k,1]*.71)]; L=lidar(P[k]); print(q,len(k),' '.join('%.1f/%.1f'%(a,l) for a,l in list(zip(A[k],L))[::max(1,len(k)//8)]))
