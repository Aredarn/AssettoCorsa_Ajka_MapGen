import sys,numpy as np; sys.path[:0]=['.']
import dual as DU
for n,c in enumerate(DU.corridors()):
    s=np.arange(0,c["L"][-1],50.0); C=DU._pos(c,s,np.zeros(len(s))); e=DU._ease(c,s)
    g=np.interp(s,c["L"],c["sep"])-DU.W
    print(n,"len %.0f"%c["L"][-1],"from",C[0].round(),"to",C[-1].round(),"gap>0.8 & full: %.0f m"%(((g>0.8)&(e>0.99)).sum()*50))
