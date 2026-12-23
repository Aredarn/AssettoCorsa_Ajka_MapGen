"""built.py <out> <kn5...>: the BUILT road's middle against the OSM line: every 5 m the asphalt's left and right edge on the normal (0.25 m steps, +-9 m). Main roads, and unclassified"""
import sys,json,numpy as np; sys.path[:0]=['.','bridges/v102','bridges','bridges/v103','vendor']; import kn5r, road_heights as RH
RH.MAIN=("motorway","trunk","primary","secondary","tertiary","unclassified"); W,P,A,Q=RH._tables(lambda *a:0); CH=RH._chains(W)
S,N,I,L_=[],[],[],[]
for n,seq in enumerate(CH):
    L=np.vstack([W[i][1][::-1] if r else W[i][1] for i,r in seq]); L=L[np.r_[True,np.hypot(*np.diff(L,axis=0).T)>.05]]; s=np.r_[0,np.cumsum(np.hypot(*np.diff(L,axis=0).T))]
    if s[-1]<150: continue
    g=np.arange(0,s[-1],5.); G=np.c_[np.interp(g,s,L[:,0]),np.interp(g,s,L[:,1])]; t=np.gradient(G,axis=0); t=np.array([np.convolve(t[:,k],np.ones(3)/3,'same') for k in (0,1)]).T if len(t)>3 else t; t/=np.maximum(np.hypot(*t.T),1e-9)[:,None]
    S.append(G); N.append(np.c_[-t[:,1],t[:,0]]); I.append(np.full(len(g),n)); L_.append(g)
S,N,I,L_=np.vstack(S),np.vstack(N),np.concatenate(I),np.concatenate(L_); off=np.arange(-9,9.01,.25); print(len(S),'sections')
hit=np.zeros((len(S),len(off)),bool); c=25.; key=lambda x,y:(np.floor(x/c).astype(np.int64)+50000)*1000003+np.floor(y/c).astype(np.int64)+50000
ks=key(S[:,0],S[:,1]); so=np.argsort(ks); ks=ks[so]
for f in sys.argv[2:]:
    for nm,mt,fl,A_,F,lod,rend,bs in kn5r.meshes(f):
        if not len(F) or not rend or not mt.startswith(('road_asphalt','det_street','det_asphalt','det_gravel')): continue
        T=kn5r.xyz(A_)[np.asarray(F,np.int64)][:,:,:2].astype(float); d=(T[:,1,0]-T[:,0,0])*(T[:,2,1]-T[:,0,1])-(T[:,1,1]-T[:,0,1])*(T[:,2,0]-T[:,0,0]); T=T[np.abs(d)>1e-6]
        if not len(T): continue
        lo,hi=T.min(1),T.max(1); box=[key(np.array([x]),np.array([y]))[0] for x in np.arange(lo[:,0].min()-c-9,hi[:,0].max()+c+9,c) for y in np.arange(lo[:,1].min()-c-9,hi[:,1].max()+c+9,c)]
        a,b=np.searchsorted(ks,box),np.searchsorted(ks,box,'right'); w=np.concatenate([so[i:j] for i,j in zip(a,b)]) if (b>a).any() else []
        for q in w:
            p=S[q]; m=(lo[:,0]<p[0]+9)&(hi[:,0]>p[0]-9)&(lo[:,1]<p[1]+9)&(hi[:,1]>p[1]-9)
            if not m.any(): continue
            X=p+N[q]*off[:,None]; t=T[m]; e0=t[:,1]-t[:,0]; e1=t[:,2]-t[:,0]; D=e0[:,0]*e1[:,1]-e1[:,0]*e0[:,1]; v=X[:,None]-t[None,:,0]
            u=(v[...,0]*e1[:,1]-e1[:,0]*v[...,1])/D; r=(e0[:,0]*v[...,1]-v[...,0]*e0[:,1])/D; hit[q]|=((u>=-1e-6)&(r>=-1e-6)&(u+r<=1+1e-6)).any(1)
    print(f,int(hit.any(1).sum()),flush=True)
mid=len(off)//2; Lf,Rt=np.full(len(S),np.nan),np.full(len(S),np.nan)
near=np.array([mid+k for k in sorted(range(-10,11),key=abs)])
for q in range(len(S)):
    h=hit[q]; s0=next((k for k in near if h[k]),None)
    if s0 is None: continue
    a=b=s0
    while a>0 and h[a-1]: a-=1
    while b<len(off)-1 and h[b+1]: b+=1
    Rt[q],Lf[q]=off[a],off[b]
np.savez(sys.argv[1],S=S,N=N,I=I,s=L_,L=Lf,R=Rt)
