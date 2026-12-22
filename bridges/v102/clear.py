"""clear.py <kn5> <x,y,r>: road surfaces lying above each other round a place (clearance under a bridge), on a 1 m net"""
import sys,numpy as np; sys.path[:0]=['.','bridges']; import kn5r, seam_fill as SL
x,y,r=(float(v) for v in sys.argv[2].split(',')); T=[]
for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(sys.argv[1]):
    if len(I) and mt.startswith(('det_street','det_asphalt','road_asphalt','det_gravel')) and rend:
        t=kn5r.xyz(A)[np.asarray(I,np.int64)]; k=(t[:,:,0].max(1)>x-r)&(t[:,:,0].min(1)<x+r)&(t[:,:,1].max(1)>y-r)&(t[:,:,1].min(1)<y+r)
        if k.any(): T.append(t[k])
T=np.concatenate(T).astype(float); g=np.arange(-r,r+.1,1.); X,Y=np.meshgrid(x+g,y+g,indexing='ij'); hits=[[] for _ in range(X.size)]
P=np.c_[X.ravel(),Y.ravel()]
for t in T:
    a,b,c=t[:,:2]; d=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    if abs(d)<1e-6: continue
    k=np.nonzero((P>=t[:,:2].min(0)-.01).all(1)&(P<=t[:,:2].max(0)+.01).all(1))[0]
    if not len(k): continue
    q=P[k]-a; u=(q[:,0]*(c[1]-a[1])-q[:,1]*(c[0]-a[0]))/d; v=((b[0]-a[0])*q[:,1]-(b[1]-a[1])*q[:,0])/d; m=(u>=-1e-6)&(v>=-1e-6)&(u+v<=1+1e-6)
    for i,z in zip(k[m],t[0,2]+u[m]*(t[1,2]-t[0,2])+v[m]*(t[2,2]-t[0,2])): hits[i].append(z)
o=[]
for p,h in zip(P,hits):
    if len(h)>1:
        h=sorted(h)
        if h[-1]-h[0]>1.5: o.append((p[0],p[1],h[0],h[-1]))
o=np.array(o); one=np.array([(p[0],p[1],h[0]) for p,h in zip(P,hits) if h and max(h)-min(h)<.5])
print(sys.argv[1].split('/')[-3] if 'ac_track' in sys.argv[1] else sys.argv[1].split('/')[1], 'cells above each other',len(o), 'gap road to road min %.2f median %.2f max %.2f | lower %.2f..%.2f upper %.2f..%.2f'%((o[:,3]-o[:,2]).min(),np.median(o[:,3]-o[:,2]),(o[:,3]-o[:,2]).max(),o[:,2].min(),o[:,2].max(),o[:,3].min(),o[:,3].max()) if len(o) else '', '| single surfaces %.2f..%.2f'%(one[:,2].min(),one[:,2].max()) if len(one) else '')
