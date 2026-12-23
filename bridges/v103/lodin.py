"""do the game's own tracks use lodIn (a coarse twin that takes over from a fine one)? reads node headers only"""
import sys,struct,glob,os
def read(f):
    h=open(f,'rb',buffering=1<<16); out=[]
    I=lambda: struct.unpack('<i',h.read(4))[0]
    S=lambda: h.read(I()).decode('utf8','replace')
    if h.read(6)!=b'sc6969': return out
    v=I()
    if v>5: I()
    for _ in range(I()): I(); S(); h.seek(I(),1)
    for _ in range(I()):
        S(); S(); h.read(2)
        if v>4: I()
        for _ in range(I()): S(); h.read(40)
        for _ in range(I()): S(); I(); S()
    def node():
        t=I(); n=S(); c=I(); h.read(1)
        if t==1: h.read(64)
        elif t==2:
            h.read(3); nv=I(); h.seek(nv*44,1); ni=I(); h.seek(ni*2,1); I(); I(); q=struct.unpack('<6f',h.read(24)); h.read(1); out.append((n,q[0],q[1],nv,q[2:6]))
        elif t==3:
            h.read(3); 
            for _ in range(I()): S(); h.read(64)
            nv=I(); h.seek(nv*76,1); ni=I(); h.seek(ni*2,1); I(); I(); h.read(8)
        else: raise ValueError(t)
        for _ in range(c): node()
    sys.setrecursionlimit(100000); node(); return out
T='G:/SteamLibrary/steamapps/common/assettocorsa/content/tracks/'
for t in sys.argv[1:]:
    for f in sorted(glob.glob(T+t+'/*.kn5')):
        if os.path.getsize(f)<3e6: continue
        try: R=read(f)
        except Exception as e: print(t,os.path.basename(f),'not read:',type(e).__name__); continue
        a=[r for r in R if r[1]>0]; b=[r for r in R if r[2]>0]
        print(t,os.path.basename(f),len(R),'meshes, lodIn > 0:',len(a),'lodOut > 0:',len(b))
        for r in a[:4]:
            tw=[q for q in R if abs(q[2]-r[1])<1 and sum((x-y)**2 for x,y in zip(q[4][:3],r[4][:3]))<100]; print('     ',r[0],'in %.0f out %.0f, %d points; fine partner:'%(r[1],r[2],r[3]),[(q[0],q[3],round(q[2])) for q in tw[:2]])
