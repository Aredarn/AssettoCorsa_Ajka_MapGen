import sys,numpy as np; sys.path[:0]=['.']
import dual as DU
for ci,c in enumerate(DU.corridors()):
    print("corridor",ci,"L %.0f"%c["L"][-1],"meet",c["meet"],"start",c["P"][0].round(),"end",c["P"][-1].round())
    for s in list(range(0,400,20))+[c["L"][-1]-x for x in (300,200,150,100,60,30,0)]:
        p=DU._pos(c,np.array([s]),np.zeros(1))[0]
        print("  s %6.0f  (%7.0f,%6.0f)  sep %.2f  gap %.2f ease %.2f"%(s,p[0],p[1],np.interp(s,c["L"],c["sep"]),np.interp(s,c["L"],c["sep"])-DU.W,DU._ease(c,np.array([s]))[0]))
