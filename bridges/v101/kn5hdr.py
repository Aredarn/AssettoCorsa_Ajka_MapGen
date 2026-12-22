"""kn5hdr.py <track dir> <out.npz>: every mesh node's header of all *scenery.kn5 / far_*.kn5 (no vertex data): cached for analysis"""
import sys,struct,glob,os,numpy as np
def read(f):
    h=open(f,'rb',buffering=1<<14); L=[]
    I=lambda: struct.unpack('<i',h.read(4))[0]
    S=lambda: h.read(I()).decode('utf8','replace')
    h.read(6); v=I()
    if v>5: I()
    for _ in range(I()): I(); S(); h.seek(I(),1)
    M=[]
    for _ in range(I()):
        n=S(); s=S(); bl,at=h.read(2)
        if v>4: I()
        pr=[]
        for _ in range(I()): q=S(); pr.append((q,struct.unpack('<10f',h.read(40))[0]))
        tx=[]
        for _ in range(I()): q=S(); I(); tx.append((q,S()))
        M.append((n,s,bl,at,tuple(pr),tuple(tx)))
    def node(depth):
        t=I(); n=S(); c=I(); a=h.read(1)[0]
        if t==1: h.read(64)
        else:
            cs,vis,tr=h.read(3); nv=I(); h.seek(nv*44,1); ni=I(); h.seek(ni*2,1); m=I(); ly=I(); q=struct.unpack('<6f',h.read(24)); r=h.read(1)[0]
            L.append((n,depth,a,cs,vis,tr,nv,ni//3,m,ly,*q,r))
        for _ in range(c): node(depth+1)
    sys.setrecursionlimit(100000); node(0)
    return M,L
out={}
for f in sorted(glob.glob(sys.argv[1]+'/*scenery.kn5')+glob.glob(sys.argv[1]+'/far_*.kn5')):
    M,L=read(f); k=os.path.basename(f)[:-4]
    out[k+'|names']=np.array([l[0] for l in L]); out[k+'|H']=np.array([l[1:] for l in L],float); out[k+'|M']=np.array([repr(m) for m in M]); print(k,len(L),len(M),flush=True)
np.savez_compressed(sys.argv[2],**out)
