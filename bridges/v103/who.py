"""who.py <kn5> <x,z>: the draw calls in range at a place, by material and draw distance"""
import sys,mmap,collections,numpy as np; sys.path[:0]=['bridges/v101']; import drawmerge as D
f=open(sys.argv[1],'rb'); m=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ); mats,kc,head,L=D.nodes(m); x,z=(float(v) for v in sys.argv[2].split(',')); C=collections.defaultdict(list)
for s,e,nm,d in L:
    if d and d[2][15] and d[2][3]:
        h=d[2]; q=np.hypot(h[11]-x,h[13]-z)
        if (h[10]<=0 or q-h[14]<h[10]) and (h[9]<=0 or q>=h[9]): C[mats[h[7]]].append((h[10],h[14],h[6],q))
n=sum(len(v) for v in C.values()); print(n,'draws')
for k,v in sorted(C.items(),key=lambda t:-len(t[1]))[:34]: a=np.array(v); print('%-20s %4d  lodOut median %5.0f  radius median %4.0f  triangles median %5.0f sum %.2f M  beyond 2.5 km %d'%(k,len(a),np.median(a[:,0]),np.median(a[:,1]),np.median(a[:,2]),a[:,2].sum()/1e6,(a[:,3]>2500).sum()))
