import sys,numpy as np
for f in sys.argv[1:]:
    L=[l.split() for l in open(f) if l.startswith("  ")]
    P=np.array([[float(v) for v in l[0].split(",")] for l in L]); g=np.array([float(l[1]) for l in L]); asp=np.array([l[2]=="ASPHALT" for l in L]); nr=np.array([l[-1]=="RAIL" for l in L])
    # runs: points closer than 25 m chained
    o=np.lexsort((P[:,1],P[:,0])); used=np.zeros(len(P),bool); runs=[]
    for i in range(len(P)):
        if used[i]: continue
        st=[i]; used[i]=True; grp=[i]
        while st:
            k=st.pop(); d=np.hypot(*(P-P[k]).T); n=np.nonzero((d<25)&~used)[0]; used[n]=True; st+=list(n); grp+=list(n)
        runs.append(grp)
    print("==",f)
    for r in sorted(runs,key=len,reverse=True)[:12]:
        q=P[r]; print("  %3d samples (~%4.0f m)  from %s to %s  gap %.0f m  asphalt %d  no rail %d"%(len(r),len(r)*10/2,q.min(0).round(),q.max(0).round(),np.median(g[r]),asp[r].sum(),nr[r].sum()))
