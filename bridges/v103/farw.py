import sys,mmap,collections,numpy as np; sys.path[:0]=['bridges/v101']; import drawmerge as D
d=np.load(sys.argv[1]); a=np.r_[0,np.cumsum(d['nA'])]; g=np.r_[0,np.cumsum(d['nG'])]; T=np.concatenate([d['A'][a[q]:a[q+1]][:,:3][d['G'][g[q]:g[q+1]]] for q in range(len(d['nA']))]).astype(float)
R=np.zeros((6000,6000),bool); X0,Z0,S=-30000,-55000,16.      # 16 m raster of the far ground
for t in T:
    x0,x1=t[:,0].min(),t[:,0].max(); z0,z1=t[:,2].min(),t[:,2].max(); n=int(max(x1-x0,z1-z0)//8)+2; u,v=np.meshgrid(np.linspace(0,1,n),np.linspace(0,1,n)); m=u+v<=1; p=t[0]+(t[1]-t[0])*u[m][:,None]+(t[2]-t[0])*v[m][:,None]; R[((p[:,2]-Z0)//S).astype(int),((p[:,0]-X0)//S).astype(int)]=True
f=open(sys.argv[2],'rb'); m=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ); mats,kc,h_,L=D.nodes(m); O=[]
for s,e,nm,q in L:
    if q and q[2][15] and q[2][3] and mats[q[2][7]].startswith('terrain_') and (nm[:4]=='TLN_' or nm[:1].isdigit() and q[2][10]>0):
        A=np.ndarray((q[2][5],11),'<f4',m,q[0]).astype(float); F=np.ndarray((q[2][6],3),'<u2',m,q[1]); t=A[F][:,:,:3]; ar=.5*np.abs((t[:,1,0]-t[:,0,0])*(t[:,2,2]-t[:,0,2])-(t[:,2,0]-t[:,0,0])*(t[:,1,2]-t[:,0,2])); c=t.mean(1); k=R[((c[:,2]-Z0)//S).astype(int),((c[:,0]-X0)//S).astype(int)]; O.append((ar[~k].sum(),ar.sum(),q[2][6],nm,mats[q[2][7]],*c.mean(0)[[0,2]]))
O.sort(reverse=True); print('ground that switches %.1f km2, without far ground %.3f km2 (%.2f %%)'%(sum(o[1] for o in O)/1e6,sum(o[0] for o in O)/1e6,100*sum(o[0] for o in O)/sum(o[1] for o in O)))
for o in O[:8]: print('  %.0f of %.0f m2, %d triangles %s %s (%.0f,%.0f)'%o)
