import sys,numpy as np; sys.path[:0]=['.','bridges/v102','bridges','bridges/v103']; import road_heights as RH; from prof import roadz
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
D=np.load('bridges/v103/r8_line.npz'); s,q,l,z=(D[k] for k in ('s','q','l','z')); y=np.load('bridges/v103/r8_new.npz')['y']; W,P,A,Q=RH._tables(lambda *a:0); A=A-144.95
RH._smoother=lambda *a:True; dz,ok,cnt,sp=RH.solve(q,l,P,A,Q); ph=l+dz
box=roadz('out_boxtest/vc_varoslod2/ac_track/ajka_devecser_scenery.kn5',q)
SV=[(4300,182.9),(4600,175.9),(4700,172.9),(5150,163.9),(5250,162.9),(5550,177.9),(7610,227.9)]
for a,b in ((4200,6650),(300,9900)):
    k=(s>=a)&(s<=b)&ok
    for n,v in (('LiDAR',l),('v102',z),('second box',box),('new code',y)):
        e=np.abs(v-ph)[k&np.isfinite(v)]
        if len(e)>.6*k.sum(): print('%d-%d m %-10s |line - photos| median %.2f, 90 %% %.2f, max %.2f'%(a,b,n,*np.quantile(e,[.5,.9,1])))
print('against Street View:',' | '.join('%s: %s'%(n,', '.join('%+.1f'%(np.interp(x,s,v)-h) for x,h in SV)) for n,v in (('v102',z),('second box',np.where(np.isfinite(box),box,np.nan)),('new',y))))
fig,ax=plt.subplots(2,1,figsize=(17,11))
for k,(a,b) in enumerate(((300,5000),(5000,9900))):
    m=(s>=a)&(s<=b); ax[k].plot(s[m],l[m],'g',lw=1,label='25 m ground model'); ax[k].plot(s[m],z[m],'r',lw=1.3,label='v102'); ax[k].plot(s[m][::2],ph[m][::2],'b.',ms=4,label='photos (GPS)'); ax[k].plot(s[m],y[m],'k',lw=2,label='v103'); X=[p for p in SV if a<=p[0]<=b]; ax[k].plot([p[0] for p in X],[p[1] for p in X],'m^',ms=10,label='Street View altitude'); ax[k].grid(alpha=.3); ax[k].legend()
plt.tight_layout(); plt.savefig('bridges/v103/r8_final2.png',dpi=70)
