"""what is drawn at ANY distance, per file and material (M triangles), and what else is in range at a few places by material"""
import sys,glob,mmap,collections,numpy as np; sys.path[:0]=['bridges/v101']; import drawmerge as D
X=sys.argv[1]; C=collections.Counter(); P={'Ajka':(4440,418),'8 Varoslod':(11500,-4990),'8 Ajka N':(4935,-3745),'Farkasgyepu':(8389,-11004),'Veszprem':(30993,855)}; W={k:collections.Counter() for k in P}; V=collections.Counter()
for fn in sorted(glob.glob(X+'/*scenery.kn5')+glob.glob(X+'/far_*.kn5')):
    f=open(fn,'rb'); m=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ); mats,kc,head,L=D.nodes(m); a=0
    for s,e,nm,d in L:
        if not d: continue
        h=d[2]; k=mats[h[7]]
        if not (h[15] and h[3]): V['not drawn']+=h[5]; continue
        V[k]+=h[5]
        if h[10]<=0: C[k]+=h[6]; a+=h[6]
        for n,(x,z) in P.items():
            if h[10]<=0 or np.hypot(h[11]-x,h[13]-z)-h[14]<h[10]: W[n][k]+=h[6]
    print('%-34s always drawn %.2f M triangles'%(fn.split('/')[-1].split('\\')[-1],a/1e6))
print('all %.1f M:'%(sum(C.values())/1e6),', '.join('%s %.2f'%(k,v/1e6) for k,v in C.most_common(18)))
for n in P: print(n,'%.1f M:'%(sum(W[n].values())/1e6),', '.join('%s %.2f'%(k,v/1e6) for k,v in W[n].most_common(16)))
