import numpy as np
D=np.load('bridges/v103/hoff_bal_fured.npz'); P,z,l=D['P'],D['z'],D['l']
for x,y in ((30361,-22714),(30361,-22500),(30501,-21475),(30361,-21199),(30426,-23000)):
    k=int(np.hypot(P[:,0]-x,P[:,1]-y).argmin()); print((x,y),'model asl %.1f line asl %.1f'%(l[k]+144.95,z[k]+144.95),'at',P[k].round(),'way',D['id'][k])
