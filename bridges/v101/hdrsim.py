import sys,ast,numpy as np
Z=np.load(sys.argv[1]); R=[k[:-6] for k in Z.files if k.endswith('|names')]
P={'Ajka':(4440,418),'Papa':(-3027,-23864),'Vesz':(30993,855),'Zirc':(27558,-17711),'8Dev':(-2000,-1500),'Kab':(12500,5800)}
C=np.array(list(P.values()),float)
def cls(n):
    if n.startswith('terrain'): return 'terrain'
    if n.startswith('tree_') or n.startswith('crop'): return 'tree'
    if n.startswith('road'): return 'road'
    return 'det'
import collections
T=collections.defaultdict(lambda:[0,0,np.zeros(6),np.zeros(6)])
for r in R:
    H=Z[r+'|H'];N=Z[r+'|names'];M=[ast.literal_eval(m) for m in Z[r+'|M']]
    # cols: depth act cs vis tr nv ntri mat layer lin lout x y z r rend
    for n,h in zip(N,H):
        if not(h[15] and h[3]): continue
        k=(cls(M[int(h[7])][0]),n[:1].isdigit(),'lout0' if h[10]<=0 else '<=300' if h[10]<=300 else '<=1500' if h[10]<1500 else '<=3000' if h[10]<=3200 else '>3000')
        q=np.hypot(C[:,0]-h[11],C[:,1]-h[13])-h[14]; i=(h[10]<=0)|(q<h[10]); t=T[k]; t[0]+=1; t[1]+=h[6]; t[2]+=i; t[3]+=i*h[6]
for k,v in sorted(T.items(),key=lambda t:-t[1][2].mean()): print(k,v[0],'%.1fM'%(v[1]/1e6),v[2].astype(int),(v[3]/1e6).round(1))
