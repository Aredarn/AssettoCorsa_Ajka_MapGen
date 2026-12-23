"""gpsprof.py: photo GPS altitudes (Mapillary, cached) along a road line against the 25 m LiDAR ground: per sequence, offset removed over +-400 m, then the median of the sequences per 20 m"""
import sys,json,collections,numpy as np; sys.path[:0]=['bridges/v102','bridges','bridges/v103']; from lidprof import *
from nn import nearest
_A=None
def photos():
    global _A
    if _A is None:
        T=Transformer.from_crs(4326,32633,always_xy=True); s=set(); R=[]
        for k in ('ajka','ajka_ext','bakony2','papa','veszprem','links','south'):
            try: d=json.load(open('cache_%s/mly_alt.json'%k))
            except FileNotFoundError: continue
            for r in d:
                if r[2] and tuple(r[3:5]) not in s: s.add(tuple(r[3:5])); R.append(r)
        x,y=T.transform([r[0] for r in R],[r[1] for r in R]); _A=(np.c_[np.array(x)-OX,np.array(y)-OY],np.array([r[2] for r in R])-145.,np.array([r[3] for r in R]),np.array([r[4] for r in R],float))
    return _A
def resid(s,q,ref,near=14.,win=400.):
    """-> per sequence (s, alt - ref) with its running median over +-win removed"""
    P,A,Q,T=photos(); d,i=nearest(q,P,near); m=np.isfinite(d); out=[]
    for sq in np.unique(Q[m]):
        k=np.nonzero(m&(Q==sq))[0]
        if len(k)<12: continue
        a=s[i[k]]; r=A[k]-ref[i[k]]; o=np.argsort(a); a,r=a[o],r[o]
        if a[-1]-a[0]<300 or np.ptp(r)==0: continue
        out.append((sq,a,r))
    return out
if __name__=="__main__":
    D=np.load(sys.argv[1]); s,q,l,z=D['s'],D['q'],D['l'],D['z']; O=resid(s,q,l); print(len(photos()[0]),'photos,',len(O),'sequences on the line')
    g=np.arange(0,s[-1],20.); M=[]
    for sq,a,r in O:
        y=np.full(len(g),np.nan); j=(a/20).astype(int)
        for u in np.unique(j): 
            if u<len(g): y[u]=np.median(r[j==u])
        # offset: median of the residual where the LiDAR has no dip is not known: use the running 40 % quantile over +-600 m
        b=np.array([np.nanquantile(y[max(0,k-30):k+31],.4) if np.isfinite(y[max(0,k-30):k+31]).sum()>8 else np.nan for k in range(len(g))]); M.append(y-b)
        print(sq,'%5.0f..%5.0f n %d, scatter %.1f'%(a[0],a[-1],len(a),np.median(abs(np.diff(r)))))
    M=np.array(M); n=np.isfinite(M).sum(0); med=np.where(n>=2,np.nanmedian(M,0),np.nan); np.savez(sys.argv[1][:-4]+'_gps.npz',g=g,M=M,med=med)
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    fig,ax=plt.subplots(3,1,figsize=(18,13)); N=len(s)//3+1
    for k in range(3):
        a=slice(k*N,(k+1)*N); ax[k].plot(s[a],l[a],'g',lw=1); ax[k].plot(s[a],z[a],'r',lw=1.2); f=(g>=s[a][0])&(g<=s[a][-1]); L=np.interp(g[f],s,l)
        for y in M: ax[k].plot(g[f],L+y[f],'.',ms=2,color='gray')
        ax[k].plot(g[f],L+med[f],'b.-',ms=4,lw=.8); ax[k].set_ylim(np.nanmin(l[a])-5,np.nanmax(l[a])+8); ax[k].grid(alpha=.3)
    plt.tight_layout(); plt.savefig(sys.argv[1][:-4]+'_gps.png',dpi=70)
