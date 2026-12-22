s=open("bridges/v101/mergesim.py",encoding="utf-8").read()
a=s.index("def split("); b=s.index("tot=collections")
s=s[:a]+'''K=float(sys.argv[6]) if len(sys.argv)>6 else 5000.; E0=float(sys.argv[7]) if len(sys.argv)>7 else 4000.; NV=57000
def split(ix,H,D,out):
    X=H[ix][:,[11,13]]; r=H[ix,14]; c,Rr=ball(X,r); T=H[ix,6].sum(); E=D if D>0 else E0
    ok=len(ix)==1 or (H[ix,5].sum()<=NV and T<=TL and Rr<=S*(6000 if D<=0 else max(0.5*D,150)))
    cost=(E+2*Rr)**2*(1+T/K) if ok else 1e30
    if len(ix)==1: return cost,[(ix,c,Rr)]
    a=int(np.argmax(np.ptp(X,axis=0))); o=ix[np.argsort(X[:,a],kind='stable')]; w=np.cumsum(H[o,6]+50); k=int(np.clip(np.searchsorted(w,w[-1]/2),1,len(o)-1))
    c1,l1=split(o[:k],H,D,out); c2,l2=split(o[k:],H,D,out)
    return (cost,[(ix,c,Rr)]) if cost<=c1+c2 else (c1+c2,l1+l2)
'''+s[b:]
s=s.replace("out=[]; split(np.array(ix),H,rmax(k[1]),out)","out=split(np.array(ix),H,k[1],None)[1]")
open("bridges/v101/mergesim2.py","w",encoding="utf-8").write(s)
