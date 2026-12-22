import numpy as np,json
z=np.load("bridges/v101/cov100.npz"); cov=z["cov"]; C=float(z["cell"]); X0,Y0=float(z["x0"]),float(z["y0"])
near=(cov&1)>0; anyc=cov>0
rng=np.random.default_rng(5); out={}
J,I=np.nonzero(near)
cands=[]
for k in rng.permutation(len(J))[:20000]:
    j,i=J[k],I[k]; x=X0+(i+.5)*C; y=Y0+(j+.5)*C
    for a,(dx,dy) in enumerate(((1,0),(0,1),(-1,0),(0,-1),(.7,.7),(-.7,.7),(.7,-.7),(-.7,-.7))):
        ii=(i+np.array([dx*s for s in range(4,60)])).astype(int); jj=(j+np.array([dy*s for s in range(4,60)])).astype(int)
        ok=(ii>=0)&(ii<cov.shape[1])&(jj>=0)&(jj<cov.shape[0])
        if ok.all() and (~anyc[jj,ii]).mean()>0.9: cands.append((x,y,dx,dy))
print(len(cands))
sel=[]
for c in cands:
    if all(np.hypot(c[0]-s[0],c[1]-s[1])>8000 for s in sel): sel.append(c)
for n,(x,y,dx,dy) in enumerate(sel[:6]):
    out["hz%d_drive"%n]=[x+dx*300,y+dy*300,["to",-dx*300,-dy*300,1.6,0,24]]
    out["hz%d_air"%n]=[x+dx*1500,y+dy*1500,["to",-dx*1700,-dy*1700,120,0,24]]
    print(n,round(x),round(y),dx,dy)
json.dump(out,open("bridges/v101/vhz.json","w"))
