"""signcheck.py <kn5> [x0,y0,x1,y1;...]: every sign plate of a kn5 -> how far it stands from the nearest asphalt edge, how many stand on the asphalt, side by side"""
import sys,os,collections,numpy as np; sys.path[:0]=['bridges','.','bridges/v101']; import kn5r
B=[tuple(float(v) for v in b.split(',')) for b in sys.argv[2].split(';')] if len(sys.argv)>2 else None
SG=('det_sg','det_sign_','det_priority','det_warn','det_chevron','det_limit')
inb=lambda P: np.ones(len(P),bool) if B is None else np.any([(P[:,0]>a)&(P[:,0]<c)&(P[:,1]>b)&(P[:,1]<d) for a,b,c,d in B],0)
pl,AS=[],[]
for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(sys.argv[1]):
    if not rend or not len(I): continue
    s=mt.startswith(SG); a=mt.startswith(('road_asph','det_street'))
    if not (s or a): continue
    T=kn5r.xyz(A)[np.asarray(I,np.int64)]
    if s:
        c=T.mean(1); k=inb(c); c=c[k]
        if len(c): pl.append((mt,c))
    else: AS.append(T[inb(T.mean(1))] if B else T)
AS=np.concatenate(AS); M=AS[:,:,:2]
# one plate = triangles within 0.7 m of one another
P=[]
for mt,c in pl:
    key=np.round(c[:,:2]/0.8).astype(int); u,i=np.unique(key,axis=0,return_inverse=True); i=np.ravel(i)
    for j in range(len(u)): P.append((mt,*c[i==j].mean(0)))
X=np.array([p[1:] for p in P]); used=np.zeros(len(X),bool); posts=[]
for i in np.argsort(X[:,0]):
    if used[i]: continue
    k=np.nonzero(~used&(np.hypot(X[:,0]-X[i,0],X[:,1]-X[i,1])<1.0))[0]; used[k]=True; posts.append((X[k].mean(0),sorted({P[j][0] for j in k})))
Q=np.array([p[0] for p in posts]); g=collections.defaultdict(list); lo=np.floor(M.min(1)/16).astype(int); hi=np.floor(M.max(1)/16).astype(int)
for t in range(len(M)):
    for a in range(lo[t,0],hi[t,0]+1):
        for b in range(lo[t,1],hi[t,1]+1): g[a,b].append(t)
def dist(q):
    a,b=np.floor(q[:2]/16).astype(int); t=[i for x in (-1,0,1) for y in (-1,0,1) for i in g.get((a+x,b+y),())]
    if not t: return 99.0
    T=M[t]; z=AS[t][:,:,2].mean(1); T=T[np.abs(z-q[2])<4.5]
    if not len(T): return 99.0
    A_,E=T,np.roll(T,-1,1)-T; W=q[None,None,:2]-A_; cr=E[:,:,0]*W[:,:,1]-E[:,:,1]*W[:,:,0]
    if ((cr>=0).all(1)|(cr<=0).all(1)).any(): return -1.0
    u=np.clip((W*E).sum(2)/np.maximum((E*E).sum(2),1e-9),0,1); return float(np.hypot(*(W-u[:,:,None]*E).transpose(2,0,1)).min())
D=np.array([dist(q) for q in Q]); nn=np.array([np.sort(np.hypot(*(Q[:,:2]-q[:2]).T))[1] if len(Q)>1 else 99 for q in Q])
print('%s: %d posts with plates; on the asphalt %d, 0-0.4 m %d, 0.4-2.2 m %d, 2.2-4 m %d, further %d; closer than 4 m to the next one: %d'%(os.path.dirname(sys.argv[1]),len(Q),(D<0).sum(),((D>=0)&(D<.4)).sum(),((D>=.4)&(D<2.2)).sum(),((D>=2.2)&(D<4)).sum(),(D>=4).sum(),(nn<4).sum()))
if '-v' in sys.argv or len(Q)<400:
    for q,d,p in zip(Q,D,posts):
        if d<.4 or d>=4: print('   (%.0f, %.0f) %.1f m  %s'%(q[0],q[1],d,','.join(p[1])[:90]))
