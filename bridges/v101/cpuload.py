"""python cpuload.py <track dir>: how many meshes the game must look at / draw per frame, from the kn5 node headers only (vertex data is skipped)"""
import sys,struct,glob,os,json
import numpy as np
from concurrent.futures import ThreadPoolExecutor
def read(f):
    h=open(f,'rb',buffering=1<<16); out=[]
    I=lambda: struct.unpack('<i',h.read(4))[0]
    S=lambda: h.read(I()).decode('utf8','replace')
    assert h.read(6)==b'sc6969'; v=I()
    if v>5: I()
    for _ in range(I()): I(); S(); h.seek(I(),1)
    mats=[]
    for _ in range(I()):
        n=S(); s=S(); h.read(2); 
        if v>4: I()
        for _ in range(I()): S(); h.read(40)
        for _ in range(I()): S(); I(); S()
        mats.append((n,s))
    def node():
        t=I(); n=S(); c=I(); act=h.read(1)
        if t==1: h.read(64)
        elif t==2:
            cs,vis,tr=h.read(3); nv=I(); h.seek(nv*44,1); ni=I(); h.seek(ni*2,1); m=I(); I(); lin,lout,x,y,z,r=struct.unpack('<6f',h.read(24)); ren=h.read(1)[0]
            out.append((x,z,r,lout,ni//3,m,cs,ren and vis,tr))
        else: raise SystemExit('type %d'%t)
        for _ in range(c): node()
    sys.setrecursionlimit(100000); node()
    return f,mats,np.array(out,float)
F=sorted(glob.glob(sys.argv[1]+'/*scenery.kn5'))
with ThreadPoolExecutor(5) as ex: R=list(ex.map(read,F))
A=[];K=[]
for f,m,a in R:
    A.append(a); K+=[m[int(q)][0] for q in a[:,5]]
    print(os.path.basename(f),len(a),'meshes, drawn',int(a[:,7].sum()))
A=np.vstack(A); K=np.array(K); d=A[:,7]>0
print('ALL',len(A),'drawn',int(d.sum()),'cast shadows',int((d&(A[:,6]>0)).sum()),'transparent',int((d&(A[:,8]>0)).sum()),'no draw distance',int((d&(A[:,3]<=0)).sum()),'Mtri',round(A[d,4].sum()/1e6,1))
P={'Ajka kozpont':(4440,418),'Papa':(-3027,-23864),'Veszprem':(30993,855),'Zirc':(27558,-17711),'8-as Devecser':(-2000,-1500),'Kab-hegy':(12500,5800)}
for n,(x,z) in P.items():
    q=np.hypot(A[:,0]-x,A[:,1]-z)-A[:,2]; s=d&((A[:,3]<=0)|(q<A[:,3])); c=s&(A[:,6]>0)&(q<400)
    print('%-14s in draw range %6d (%.1f Mtri), shadow casters within 400 m %5d'%(n,s.sum(),A[s,4].sum()/1e6,c.sum()))
u,cn=np.unique(K[d],return_counts=True)
for i in np.argsort(-cn)[:14]: print('  %-22s %6d  median tris %d'%(u[i],cn[i],np.median(A[d,4][K[d]==u[i]])))
