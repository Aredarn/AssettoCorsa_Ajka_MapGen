"""mergesim.py hdr.npz [TL] : what merging would give, from headers alone"""
import sys,ast,collections,numpy as np
Z=np.load(sys.argv[1]); R=[k[:-6] for k in Z.files if k.endswith('|names')]; TL=int(sys.argv[2]) if len(sys.argv)>2 else 21800
BIG=int(sys.argv[3]) if len(sys.argv)>3 else 6000; S=float(sys.argv[4]) if len(sys.argv)>4 else 1.0
C=np.array([(4440,418),(-3027,-23864),(30993,855),(27558,-17711),(-2000,-1500),(12500,5800)],float)
def rmax(D): return S*(1400 if D<=0 else 130 if D<=300 else 250 if D<1500 else 450 if D<=2600 else 900)
def D_of(lo,r): return 0 if lo<=0 else lo if lo in(170.0,2200.0) else min((900,1800,4500,5500),key=lambda d:abs(lo-r-d)) if min(abs(lo-r-d) for d in(900,1800,4500,5500))<260 else lo
def ball(X,r):
    lo=(X-r[:,None]).min(0); hi=(X+r[:,None]).max(0); c=(lo+hi)/2; return c,float((np.hypot(*(X-c).T)+r).max())
K=float(sys.argv[6]) if len(sys.argv)>6 else 5000.; E0=float(sys.argv[7]) if len(sys.argv)>7 else 4000.; NV=57000
def split(ix,H,D,out):
    X=H[ix][:,[11,13]]; r=H[ix,14]; c,Rr=ball(X,r); T=H[ix,6].sum(); E=D if D>0 else E0
    ok=len(ix)==1 or (H[ix,5].sum()<=NV and T<=TL and Rr<=S*(6000 if D<=0 else max(0.5*D,150)))
    cost=(E+2*Rr)**2*(1+T/K) if ok else 1e30
    if len(ix)==1: return cost,[(ix,c,Rr)]
    a=int(np.argmax(np.ptp(X,axis=0))); o=ix[np.argsort(X[:,a],kind='stable')]; w=np.cumsum(H[o,6]+50); k=int(np.clip(np.searchsorted(w,w[-1]/2),1,len(o)-1))
    c1,l1=split(o[:k],H,D,out); c2,l2=split(o[k:],H,D,out)
    return (cost,[(ix,c,Rr)]) if cost<=c1+c2 else (c1+c2,l1+l2)
tot=collections.Counter(); inr=np.zeros((2,6)); tri=np.zeros((2,6)); by=collections.defaultdict(lambda:np.zeros((3,6))); dup=0
for r in R:
    H=Z[r+'|H'];N=Z[r+'|names'];M=[ast.literal_eval(m) for m in Z[r+'|M']]
    G=collections.defaultdict(list)
    for i,(n,h) in enumerate(zip(N,H)):
        if not(h[15] and h[3]): continue
        q=np.hypot(C[:,0]-h[11],C[:,1]-h[13])-h[14]; s=(h[10]<=0)|(q<h[10]); inr[0]+=s; tri[0]+=s*h[6]; tot['in']+=1
        mn=M[int(h[7])][0]; D=D_of(h[10],h[14]); k=(mn,D,h[2],h[4],h[8],h[9]); by[mn][0]+=s
        if h[6]>=BIG or mn in('det_water','det_beacon_red'): G[k+(i,)].append(i)
        else: G[k].append(i)
    for k,ix in G.items():
        out=split(np.array(ix),H,k[1],None)[1]
        for ii,c,Rr in out:
            lo=0 if k[1]<=0 else (np.hypot(H[ii,11]-c[0],H[ii,13]-c[1])+H[ii,10]).max()
            q=np.hypot(C[:,0]-c[0],C[:,1]-c[1])-Rr; s=(lo<=0)|(q<lo); t=H[ii,6].sum(); inr[1]+=s; tri[1]+=s*t; tot['out']+=1; by[k[0]][1]+=s; by[k[0]][2]+=s*t
            if len(ii)>1: dup+=sum(H[i,5] for i in ii if N[i][:1].isdigit())
print('drawn',dict(tot),'dup verts %.1fM'%(dup/1e6),'max tri/nv now',max(Z[r+'|H'][:,6].max() for r in R),max(Z[r+'|H'][:,5].max() for r in R))
print(inr.astype(int).tolist(),(inr[1]/inr[0]).round(2)); print((tri/1e6).round(1).tolist(),(tri[1]/tri[0]).round(2))
for k,v in sorted(by.items(),key=lambda t:-t[1][1].mean())[:int(sys.argv[5]) if len(sys.argv)>5 else 25]: print('  %-22s'%k,v[0].astype(int),v[1].astype(int),(v[2]/1e6).round(2))
