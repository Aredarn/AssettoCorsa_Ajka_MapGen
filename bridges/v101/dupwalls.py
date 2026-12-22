"""dupwalls.py <kn5>: wall triangles that are in the kn5 twice (the same house built twice) -> count, places"""
import sys,collections,numpy as np; sys.path[:0]=['.','bridges']
import kn5r
seen={}; dup=collections.Counter(); where=collections.Counter(); tot=0
for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(sys.argv[1]):
    if not len(I) or not mt.startswith(("det_wall","det_roof")): continue
    T=kn5r.xyz(A)[np.asarray(I).astype(np.int64).reshape(-1,3)]
    K=np.round(T*20).astype(np.int64)
    K.sort(axis=1) if False else None
    for t,k in zip(T,map(lambda a: tuple(sorted(map(tuple,a))),K)):
        tot+=1
        o=seen.get(k)
        if o is None: seen[k]=nm
        elif o!=nm:
            dup[mt]+=1; where[(int(t[0,0]//100)*100,int(t[0,1]//100)*100)]+=1
print("wall/roof triangles",tot,"doubled",sum(dup.values()),dict(dup.most_common(8)))
print("places (100 m cells):",where.most_common(15))
