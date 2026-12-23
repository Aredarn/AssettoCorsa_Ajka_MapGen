"""grid cells instead of the cost model: size per draw-distance class"""
import sys; sys.argv=[sys.argv[0],sys.argv[1],'1']; src=open('bridges/v103/msim.py').read().split("for k in sys.argv[2]")[0]; exec(src)
def grid(cell):
    G={}
    for i,(n,h) in enumerate(zip(N,H)):
        if h[0]!=1 or not (h[15] and h[3] and h[1]) or h[4] or h[6]==0 or mats[int(h[7])] in P.KEEP or h[6]>=(P.BIG_PHYS if n[:1].isdigit() else P.BIG): continue
        c=P.lod_class(h[10],h[14]); s=cell(c,mats[int(h[7])]); G.setdefault((int(h[7]),c,int(h[2]),int(h[8]),float(h[9]),int(h[11]//s),int(h[13]//s)),[]).append(i)
    out=[]
    for k,ix in G.items():                      # cut where a cell is over the limits
        st=[np.array(ix)]
        while st:
            g=st.pop()
            if H[g,5].sum()>P.NV or H[g,6].sum()>P.NT:
                if len(g)<2: continue
                a=11 if np.ptp(H[g,11])>np.ptp(H[g,13]) else 13; o=g[np.argsort(H[g,a])]; w=np.cumsum(H[o,6]+50); q=int(np.clip(np.searchsorted(w,w[-1]/2),1,len(o)-1)); st+=[o[:q],o[q:]]
            elif len(g)>1: out.append((k,g))
    return out
for tag,cell in (('900/1800',lambda c,m: 700 if c in(170,900) else 1200 if c==1800 else 1800 if c else 3000),('1200/2400',lambda c,m: 700 if c in(170,900) else 1500 if c==1800 else 2400 if c else 3000),('small only 1800',lambda c,m: 700 if c in(170,900) else 1800 if c else 3000)):
    G=grid(cell); used=np.zeros(len(L),bool); R=[]
    for key,g in G: used[g]=True; c,r=P._ball(H[g][:,[11,12,13]],H[g,14]); R.append((c[0],c[2],r,P.group_lod(H,g,c,r),H[g,6].sum(),H[g,2].max()))
    show('grid '+tag,np.vstack([single[dr&~used],np.array(R)]))
print('hybrids: no draw distance: the cost model; the rest: cells')
def hyb(fn):
    P.K=200000.; A=[q for q in P.plan(N,H,mats) if q[0][1]<=0]; Bq=[q for q in grid(fn) if q[0][1]>0]; return A+Bq
CAST=False
def grid2(f):
    global grid
    return None
for tag,a,b,c in (('A 1500/2400',700,1500,2400),('B 1500/3000',800,1500,3000),('C 1800/3600',900,1800,3600)):
    for sh in (1.0,.55):
        def g3():
            G={}; 
            for i,(n,h) in enumerate(zip(N,H)):
                if h[0]!=1 or not (h[15] and h[3] and h[1]) or h[4] or h[6]==0 or mats[int(h[7])] in P.KEEP or h[6]>=(P.BIG_PHYS if n[:1].isdigit() else P.BIG): continue
                k=P.lod_class(h[10],h[14]); s=(a if k in(170,900) else b if k<=2200 else c)*(sh if h[2] else 1.0)
                if k>0: G.setdefault((int(h[7]),k,int(h[2]),int(h[8]),float(h[9]),int(h[11]//s),int(h[13]//s)),[]).append(i)
            out=[]
            for k,ix in G.items():
                st=[np.array(ix)]
                while st:
                    g=st.pop()
                    if H[g,5].sum()>P.NV or H[g,6].sum()>P.NT:
                        if len(g)<2: continue
                        q_=11 if np.ptp(H[g,11])>np.ptp(H[g,13]) else 13; o=g[np.argsort(H[g,q_])]; w=np.cumsum(H[o,6]+50); q=int(np.clip(np.searchsorted(w,w[-1]/2),1,len(o)-1)); st+=[o[:q],o[q:]]
                    elif len(g)>1: out.append((k,g))
            return out
        P.K=200000.; G=[q for q in P.plan(N,H,mats) if q[0][1]<=0]+g3(); used=np.zeros(len(L),bool); R=[]
        for key,g in G: used[g]=True; c_,r=P._ball(H[g][:,[11,12,13]],H[g,14]); R.append((c_[0],c_[2],r,P.group_lod(H,g,c_,r),H[g,6].sum(),H[g,2].max()))
        show('%s cast x%.2f'%(tag,sh),np.vstack([single[dr&~used],np.array(R)]))
