"""oldrim.py: v101's border patches live in papa's kn5; do they stick out of v102's new Veszprem ground or roads? (0.5 m cells)"""
import sys,numpy as np; sys.path[:0]=['.','bridges']; import kn5r
PA,OLD,VE='out_merged/ajka_bakony_v102/papa_region_scenery.kn5','out_papa/ac_track/papa_region_scenery.kn5',sys.argv[1]
S=.5
def cells(t):
    """t (n,3,3) -> cell keys and heights at cell centres"""
    K,Z=[],[]
    for q in t:
        a,b,c=q; d=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
        if abs(d)<1e-9: continue
        i0,j0=np.floor(q[:,:2].min(0)/S).astype(int); i1,j1=np.floor(q[:,:2].max(0)/S).astype(int)
        I,J=np.meshgrid(np.arange(i0,i1+1),np.arange(j0,j1+1),indexing='ij'); X=(I+.5)*S-a[0]; Y=(J+.5)*S-a[1]
        u=(X*(c[1]-a[1])-Y*(c[0]-a[0]))/d; v=((b[0]-a[0])*Y-(b[1]-a[1])*X)/d; m=(u>=-1e-6)&(v>=-1e-6)&(u+v<=1+1e-6)
        K.append(I[m].astype(np.int64)*1000000+J[m]); Z.append(a[2]+u[m]*(b[2]-a[2])+v[m]*(c[2]-a[2]))
    return np.concatenate(K),np.concatenate(Z)
old={nm for nm,*_ in kn5r.meshes(OLD)}; P=[]; n=0
for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(PA):
    if nm not in old and mt.startswith('terrain') and len(I): P.append(kn5r.xyz(A)[np.asarray(I,np.int64)].astype(float)); n+=1
P=np.concatenate(P); print('added ground meshes in papa',n,'triangles',len(P),'x %.0f..%.0f y %.0f..%.0f'%(P[:,:,0].min(),P[:,:,0].max(),P[:,:,1].min(),P[:,:,1].max()))
if n>3000: sys.exit('too many: names differ, compare in another way')
kp,zp=cells(P); print('patch cells %d = %.0f m2'%(len(kp),len(kp)*S*S))
J=((kp+500000)%1000000)-500000; Ii=(kp-J)//1000000; X,Y=(Ii+.5)*S,(J+.5)*S; Q=np.unique(np.floor(X/20).astype(np.int64)*100000+np.floor(Y/20).astype(np.int64))
def near(t):
    c=t[:,:,:2].mean(1); o=np.zeros(len(t),bool)
    for a in (-20,0,20):
        for b in (-20,0,20): o|=np.isin(np.floor((c[:,0]+a)/20).astype(np.int64)*100000+np.floor((c[:,1]+b)/20).astype(np.int64),Q)
    return o
G,R=[],[]
for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(VE):
    g=mt.startswith('terrain'); r=mt.startswith(('det_street','det_asphalt','road_asphalt','det_gravel','det_dirt'))
    if not (g or r) or not len(I) or not rend: continue
    t=kn5r.xyz(A)[np.asarray(I,np.int64)].astype(float); t=t[near(t)]
    if len(t): (G if g else R).append(t)
for what,L in (('ground',G),('road',R)):
    if not L: print(what,'none near'); continue
    k,z=cells(np.concatenate(L)); o=np.lexsort((-z,k)); k,z=k[o],z[o]; f=np.r_[True,k[1:]!=k[:-1]]; k,z=k[f],z[f]
    i=np.clip(np.searchsorted(k,kp),0,len(k)-1); h=k[i]==kp; d=zp[h]-z[i[h]]
    print(what,'under a patch %.0f m2; patch higher by >2 cm: %.0f m2, >10 cm: %.0f, >50 cm: %.0f, most %.2f'%(h.sum()*S*S,(d>.02).sum()*S*S,(d>.1).sum()*S*S,(d>.5).sum()*S*S,d.max() if len(d) else 0))
    b=d>(.02 if what=='road' else .3); x,y,e=X[h][b],Y[h][b],d[b]; q=np.round(np.c_[x,y]/60).astype(int)
    u,inv,c=np.unique(q,axis=0,return_inverse=True,return_counts=True)
    for j in np.argsort(-c)[:14]: m=inv.ravel()==j; print('   (%.0f,%.0f) %.1f m2 up to %.2f m'%(x[m].mean(),y[m].mean(),c[j]*S*S,e[m].max()))
