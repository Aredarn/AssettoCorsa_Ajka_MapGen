"""vertices per house part in one file: by material, and per building mesh"""
import sys,mmap,collections,numpy as np; sys.path[:0]=['bridges/v101']; import drawmerge as D
f=open(sys.argv[1],'rb'); m=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ); mats,kc,head,L=D.nodes(m); C=collections.Counter(); T=collections.Counter()
for s,e,nm,d in L:
    if d: C[mats[d[2][7]]]+=d[2][5]; T[mats[d[2][7]]]+=d[2][6]
print('all %.1f M'%(sum(C.values())/1e6)); print(', '.join('%s %.2f/%.2f'%(k,v/1e6,T[k]/1e6) for k,v in C.most_common(45)))
