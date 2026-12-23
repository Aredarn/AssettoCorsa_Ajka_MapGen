"""bcount.py <built.npz> [x0,y0,x1,y1]: straight 200 m pieces of the map whose BUILT road swings to both sides"""
import sys,numpy as np
D=np.load(sys.argv[1]); S,I,L,R=D['S'],D['I'],D['L'],D['R']; w=L-R; c=(L+R)/2
if len(sys.argv)>2: b=[float(v) for v in sys.argv[2].split(',')]; k=(S[:,0]>b[0])&(S[:,0]<b[2])&(S[:,1]>b[1])&(S[:,1]<b[3])
else: k=np.ones(len(S),bool)
def swing(q):
    e=q[-1]-q[0]; o=((q-q[0])@np.array([-e[1],e[0]]))/max(np.hypot(*e),1e-9); return max(o.max(),0),max(-o.min(),0)
n=0; O=[]; W=[]
for i in np.unique(I[k]):
    m=np.nonzero(I==i)[0]; G=S[m]; j=0
    while j<len(m)-40:
        q=slice(j,j+41); ww=w[m[q]]; med=np.nanmedian(ww) if np.isfinite(ww).sum()>30 else np.nan
        if np.isfinite(med) and k[m[q]].all() and np.hypot(*(G[j+40]-G[j]))>198.5 and max(swing(G[q]))<.4:
            n+=1; g=np.isfinite(ww)&(np.abs(ww-med)<1.2); u=np.arange(41)[g]; y=c[m[q]][g]
            if g.sum()>25:
                p=np.polyfit(u,y,1); r=y-np.polyval(p,u); r=np.convolve(np.pad(r,2,mode='edge'),np.ones(5)/5,'valid')
                # sideways per metre is what is felt: largest change of direction
                a=min(r.max(),-r.min()); W.append(np.nanstd(ww[g]))
                if a>.35: O.append((a,r.max()-r.min(),*G[j+20])); j+=20
        j+=8
print(sys.argv[1],'straight windows',n,'swinging both ways >0.35 m:',len(O),'(%.1f %%)'%(100*len(O)/max(n,1)),'width std median %.2f'%np.median(W)); O.sort(reverse=True)
for o in O[:12]: print('   +-%.1f m, %.1f m in all (%.0f,%.0f)'%o)
