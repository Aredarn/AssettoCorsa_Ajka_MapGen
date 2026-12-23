"""every start and pit place of every layout: is there road under it, how high does it stand over it, and does anything solid stand in its 4.6 x 2 m"""
import sys,json,numpy as np; sys.path[:0]=['.']; import spots as S
D=sys.argv[1]; L=json.load(open(D+'/layouts.json',encoding='utf8')); Q={}
for k in L: Q[k]=[(n,m[3][0],-m[3][2],m[3][1]) for n,m in S.dummies(D+'/layout_%s.kn5'%k) if n.startswith(('AC_START','AC_PIT','AC_HOTLAP'))]
B=[(np.array([min(q[1] for q in v)-6,min(q[2] for q in v)-6]),np.array([max(q[1] for q in v)+6,max(q[2] for q in v)+6])) for v in Q.values()]
R,O=S.ground(D,B); bad=0
for (k,v),T,ob in zip(Q.items(),R,O):
    h=[z-S.height(T,(x,y)) if len(T) else np.nan for n,x,y,z in v]; miss=[n for (n,*_),q in zip(v,h) if np.isnan(q)]; off=[(n,round(q,2)) for (n,*_),q in zip(v,h) if not np.isnan(q) and not -.05<q<.6]; hit=[]
    if len(ob):
        c=ob.mean(1)
        for n,x,y,z in v:
            m=(np.hypot(c[:,0]-x,c[:,1]-y)<1.2)&(c[:,2]>z+.15)&(c[:,2]<z+2)
            if m.any(): hit.append(n)
    if miss or off or hit: bad+=1; print(k,len(v),'no road under',miss[:6],len(miss),'| height',off[:4],'| something there',hit[:5])
print(len(L),'layouts,',sum(map(len,Q.values())),'places,',bad,'layouts with something to look at')
