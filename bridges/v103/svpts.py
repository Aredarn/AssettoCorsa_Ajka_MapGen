import sys,json,numpy as np; sys.path[:0]=['.','bridges/v102','bridges','vendor']; from lidprof import *; import road_heights as RH
D=RH._load(); A=np.vstack(list(D.values()))
for c in sys.argv[1:]:
    x,y=(float(v) for v in c.split(',')); i,Q=min(D.items(),key=lambda t:np.hypot(t[1][:,0]-x,t[1][:,1]-y).min()); k=int(np.hypot(Q[:,0]-x,Q[:,1]-y).argmin())
    # walk along the known points of all ways near
    m=np.hypot(A[:,0]-x,A[:,1]-y)<330; B=A[m]; print('==',c,'way',i)
    for r in (0,120,240,320):
        w=np.abs(np.hypot(B[:,0]-x,B[:,1]-y)-r)<8; 
        for p in B[w][:: max(1,w.sum()//2)][:2]: lo,la=ll.transform(p[0]+OX,p[1]+OY); z=float(lidar(p[:2])[0])+B_ if False else float(lidar(p[:2])[0])+144.95; print('  r %3d (%.0f,%.0f) %.6f,%.6f model %.1f corrected %.1f'%(r,p[0],p[1],la,lo,z,z+p[2]))
