"""bank.py <kn5> <x0,y0,x1,y1>: the ground beside the raised stretches of main roads: heights at the road's edge, 1, 3, 6, 10, 16, 25 m out; slopes, walls, gaps"""
import sys,numpy as np; sys.path[:0]=['.','bridges/v102','bridges','bridges/v103']; import kn5r, road_heights as RH
B=[float(v) for v in sys.argv[2].split(',')]; D=RH._load(); C,N,Z=[],[],[]
for i,Q in D.items():
    m=(np.abs(Q[:,2])>1.5)&(Q[:,0]>B[0])&(Q[:,0]<B[2])&(Q[:,1]>B[1])&(Q[:,1]<B[3])
    if m.sum()<2: continue
    t=np.gradient(Q[:,:2],axis=0); t/=np.maximum(np.hypot(*t.T),1e-9)[:,None]; C.append(Q[m,:2]); N.append(np.c_[-t[:,1],t[:,0]][m]); Z.append(Q[m,2])
C,N,Z=np.vstack(C),np.vstack(N),np.concatenate(Z); OF=np.array([0,3.0,4.6,5.5,7,9,12,16,21,28,36.]); S=np.vstack([C+N*s*o for s in (1,-1) for o in OF]); H=np.full(len(S),np.nan); RD=np.full(len(S),np.nan)
for nm,mt,fl,A,F,lod,rend,bs in kn5r.meshes(sys.argv[1]):
    g=mt.startswith(('terrain_','det_street','road_','det_asphalt','det_gravel','det_paver','det_edge','det_water','det_track')); 
    if not g or not rend or not len(F): continue
    d=np.nonzero(np.hypot(S[:,0]-bs[0],S[:,1]+bs[2])<bs[3]+2)[0]
    if not len(d): continue
    T=kn5r.xyz(A)[np.asarray(F,np.int64)].astype(float); lo,hi=T[:,:,:2].min(1),T[:,:,:2].max(1); R=RD if mt.startswith(('det_street','road_asphalt')) else H
    for k in d:
        q=S[k]
        for t in T[((lo<=q)&(hi>=q)).all(1)]:
            b,c=t[1]-t[0],t[2]-t[0]; den=b[0]*c[1]-c[0]*b[1]
            if abs(den)<1e-9: continue
            p=q-t[0,:2]; u=(p[0]*c[1]-c[0]*p[1])/den; v=(b[0]*p[1]-p[0]*b[1])/den
            if u>=-1e-6 and v>=-1e-6 and u+v<=1+1e-6: z=t[0,2]+u*b[2]+v*c[2]; R[k]=np.nanmax([R[k],z])
n=len(C); H=H.reshape(2,len(OF),n); RD=RD.reshape(2,len(OF),n); top=np.fmax(H,RD); r0=RD[0,0]
print(n,'raised sections; road there',int(np.isfinite(r0).sum()))
for s in (0,1):
    d=top[s]-r0; print('side',s,'height against the road, median (5%..95%) at m out:',' | '.join('%.1f: %.1f (%.1f..%.1f)'%(o,np.nanmedian(d[k]),*np.nanquantile(d[k],[.05,.95])) for k,o in enumerate(OF) if k>1 and np.isfinite(d[k]).any()), '| no ground',[int(np.isnan(top[s][k])[np.isfinite(r0)].sum()) for k in range(len(OF))])
    sl=np.abs(np.diff(top[s],axis=0))/np.diff(OF)[:,None]; w=np.nanmax(sl,axis=0); print('   steepest piece of the bank: median %.0f %%, 95 %% %.0f %%, max %.0f %%, steeper than 1:1 %d'%(100*np.nanmedian(w),100*np.nanquantile(w,.95),100*np.nanmax(w),(w>1).sum()))
    for k in np.argsort(-np.nan_to_num(w))[:4]: print('      (%.0f,%.0f) %.0f %%: '%(*C[k],100*w[k]),np.round(top[s][:,k]-r0[k],1))
