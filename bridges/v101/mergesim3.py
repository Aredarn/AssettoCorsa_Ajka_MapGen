import sys,ast,numpy as np
sys.path.insert(0,'bridges/v101'); import plan_merge as P
Z=np.load(sys.argv[1]); R=[k[:-6] for k in Z.files if k.endswith('|names')]
for a in sys.argv[2:]: k,v=a.split('='); setattr(P,k,float(v))
S={'Ajka':(4440,418),'Papa':(-3027,-23864),'Vesz':(30993,855),'Zirc':(27558,-17711),'8Dev':(-2000,-1500),'Kab':(12500,5800)}; C=np.array(list(S.values()),float)
def count(B):   # B: x z r lout tri cast -> per spot: in range n, tri; in view (mean of 12 headings, 75 deg) n, tri; casters within 400 m n, tri
    o=[]
    for x,z in C:
        dx,dz=B[:,0]-x,B[:,1]-z; d=np.hypot(dx,dz); q=d-B[:,2]; s=(B[:,3]<=0)|(q<B[:,3]); v=[]
        az=np.arctan2(dz,dx); w=np.where(d>B[:,2],np.arcsin(np.clip(B[:,2]/np.maximum(d,1),0,1)),np.pi)
        for h in np.arange(12)*np.pi/6:
            f=s&(np.abs((az-h+np.pi)%(2*np.pi)-np.pi)<np.radians(37.5)+w); v.append((f.sum(),B[f,4].sum()))
        c=s&(B[:,5]>0)&(q<400); o.append((s.sum(),B[s,4].sum()/1e6,*np.mean(v,0)/(1,1e6),c.sum(),B[c,4].sum()/1e6))
    return np.array(o)
b=[];a=[];dup=0;n0=n1=0
for r in R:
    H=Z[r+'|H'];N=Z[r+'|names'];M=[ast.literal_eval(m)[0] for m in Z[r+'|M']]
    d=(H[:,15]>0)&(H[:,3]>0); f=H[:,[11,13,14,10,6,2]]; b.append(f[d]); g=P.plan(N,H,M); u=np.zeros(len(H),bool)
    for k,ix in g:
        u[ix]=1; c,Rr=P._ball(H[ix][:,11:14],H[ix,14]); a.append([[c[0],c[2],Rr,P.group_lod(H,ix,c,Rr),H[ix,6].sum(),k[2]]]); dup+=sum(H[i,5] for i in ix if N[i][:1].isdigit())
    a.append(f[d&~u]); n0+=len(H); n1+=len(H)-sum(1 for i in np.nonzero(u)[0] if not N[i][:1].isdigit())+len(g)
b=np.vstack(b);a=np.vstack(a)
print('drawn meshes %d -> %d, nodes %d -> %d, collision copies %.1fM vertices (%.0f MB)'%(len(b),len(a),n0,n1,dup/1e6,dup*44/2**20))
x,y=count(b),count(a)
for i,s in enumerate(S): print('%-5s in range %6d -> %5d (%.2f)  Mtri %.1f -> %.1f | in view %5d -> %5d  Mtri %.1f -> %.1f | casters 400 m %4d -> %4d  Mtri %.2f -> %.2f'%(s,x[i,0],y[i,0],y[i,0]/x[i,0],x[i,1],y[i,1],x[i,2],y[i,2],x[i,3],y[i,3],x[i,4],y[i,4],x[i,5],y[i,5]))
import collections
T=collections.defaultdict(lambda:np.zeros(12))
for r in R:
    H=Z[r+'|H'];N=Z[r+'|names'];M=[ast.literal_eval(m)[0] for m in Z[r+'|M']]; g=P.plan(N,H,M); u=np.zeros(len(H),bool)
    def add(mn,D,x,z,Rr,lo,j,phys):
        q=np.hypot(C[:,0]-x,C[:,1]-z)-Rr; s=(lo<=0)|(q<lo); c='terrain' if mn.startswith('terrain') else 'road' if mn.startswith('road') else 'tree' if mn[:4] in('tree','crop') else mn if mn in P.KEEP else 'det'
        T[(c,D)][j:j+6]+=s
    for k,ix in g:
        u[ix]=1; c,Rr=P._ball(H[ix][:,11:14],H[ix,14]); add(M[k[0]],k[1],c[0],c[2],Rr,P.group_lod(H,ix,c,Rr),6,0)
    for i in np.nonzero((H[:,15]>0)&(H[:,3]>0))[0]:
        h=H[i]; D=P.lod_class(h[10],h[14]); add(M[int(h[7])],D,h[11],h[13],h[14],h[10],0,0)
        if not u[i]: add(M[int(h[7])],D,h[11],h[13],h[14],h[10],6,0)
for k,v in sorted(T.items(),key=lambda t:-t[1][6]): print('  ',k,v[:6].astype(int),'->',v[6:].astype(int))
