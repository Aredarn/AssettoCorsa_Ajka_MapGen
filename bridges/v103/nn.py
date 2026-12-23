import numpy as np
def nearest(q,P,r):
    """index and distance of the nearest line point (q spaced <= r) within r, inf if none; grid search without scipy"""
    q,P=np.asarray(q,float),np.asarray(P,float); c=lambda A:(np.floor(A[:,0]/r).astype(np.int64)+100000)*1000003+np.floor(A[:,1]/r).astype(np.int64)+100000
    kq=c(q); o=np.argsort(kq); ks=kq[o]; best=np.full(len(P),np.inf); idx=np.zeros(len(P),int)
    for a in (-1,0,1):
        for b in (-1,0,1):
            k=c(P+np.array([a,b])*r); lo,hi=np.searchsorted(ks,k),np.searchsorted(ks,k,'right'); m=np.nonzero(hi>lo)[0]; n=(hi-lo)
            for step in range(int(n[m].max()) if len(m) else 0):
                w=m[n[m]>step]; j=o[lo[w]+step]; d=np.hypot(*(P[w]-q[j]).T); f=d<best[w]; best[w[f]]=d[f]; idx[w[f]]=j[f]
    best[best>r]=np.inf; return best,idx
