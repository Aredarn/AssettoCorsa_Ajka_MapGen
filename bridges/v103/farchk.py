"""farchk.py <part.npz> <kn5>: the far ground against the near ground and the roads: height differences on a sample"""
import sys,mmap,numpy as np; sys.path[:0]=['bridges/v101']; import drawmerge as D
d=np.load(sys.argv[1]); a=np.r_[0,np.cumsum(d['nA'])]; g=np.r_[0,np.cumsum(d['nG'])]; T=np.concatenate([d['A'][a[q]:a[q+1]][:,:3][d['G'][g[q]:g[q+1]]] for q in range(len(d['nA']))]).astype(float)
f=open(sys.argv[2],'rb'); m=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ); mats,kc,h_,L=D.nodes(m); rg=np.random.default_rng(1); S={'road':[],'ground':[]}
for s,e,nm,q in L:
    if not q or not (q[2][15] and q[2][3]) : continue
    mt=mats[q[2][7]]; k='road' if mt.startswith(('det_street','road_asphalt')) else 'ground' if mt.startswith('terrain_') and nm[:3]!='FAR' and (nm[:4]=='TLN_' or nm[:1].isdigit() and q[2][10]>0) else None
    if k: A=np.ndarray((q[2][5],11),'<f4',m,q[0]); n=min(len(A),max(1,len(A)//(150 if k=='road' else 400))); S[k].append(A[rg.choice(len(A),n,replace=False),:3].astype(float))
C=64.; lo,hi=np.floor(T[:,:,[0,2]].min(1)/C).astype(int),np.floor(T[:,:,[0,2]].max(1)/C).astype(int); G={}
for i,(l,h) in enumerate(zip(lo,hi)):
    for x in range(l[0],h[0]+1):
        for z in range(l[1],h[1]+1): G.setdefault((x,z),[]).append(i)
for k,v in S.items():
    P=np.vstack(v); P=P[rg.choice(len(P),min(len(P),12000),replace=False)]; O=[]
    for p in P:
        ix=G.get((int(p[0]//C),int(p[2]//C)))
        if not ix: O.append(np.nan); continue
        t=T[ix]; b,c=t[:,1]-t[:,0],t[:,2]-t[:,0]; den=b[:,0]*c[:,2]-c[:,0]*b[:,2]; w=p-t[:,0]; u=(w[:,0]*c[:,2]-c[:,0]*w[:,2])/den; r=(b[:,0]*w[:,2]-w[:,0]*b[:,2])/den; j=(u>=-1e-6)&(r>=-1e-6)&(u+r<=1+1e-6); O.append((t[j,0,1]+u[j]*b[j,1]+r[j]*c[j,1]).max()-p[1] if j.any() else np.nan)
    O=np.array(O); q=O[np.isfinite(O)]; print('%-7s %d points, no far ground under %.1f %%; far minus near: median %+.2f, 5..95 %% %+.2f..%+.2f, above it %.1f %%, by more than 1 m %.1f %%'%(k,len(O),100*np.isnan(O).mean(),np.median(q),*np.quantile(q,[.05,.95]),100*(q>0).mean(),100*(q>1).mean()))
    if k=='ground' and '-w' in sys.argv:
        B=P[np.isnan(O)]; print('  missing at',B[rg.choice(len(B),min(10,len(B)),replace=False)].round().tolist()); q=np.floor(B[:,[0,2]]/3000); u,c=np.unique(q,axis=0,return_counts=True); print('  3 km squares:',[(int(x*3000),int(z*3000),int(n)) for (x,z),n in sorted(zip(u,c),key=lambda t:-t[1])[:10]])
        import collections; K=collections.Counter(); W=collections.Counter()
        for s,e,nm,q in L:
            if q and q[2][15] and q[2][3] and mats[q[2][7]].startswith('terrain_'):
                A=np.ndarray((q[2][5],11),'<f4',m,q[0])[:,:3]; r=A[::max(1,len(A)//40)].astype(float); n=0
                for p in r:
                    ix=G.get((int(p[0]//C),int(p[2]//C))); W[nm[:3]+mats[q[2][7]][8:]]+=1
                    if not ix: K[nm[:3]+mats[q[2][7]][8:]]+=1
        print('  no far triangle in the 64 m cell, by mesh kind:',[(a,b,W[a]) for a,b in K.most_common(12)])
