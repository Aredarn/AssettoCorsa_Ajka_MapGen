"""msim.py <kn5> K,K,...: drawn meshes and triangles in draw range at the busy places, for other weights of plan_merge (counts only, nothing written)"""
import sys,mmap,time,numpy as np; sys.path[:0]=['bridges/v101']; import drawmerge as D, plan_merge as P
f=open(sys.argv[1],'rb'); m=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ); mats,kc,head,L=D.nodes(m); H=np.zeros((len(L),16)); N=[q[2] for q in L]
for i,(s,e,nm,d) in enumerate(L):
    if d: H[i]=d[2]
for i,(s,e,nm,d) in enumerate(L):
    if d and H[i,10]<=0 and H[i,15] and H[i,3] and mats[d[2][7]].startswith(('det_','crop_')) and mats[d[2][7]] not in P.KEEP and not nm[:1].isdigit():
        y=np.ndarray((d[2][5],11),'<f4',m,d[0])[:,1]; far=max(D.NEAR,D.PX*float(np.ptp(y)))
        if far<D.FAR: H[i,10]=far+H[i,14]
PL={'Ajka':(4440,418),'Papa':(-3027,-23864),'Veszprem':(30993,855),'Zirc':(27558,-17711),'8 Devecser':(-2000,-1500),'Kab-hegy':(12500,5800)}
def show(tag,R):
    o=[]
    for n,(x,z) in PL.items():
        q=np.hypot(R[:,0]-x,R[:,1]-z)-R[:,2]; s=(R[:,3]<=0)|(q<R[:,3]); near=s&(q<1230); c=s&(R[:,5]>0)&(q<400)
        if s.sum()>300: o.append('%s %d (%d near) %.1f Mt, shadow %d %.2f Mt'%(n,s.sum(),near.sum(),R[s,4].sum()/1e6,c.sum(),R[c,4].sum()/1e6))
    print(tag,len(R),'|',' | '.join(o),flush=True)
dr=np.array([bool(d and d[2][15] and d[2][3]) for s,e,n,d in L]); single=np.c_[H[:,11],H[:,13],H[:,14],H[:,10],H[:,6],H[:,2]]; show('single',single[dr])
for k in sys.argv[2].split(','):
    P.K=float(k); t=time.time(); G=P.plan(N,H,mats); used=np.zeros(len(L),bool); R=[]
    for key,g in G:
        used[g]=True; c,r=P._ball(H[g][:,[11,12,13]],H[g,14]); R.append((c[0],c[2],r,P.group_lod(H,g,c,r),H[g,6].sum(),H[g,2].max()))
    show('K %6.0f'%P.K,np.vstack([single[dr&~used],np.array(R)])) ; print('   %.0f s'%(time.time()-t))
