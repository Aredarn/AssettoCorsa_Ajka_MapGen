import sys,json,numpy as np; sys.path[:0]=['.']; import spots as S
o=[q for q in json.load(open('cache_shared/spots.json',encoding='utf8')) if q['kind']!='lot']; B=[]
for q in o:
    P=np.array(q['P']); P=P[np.r_[0,np.cumsum(np.hypot(*np.diff(P,axis=0).T))]<180]; B.append((P.min(0)-12,P.max(0)+12))
R,_=S.ground(sys.argv[1],B)
for q,T in zip(o,R):
    P=np.array(q['P']); print(q['slug'])
    for s in range(20,160,20):
        p,t=S.sample(P,s); n=np.array([-t[1],t[0]]); v=np.arange(-9,9.01,.5); print('  %3d m (%.0f,%.0f) '%(s,*p),''.join('#' if not np.isnan(S.height(T,p+n*w)) else '.' for w in v))
