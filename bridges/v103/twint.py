import sys,numpy as np
D=np.load('bridges/v103/hoff_bal_fured.npz'); P,z=D['P'],D['z']
for x in (30095.5,30105,30112): pass
m=np.hypot(P[:,0]-30104,P[:,1]+16520)<14
for i in np.unique(D['id'][m]): k=m&(D['id']==i); print(i,P[k].mean(0).round(1),'z %.2f'%z[k].mean())
