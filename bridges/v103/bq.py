"""the quads of det_bld: how big, how many share an edge in one plane with the same picture going on"""
import sys,mmap,numpy as np; sys.path[:0]=['bridges/v101']; import drawmerge as D
f=open(sys.argv[1],'rb'); m=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ); mats,kc,head,L=D.nodes(m); S=[];U=[]; k=0
for s,e,nm,d in L:
    if d and mats[d[2][7]]=='det_bld':
        k+=1
        if k%6: continue
        A=np.ndarray((d[2][5],11),'<f4',m,d[0]); F=np.ndarray((d[2][6],3),'<u2',m,d[1]); T=A[F][:,:,:3].astype(float); a=np.linalg.norm(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]),axis=1)/2; S.append(a*2); q=A[F][:,:,6:8]; U.append(np.c_[q.min(1),q.max(1)])
a=np.concatenate(S); U=np.vstack(U); print('quads',len(a)//2,'area m2 quantiles',np.quantile(a,[.05,.25,.5,.75,.95]).round(3)); 
c=np.round(U*64)/64; u,n=np.unique(c,axis=0,return_counts=True); o=np.argsort(-n)[:25]
for i in o: g=(c==u[i]).all(1); print('uv %s  %5.1f %%  median area %.3f'%(u[i],100*n[i]/len(a),np.median(a[g])))
