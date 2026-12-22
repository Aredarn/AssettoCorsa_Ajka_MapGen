"""matcount.py <kn5> <out.json>: drawn / solid triangles per material (for a before / after comparison)"""
import sys,json; sys.path[:0]=['bridges']; import kn5r
n={}
for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(sys.argv[1]):
    k=mt+('' if rend else ' (hidden)'); n[k]=n.get(k,0)+len(I)
json.dump(n,open(sys.argv[2],'w')); print(sys.argv[1],len(n),sum(n.values()))
