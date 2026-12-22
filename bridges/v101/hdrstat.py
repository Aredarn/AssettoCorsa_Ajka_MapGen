import sys,ast,numpy as np
Z=np.load(sys.argv[1]); R=[k[:-6] for k in Z.files if k.endswith('|names')]
P={'Ajka':(4440,418),'Papa':(-3027,-23864),'Vesz':(30993,855),'Zirc':(27558,-17711),'8Dev':(-2000,-1500),'Kab':(12500,5800)}
# cols: depth act cs vis tr nv ntri mat layer lin lout x y z r rend
rows=[]
for r in R:
    H=Z[r+'|H'];N=Z[r+'|names'];M=[ast.literal_eval(m) for m in Z[r+'|M']]
    for n,h in zip(N,H): rows.append((r,n,M[int(h[7])][0],M[int(h[7])][1],*h))
import collections
A=np.array([q[4:] for q in rows],float); mt=np.array([q[2] for q in rows]); nm=np.array([q[1] for q in rows]); sh=np.array([q[3] for q in rows]); rg=np.array([q[0] for q in rows])
d=(A[:,15]>0)&(A[:,3]>0); phys=np.array([n[:1].isdigit() for n in nm]); 
print('drawn',d.sum(),'phys named drawn',(d&phys).sum(),'depths',np.unique(A[:,0]),'layers',np.unique(A[:,8]),'act',np.unique(A[:,1]))
inr=np.zeros((len(A),6),bool)
for j,(x,z) in enumerate(P.values()):
    q=np.hypot(A[:,11]-x,A[:,13]-z)-A[:,14]; inr[:,j]=d&((A[:,10]<=0)|(q<A[:,10]))
print('in range',inr.sum(0),'tri',(inr*A[:,6:7]).sum(0)/1e6)
g=collections.defaultdict(list)
for i in np.nonzero(d)[0]: g[(mt[i],)].append(i)
print('%-24s %-14s %6s %8s %7s %6s  %-24s in-range per spot'%('mat','shader','n','Mtri','med','rmed','lout'))
for k,v in sorted(g.items(),key=lambda t:-inr[t[1]].sum()/6)[:60]:
    v=np.array(v); lo,c=np.unique(A[v][:,10],return_counts=True); o=np.argsort(-c)[:4]
    li=np.unique(A[v][:,9])
    print('%-24s %-14s %6d %8.2f %7d %6.0f  %-34s %s lin %s cs %s tr %s phys %d'%(k[0],sh[v[0]],len(v),A[v,6].sum()/1e6,np.median(A[v,6]),np.median(A[v,14]),' '.join('%d:%d'%(lo[q],c[q]) for q in o),inr[v].sum(0),li[:4],np.unique(A[v,2]),np.unique(A[v,4]),phys[v].sum()))
