"""how many vertices of a kn5 are exact copies inside their own mesh, per material; and how many would go if normals / tangents within a few degrees counted as the same"""
import sys,collections,numpy as np,mmap; sys.path[:0]=['bridges/v101']; import drawmerge as D
f=open(sys.argv[1],'rb'); m=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ); mats,kc,head,L=D.nodes(m); C=collections.defaultdict(lambda:[0,0,0,0,0]); step=int(sys.argv[2]) if len(sys.argv)>2 else 1
for s,e,nm,d in L[::step]:
    if d is None: continue
    vo,io,h=d; nv=h[5]; A=np.ndarray((nv,11),'<f4',m,vo); k=mats[h[7]]; q=C[k]; q[0]+=nv; q[4]+=h[6]
    q[1]+=len(np.unique(np.ascontiguousarray(A).view('V44')))
    B=np.empty((nv,8),np.int64); B[:,:3]=np.round(A[:,:3]*1000); B[:,3:6]=np.round(A[:,3:6]*20); B[:,6:8]=np.round(A[:,6:8]*2048); q[2]+=len(np.unique(B.view('V64')))
    q[3]+=len(np.unique(B[:,[0,1,2,6,7]].copy().view('V40')))
T=np.array(list(C.values())).sum(0); print('all verts %.2f M, exact %.2f, near-equal normals %.2f, any normal %.2f, tris %.2f'%tuple(T[[0,1,2,3,4]]/1e6))
for k,v in sorted(C.items(),key=lambda k:-k[1][0])[:22]: print('%-20s %6.2f M  exact %5.1f %%  near %5.1f %%  pos+uv %5.1f %%  tris %.2f'%(k,v[0]/1e6,100*v[1]/v[0],100*v[2]/v[0],100*v[3]/v[0],v[4]/1e6))
