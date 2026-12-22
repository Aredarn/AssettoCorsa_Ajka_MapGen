import sys,numpy as np; sys.path[:0]=['bridges/v101','bridges']; import kn5r, farcut as FC
x0,y0,x1,y1=map(float,sys.argv[2].split(",")); D={}
for nm,mt,fl,A,F,lod,rend,bs in kn5r.meshes(sys.argv[1]):
    if not rend or not mt.startswith(("terrain","road_","det_street")) or np.hypot((x0+x1)/2-bs[0],(y0+y1)/2+bs[2])>bs[3]+40: continue
    T=kn5r.xyz(A)[np.asarray(F,np.int64)]; k=(T[:,:,0].max(1)>x0)&(T[:,:,0].min(1)<x1)&(T[:,:,1].max(1)>y0)&(T[:,:,1].min(1)<y1)
    if not k.any(): continue
    for kk,z,_ in FC.cells(T[k]):
        for a,b in zip(kk.tolist(),z.tolist()):
            if b>D.get(a,(-1e9,))[0]: D[a]=(b,mt[:4])
for y in np.arange(y1,y0-1,-3):
    r=[]
    for x in np.arange(x0,x1+1,3):
        v=D.get(int(FC.key(int(np.floor(x/.5)),int(np.floor(y/.5))))); r.append("%6.2f%s"%(v[0],"r" if v[1]!="terr" else " ") if v else "   -   ")
    print("y %4.0f"%y,*r)
print("x from",x0)
