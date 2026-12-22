import sys,collections; sys.path.insert(0,'bridges'); import kn5r
c=collections.Counter(); m=collections.Counter()
for nm,mt,fl,A,I,lod,rend,bs in kn5r.meshes(sys.argv[1]):
    c[mt]+=len(I); m[mt]+=1
for k,v in sorted(c.items(),key=lambda q:-q[1]): print("%-28s %8d tris %5d meshes"%(k,v,m[k]))
