import sys,numpy as np; sys.path[:0]=['.']; import seam_fill as SL
L={r:{k:v for k,v in np.load('bridges/v102/nsq_%s.npz'%r).items()} for r in('veszprem_region','ajka_ext','papa_region','bakony_region','ajka_devecser')}
u=lambda d,f=lambda k:True: np.unique(np.concatenate([v for k,v in d.items() if f(k)]))
sa=SL._grow(u(L['veszprem_region'])); print('own',len(sa))
for r in L:
    if r!='veszprem_region':
        b=u(L[r]); print(r,len(b),'zone',len(np.intersect1d(sa,SL._grow(b))),{k:len(np.intersect1d(sa,SL._grow(v))) for k,v in L[r].items() if len(np.intersect1d(sa,SL._grow(v)))>150})
N=np.intersect1d(sa,SL._grow(np.unique(np.concatenate([u(L[r]) for r in L if r!='veszprem_region'])))); K=SL.K; print('zone',len(N),'grown',len(SL._grow(N)))
h=lambda s:np.c_[(s//K*80-K//2)*.5,(s%K*80-K//2)*.5]
q=h(N); H,_,_=np.histogram2d(q[:,0],q[:,1],bins=[np.arange(10000,44001,2000),np.arange(-16000,24001,2000)]); 
for j in range(H.shape[1])[::-1]: print('%6d'%(-16000+2000*j),' '.join('%4d'%v for v in H[:,j]))
