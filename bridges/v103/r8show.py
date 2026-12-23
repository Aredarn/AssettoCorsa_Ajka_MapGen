import sys,numpy as np; sys.path[:0]=['bridges/v102','bridges','bridges/v103']; from lidprof import *; import wayz
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
D=np.load(sys.argv[1]); I,S,Q,L,Z=(D[k] for k in 'ISQLZ')
# order all samples west to east along the road: join ways end to end
W=wayz.ways('8',(8000,2500,16000,6500)); left=dict(W); cur=min(left,key=lambda i:left[i][1][:,0].min()); T=[]
P=left.pop(cur)[1]; P=P if P[0,0]<P[-1,0] else P[::-1]; T=[P]
while True:
    e=T[-1][-1]; c=[(min(np.hypot(*(p[0]-e)),np.hypot(*(p[-1]-e))),i) for i,(t,p) in left.items()]
    if not c or min(c)[0]>1: break
    d,i=min(c); p=left.pop(i)[1]; T.append(p if np.hypot(*(p[0]-e))<np.hypot(*(p[-1]-e)) else p[::-1])
P=np.vstack(T); s,q=along(P,10.); l=lidar(q); from prof import roadz; z=roadz('out_merged/ajka_bakony_v102/ajka_devecser_scenery.kn5',q); print('strung',s[-1],'left over',len(left))
np.savez('bridges/v103/r8_line.npz',s=s,q=q,l=l,z=z)
fig,ax=plt.subplots(3,1,figsize=(18,12)); n=len(s)//3+1
for k in range(3):
    a=slice(k*n,(k+1)*n); ax[k].plot(s[a],l[a],'g',lw=1,label='LiDAR'); ax[k].plot(s[a],z[a],'r',lw=1.3,label='built v102'); ax[k].grid(alpha=.3); ax[k].legend()
    for j in range(k*n,min((k+1)*n,len(s)),25): ax[k].annotate('%.0f'%q[j,0],(s[j],np.nanmin(l[a])),fontsize=7)
plt.tight_layout(); plt.savefig('bridges/v103/r8_vl.png',dpi=70); g=np.gradient(z,s)*100; print('built minus lidar: med %.2f p95 %.2f max %.2f'%tuple(np.nanquantile(abs(z-l),[.5,.95,1]))); print('grade: p95 %.1f max %.1f'%tuple(np.nanquantile(abs(g),[.95,1])))
