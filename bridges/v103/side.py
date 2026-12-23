"""side.py <region cache> <new kn5> <old kn5> <x0,y0,x1,y1>: side streets that meet a raised main road: the first 60 m, steepest 6 m piece and biggest change of grade, new against old; and steep banks away from bridges"""
import sys,numpy as np; sys.path[:0]=['.','bridges/v102','bridges','bridges/v103']; from lidprof import *; from prof import roadz; import road_heights as RH
W=osm('cache_%s/osm_area.json'%sys.argv[1]); B=[float(v) for v in sys.argv[4].split(',')]; D=RH._load(); A=np.vstack([Q[np.abs(Q[:,2])>1.0] for Q in D.values() if (np.abs(Q[:,2])>1.0).any()]); A=A[(A[:,0]>B[0])&(A[:,0]<B[2])&(A[:,1]>B[1])&(A[:,1]<B[3])]
S=[];I=[]
for i,(t,P) in W.items():
    if t['highway'].replace('_link','') not in ('secondary','tertiary','unclassified','residential','service','living_street') and not t['highway'].endswith('_link') or i in D and np.abs(D[i][:,2]).max()>1: continue
    for e in (0,1):
        R=P if e==0 else P[::-1]
        if np.hypot(*(A[:,:2]-R[0]).T).min()<9 and B[0]<R[0][0]<B[2] and B[1]<R[0][1]<B[3]:
            s,q=along(R,3.); q=q[:21]
            if len(q)>5: S.append(q); I.append((i,t.get('name') or t.get('ref') or t['highway']))
n=[len(q) for q in S]; X=np.vstack(S); Z=[np.split(roadz(k,X),np.cumsum(n)[:-1]) for k in sys.argv[2:4]]; w=0
print(len(S),'side street ends at raised stretches')
for k,(i,nm) in enumerate(I):
    o=[]
    for z in Z: g=np.diff(z[k])/3*100; g=g[np.isfinite(g)]; o.append((np.abs(np.convolve(g,[.5,.5],'valid')).max() if len(g)>2 else np.nan, np.abs(np.diff(g)).max() if len(g)>2 else np.nan))
    if np.nanmax(o)>12: print('  %-26s (%.0f,%.0f) steepest new %.0f %% old %.0f %%, biggest change of grade in 3 m: new %.0f old %.0f'%(nm,*S[k][0],o[0][0],o[1][0],o[0][1],o[1][1]))
