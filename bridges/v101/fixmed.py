s=open("bridges/v101/medcheck.py").read()
a=s.index("asp=np.zeros(len(X),bool)"); b=s.index("with open(out,\"w\") as o:")
new='''asp=np.zeros(len(X),bool); gr=np.zeros(len(X),bool)
def binned(T,C=20.0):
    c=np.floor(T[:,:,:2].mean(1)/C).astype(np.int64); k=c[:,0]*1000003+c[:,1]; o=np.argsort(k); return T[o],k[o]
def near(TB,p,C=20.0):
    T,k=TB; out=[]
    for dx in (-1,0,1):
        for dy in (-1,0,1):
            q=(int(p[0]//C)+dx)*1000003+int(p[1]//C)+dy; a_=np.searchsorted(k,q); b_=np.searchsorted(k,q,"right")
            if b_>a_: out.append(T[a_:b_])
    return np.concatenate(out) if out else np.zeros((0,3,3))
RB=binned(R) if len(R) else None; MB=binned(Mt) if len(Mt) else None
for i,p in enumerate(X):
    c=near(RB,p) if RB is not None else np.zeros((0,3,3))
    if len(c):
        v0=c[:,1,:2]-c[:,0,:2]; v1=c[:,2,:2]-c[:,0,:2]; v2=p-c[:,0,:2]; den=v0[:,0]*v1[:,1]-v1[:,0]*v0[:,1]; den=np.where(np.abs(den)<1e-9,1e-9,den)
        u=(v2[:,0]*v1[:,1]-v1[:,0]*v2[:,1])/den; v=(v0[:,0]*v2[:,1]-v2[:,0]*v0[:,1])/den; asp[i]=((u>=0)&(v>=0)&(u+v<=1)).any()
    cm=near(MB,p) if MB is not None else np.zeros((0,3,3))
    gr[i]=bool(len(cm)) and bool((np.hypot(cm[:,:,0].mean(1)-p[0],cm[:,:,1].mean(1)-p[1])<max(0.5*G[i]-1.0,1.5)).any())
'''
s=s[:a]+new+s[b:]
open("bridges/v101/medcheck.py","w").write(s); print("ok")
